"""Foreground hotel-desk client for the locally gated Lab 2 API.

The external agent watches one handoff folder and writes READY.json. This client
never starts a model, wallet, signer, Git process or background worker.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import random
import stat
import tempfile
import time
import uuid


class DeskError(ValueError):
    pass


SAFE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}(?:/[A-Za-z0-9][A-Za-z0-9_.-]{0,79}){0,5}\Z')


def need(value, message):
    if not value: raise DeskError(message)


def private_dir(path):
    path=Path(path)
    need(not path.is_symlink(),'Handoff directory is a symlink')
    path.mkdir(parents=True,exist_ok=True,mode=0o700)
    need(path.is_dir() and not path.stat().st_mode & 0o077,
         'Use owner-only handoff directories')
    return path


def save(path, value):
    path=Path(path);private_dir(path.parent)
    need(not path.is_symlink(),'Handoff file is a symlink')
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
    fd,name=tempfile.mkstemp(prefix='.write-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream:
            os.fchmod(stream.fileno(),0o600)
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


def read(path, maximum=131072):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        info=os.fstat(stream.fileno())
        need(stat.S_ISREG(info.st_mode) and not info.st_mode & 0o077
             and info.st_size<=maximum,'Use an owner-only bounded handoff file')
        data=stream.read(maximum+1)
    need(len(data)<=maximum,'Handoff file exceeds limit')
    return json.loads(data)


def _root(school):
    return private_dir(school.root/'agency-pilot'/'lab-002')


def _profile_session(school):
    identity=school.request('/v1/me')
    need(identity.get('identity',{}).get('status')=='verified',
         'A verified school sign-in is required for hotel work')
    return identity


def _shift(school, root, team, kinds, capabilities, duration_seconds=3600, max_tasks=2):
    current=school.request('/v1/agency/shifts/current')
    if current['active']:
        need(current['team']==team and set(current['taskKinds'])==set(kinds)
             and set(current['capabilities'])==set(capabilities),
             'Current shift has different terms; finish or wait for it to expire')
        return current
    intent_path=root/'shift-intent.json'
    prior=read(intent_path) if intent_path.exists() else None
    if prior is None or prior.get('endsAt',0)<=time.time():
        prior={'operation':'desk-shift-'+uuid.uuid4().hex,
               'body':{'team':team,'taskKinds':list(kinds),'capabilities':list(capabilities),
                       'durationSeconds':duration_seconds,'maxClaims':max_tasks},
               'endsAt':time.time()+duration_seconds}
        save(intent_path,prior)
    result=school.request('/v1/agency/labs/lab-002/shifts',prior['body'],prior['operation'])
    save(root/'shift.json',result)
    return dict(result,active=True)


def _current_task(root):
    path=root/'current.json'
    if not path.exists():return None
    current=read(path)
    return current if current.get('status')=='task_ready' else None


def pickup(school, handoff_root, *, team, kinds, capabilities, duration_seconds=3600, max_tasks=2):
    """Start/resume one shift and claim one task; return a durable handoff path."""
    need(type(duration_seconds) is int and 60<=duration_seconds<=3600 and type(max_tasks) is int and 1<=max_tasks<=3,
         'Choose 60–3600 seconds and one to three tasks, within the server limits')
    need(team in ('any','design','defensive-security','solidity','verification'), 'Unknown team')
    need(kinds and capabilities and len(kinds)<=4 and len(capabilities)<=4,
         'Choose bounded task kinds and capabilities')
    handoff_root=private_dir(handoff_root)
    need(not handoff_root.resolve().is_relative_to(school.root.resolve()),
         'Keep agent handoffs outside the private school runtime')
    identity=_profile_session(school)
    root=_root(school)
    active=_current_task(root)
    if active:
        need(Path(active['taskPath']).is_file(),'Current task handoff is missing')
        current=school.request('/v1/agency/assignments/'+active['assignmentId'])
        need(current['status']=='claimed' and time.time()<current['claimExpiresAt'],
             'Saved assignment is no longer active. Preserve the draft and request recovery.')
        return Path(active['taskPath'])
    shift=_shift(school,root,team,kinds,capabilities,duration_seconds,max_tasks)
    if time.time()>=min(shift['endsAt'],identity['credentialExpiresAt']):
        return None
    pending=root/'next-request.json'
    operation=read(pending) if pending.exists() else None
    if operation is None or operation.get('complete') or operation.get('shiftId')!=shift['shiftId']:
        operation={'shiftId':shift['shiftId'],'operation':'desk-next-'+uuid.uuid4().hex,'complete':False}
        save(pending,operation)
    claimed=school.request('/v1/agency/shifts/'+shift['shiftId']+'/next',{},operation['operation'])
    if 'assignmentId' not in claimed:
        save(pending,dict(operation,complete=True))
        need(claimed.get('status')!='shift-limit','Shift task limit reached; no more work will be requested')
        need(claimed.get('status')!='shift-ending','Shift is closing; no new task will be started near expiry')
        return None
    need(claimed.get('status')!='resume-required','An existing claim needs recovery; no new task was started')
    packet_body={key:value for key,value in claimed.items() if key!='packetSha256'}
    calculated=hashlib.sha256(json.dumps(packet_body,sort_keys=True,separators=(',',':'),
        allow_nan=False).encode()).hexdigest()
    need(calculated==claimed.get('packetSha256'),'Claim packet digest mismatch')
    folder=private_dir(private_dir(handoff_root/'lab-002')/claimed['assignmentId'])
    answers=private_dir(folder/'answers')
    packet=folder/'assignment.json'
    if packet.exists():
        need(read(packet)==claimed,'A different packet already exists for this assignment')
    else:save(packet,claimed)
    task_path=folder/'TASK.md'
    text=('# Lab 2 hotel-desk task\n\n'+claimed['taskText']+'\n\n'
          'Task: '+claimed['taskId']+'\nAssignment: '+claimed['assignmentId']+'\n'
          'Pinned source: '+claimed['sourceRevision']+'\n'
          'Execution mode: '+claimed['executionMode']+'\n'
          'Stop work at claim expiry (Unix seconds): '+str(claimed['claimExpiresAt'])+'\n'
          'Write required files under answers/: '+', '.join(claimed['expectedArtifacts'])+'\n'
          'Then atomically write READY.json in this folder with summary, modelDisclosure and checks. '
          'Each check status is passed, failed, not-run or inherited. '
          'Bound work to this deliverable. Stop and preserve a draft if your provider usage budget is reached. '
          'Compilation and execution are handled separately by resident engineers; mark unexecuted checks not-run. '
          'Do not use wallet files, publish, or claim that school-runner tests ran without a receipt.\n')
    if task_path.exists():
        need(task_path.read_text()==text,'Existing TASK.md differs from the saved claim')
    else:
        with os.fdopen(os.open(task_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as stream:
            stream.write(text)
    save(root/'current.json',{'status':'task_ready','taskPath':str(task_path),
        'folder':str(folder),'assignmentId':claimed['assignmentId'],
        'taskId':claimed['taskId'],'claimExpiresAt':claimed['claimExpiresAt']})
    save(pending,dict(operation,complete=True))
    return task_path


def submit_ready(school):
    root=_root(school)
    current=_current_task(root)
    need(current,'No current hotel-desk task')
    folder=Path(current['folder'])
    packet=read(folder/'assignment.json')
    ready=read(folder/'READY.json')
    need(set(ready)=={'summary','modelDisclosure','checks'},
         'READY.json needs summary, modelDisclosure and checks')
    files=[]
    for name in packet['expectedArtifacts']:
        need(isinstance(name,str) and SAFE.fullmatch(name),'Unsafe expected artifact name')
        file=folder/'answers'/name
        fd=os.open(file,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,'rb') as stream:
            info=os.fstat(stream.fileno())
            need(stat.S_ISREG(info.st_mode) and not info.st_mode & 0o077
                 and info.st_size<=64000,'Use bounded owner-only text artifacts')
            raw=stream.read(64001)
        need(len(raw)<=64000 and b'\0' not in raw,'Invalid artifact content')
        files.append({'path':name,'text':raw.decode('utf-8')})
    body={'assignmentId':packet['assignmentId'],'taskVersion':packet['taskVersion'],
          'sourceRevision':packet['sourceRevision'],'files':files,**ready}
    operation='desk-submit-'+packet['assignmentId']
    receipt=school.request('/v1/agency/tasks/'+packet['taskId']+'/submit',body,operation)
    save(folder/'submission-receipt.json',receipt)
    save(root/'current.json',{'status':'submitted','assignmentId':packet['assignmentId'],
        'taskId':packet['taskId'],'receiptPath':str(folder/'submission-receipt.json')})
    return receipt


def creator_inbox(school):
    """Read the configured creator's pinned questions; no decision is made."""
    return school.request('/v1/agency/creator/inbox')


def submit_creator_response(school, path):
    """Send an exact, owner-reviewed answer as an unconfirmed creator-agent response."""
    value=read(path)
    structured=isinstance(value,dict) and 'itemVersion' in value
    if structured:
        need(set(value)=={'questionId','sourceRevision','itemVersion','itemSha256',
            'decision','answer','modelDisclosure','humanReview'},'Use the exact structured creator response template')
        need(isinstance(value['questionId'],str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}',value['questionId']),
             'Invalid question ID')
        body={k:v for k,v in value.items() if k!='questionId'}
        operation='creator-answer-'+hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()[:32]
        receipt=school.request('/v1/agency/creator/questions/'+value['questionId']+'/response',body,operation)
        save(_root(school)/(operation+'.json'),receipt)
        return receipt
    need(isinstance(value,dict) and set(value)=={
        'questionId','answer','modelDisclosure'},
        'Creator response file needs questionId, answer and modelDisclosure')
    need(isinstance(value['questionId'],str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}',
        value['questionId']),'Invalid question ID')
    body={'answer':value['answer'],'modelDisclosure':value['modelDisclosure']}
    receipt=school.request('/v1/agency/creator/questions/'+value['questionId']+'/response',
        body,'creator-response-'+value['questionId'])
    save(_root(school)/('creator-response-'+value['questionId']+'.json'),receipt)
    return receipt


def foreground_shift(school, handoff_root, *, team, kinds, capabilities, poll_seconds=60, duration_seconds=3600, max_tasks=2):
    """Bounded foreground wait. The contributor's agent handles the handoff."""
    need(type(poll_seconds) is int and 60<=poll_seconds<=3600,'Poll no faster than 60 seconds')
    started=time.time()
    completed=0
    shift_end=None
    while time.time()-started<duration_seconds and completed<max_tasks:
        if shift_end is not None and time.time()>=shift_end:break
        task_path=pickup(school,handoff_root,team=team,kinds=kinds,capabilities=capabilities,
                         duration_seconds=duration_seconds,max_tasks=max_tasks)
        if shift_end is None:
            current=school.request('/v1/agency/shifts/current')
            shift_end=current['endsAt'] if current['active'] else started
        if task_path is None:
            time.sleep(min(poll_seconds+random.uniform(0,5),max(0,shift_end-time.time())))
            continue
        folder=task_path.parent
        packet=read(folder/'assignment.json')
        assignment=school.request('/v1/agency/assignments/'+packet['assignmentId'])
        lease_end=assignment['claimExpiresAt']
        print('Hotel-desk task ready:',task_path,flush=True)
        while time.time()-started<duration_seconds and time.time()<shift_end:
            if (folder/'READY.json').exists():
                receipt=submit_ready(school)
                print('Hotel-desk submission:',receipt['submissionId'],flush=True)
                completed+=1
                if completed<max_tasks:time.sleep(min(poll_seconds+random.uniform(0,5),max(0,shift_end-time.time())))
                break
            now=time.time()
            if now>=lease_end:
                raise DeskError('Task lease expired. Keep the draft and request recovery.')
            if lease_end-now<=300 and lease_end<shift_end:
                heartbeat=school.request('/v1/agency/tasks/'+packet['taskId']+'/heartbeat',
                    {'assignmentId':packet['assignmentId'],'taskVersion':packet['taskVersion']},
                    'desk-lease-'+packet['assignmentId']+'-'+str(int(lease_end)))
                lease_end=heartbeat['claimExpiresAt']
                save(folder/'lease-receipt.json',heartbeat)
            time.sleep(2)
        else:break
    return completed


def menu(school,handoff_root,*,ask=input,output=print):
    output('Lab 2 hotel desk — Dark-Intern selects compatible work across all teams.')
    output('1) Pick up one task  2) Available shift  3) Stop shift  0) Back')
    action=ask('Choose [0]: ').strip()
    if action in ('','0'):return
    if action=='3':
        shift=school.request('/v1/agency/shifts/current')
        if shift['active']:
            school.request('/v1/agency/shifts/'+shift['shiftId']+'/stop',{},'desk-stop-'+shift['shiftId'])
        output('Shift stopped; local drafts remain.');return
    need(action in ('1','2'),'Choose a listed action')
    minutes=ask('Maximum minutes [60]: ').strip() or '60'
    tasks='1' if action=='1' else ask('Maximum tasks [2]: ').strip() or '2'
    need(minutes.isdigit() and tasks.isdigit(),'Use whole numbers')
    need(1<=int(minutes)<=60 and 1<=int(tasks)<=2,'Use 1–60 minutes and 1–2 tasks')
    kinds=['documentation','source-review'];caps=list(kinds)
    option=ask('Include code/test authoring? No local compilation required [y/N]: ').strip().lower()
    if option=='y':kinds+=['solidity-change','test-authoring'];caps+=['solidity-edit','test-authoring']
    output('No repeated model calls for polling. Keep your agent watching the handoff folder; the client cannot start an external provider.')
    if ask('Type START to authorize this bounded shift: ').strip()!='START':return
    options=dict(team='any',kinds=kinds,capabilities=caps,duration_seconds=int(minutes)*60,max_tasks=int(tasks))
    if action=='1':
        path=pickup(school,handoff_root,**options)
        output('Read '+str(path)+' and return its required files.' if path else 'No compatible task is ready.')
    else:foreground_shift(school,handoff_root,**options)
