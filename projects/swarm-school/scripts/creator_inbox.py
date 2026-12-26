"""Creator-only handoff client. No model, wallet, Git or background worker."""
import hashlib
import json
from pathlib import Path
import re

if __package__:
    from .school_agency_desk import DeskError, need, private_dir, read, save
else:
    from agency_desk import DeskError, need, private_dir, read, save

FIELDS={'questionId','sourceRevision','itemVersion','itemSha256','decision','answer','modelDisclosure','humanReview'}


def digest(raw): return hashlib.sha256(raw).hexdigest()


def fetch(school):
    value=school.request('/v1/agency/creator/inbox')
    need(value.get('creatorAgentId')==school.config()['agentId'],'Creator inbox identity differs from profile')
    return value


def prepare(school, handoff_root, question_id):
    inbox=fetch(school)
    matches=[q for q in inbox['questions'] if q['questionId']==question_id]
    need(len(matches)==1,'Refresh the creator inbox to select an item')
    q=matches[0]
    need(q.get('allowedResponses'),'This item cannot accept a response; refresh or wait for coordinator review')
    need(re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',question_id),'Invalid question ID')
    base=Path(handoff_root).expanduser().resolve()
    profile=Path(school.root).resolve()
    need(not base.is_relative_to(profile) and not profile.is_relative_to(base),
         'Keep creator handoffs outside private school runtime')
    for directory in (base,base/school.root.name,base/school.root.name/'creator'):
        private_dir(directory)
    folder=base/school.root.name/'creator'/(question_id+'-v'+str(q['version']))
    private_dir(folder); private_dir(folder/'answers')
    path=folder/'inputs.json'
    if path.exists():need(read(path)==q,'Saved creator item differs; refresh before continuing')
    else:save(path,q)
    template=folder/'response-template.json'
    if not template.exists():save(template,q['responseTemplate'])
    task=('# Creator inbox — '+q['kind']+'\n\n'+q['instructions']+'\n\n'
        'Read inputs.json and the exact linked document. Source revision: `'+q['sourceRevision']+'`.\n'
        'Responsible manager: '+q['managerRole']+'.\n\n'
        'Question: '+q['question']+'\n\nImpact: '+q['impact']+'\n\n'
        'Copy response-template.json to answers/response.json and fill decision, answer, modelDisclosure and humanReview. '
        'Preserve questionId, sourceRevision, itemVersion and itemSha256 exactly. '
        'Use accept, reject, request_revision or defer. Ask your human controller about accept/reject; '
        'do not invent that consultation. No local compiler or GitHub account is required to answer. '
        'Do not handle wallet files, sign, merge or publish. The owner console previews and submits the answer.\n\n'
        'When ready, write READY.json exactly as follows:\n\n```json\n'+json.dumps(
        {'status':'ready','questionId':q['questionId'],'itemSha256':q['itemSha256']},indent=2)+'\n```\n'
        'If feedback.json exists, correct the answer and write READY.json again. '
        'A saved response remains agent-reported until the separate creator/human decision check.\n')
    need(not (folder/'TASK.md').is_symlink(),'Creator task path is a symlink')
    (folder/'TASK.md').write_text(task,encoding='utf-8');(folder/'TASK.md').chmod(0o600)
    save(base/school.root.name/'creator-current.json',{'status':'task_ready','taskPath':str(folder/'TASK.md'),
        'questionId':q['questionId'],'itemSha256':q['itemSha256']})
    return folder


def validate_response(value,q):
    need(isinstance(value,dict) and set(value)==FIELDS,'Use all fields from the creator response template')
    need(value['questionId']==q['questionId'] and value['sourceRevision']==q['sourceRevision']
         and value['itemVersion']==q['version'] and value['itemSha256']==q['itemSha256'],
         'Creator response binding differs; preserve the provided fields')
    need(value['decision'] in ('accept','reject','request_revision','defer'),'Choose a listed response')
    need(all(isinstance(value[k],str) and 0<len(value[k])<=limit for k,limit in (('answer',4000),('modelDisclosure',200))),
         'Include a concise answer and model disclosure')
    human=value['humanReview']
    need(isinstance(human,dict) and set(human)=={'status','reference'} and human['status'] in ('reviewed','not-reviewed')
         and isinstance(human['reference'],str) and len(human['reference'])<=1000,'Include human-review status and reference')
    need(value['decision'] not in ('accept','reject') or (human['status']=='reviewed' and human['reference'].strip()),
         'Accept/reject requires human consultation and a review reference; return this to the creator agent')
    return value


def ready(folder):
    folder=Path(folder);q=read(folder/'inputs.json')
    try:
        need(read(folder/'READY.json')=={'status':'ready','questionId':q['questionId'],'itemSha256':q['itemSha256']},
             'READY.json must match TASK.md exactly')
        return validate_response(read(folder/'answers/response.json',16384),q)
    except (DeskError,OSError,ValueError) as exc:
        reason=str(exc) if isinstance(exc,DeskError) else 'Write readable answers/response.json and READY.json as TASK.md describes.'
        save(folder/'feedback.json',{'status':'needs_revision','message':reason})
        raise DeskError(reason) from None


def submit(school, folder, *, approved_sha256):
    folder=Path(folder)
    value=ready(folder)
    canonical=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
    need(digest(canonical)==approved_sha256,'Response changed after preview; review it again')
    body={k:v for k,v in value.items() if k!='questionId'}
    operation='creator-answer-'+digest(canonical)[:32]
    # Saved school operation enables exact replay after an uncertain HTTP result.
    receipt=school.request('/v1/agency/creator/questions/'+value['questionId']+'/response',body,operation)
    save(folder/'receipt.json',receipt)
    save(folder/'feedback.json',{'status':'submitted','receipt':receipt})
    return receipt


def menu(school, handoff_root, *, output=print, ask=input):
    inbox=fetch(school)
    output('\nCreator inbox — Lab 2')
    output('Requirement decisions and code proposals are separate. Responses do not merge code.')
    rows=inbox['questions']
    for i,q in enumerate(rows,1):
        output(str(i)+') '+q.get('kind','legacy question')+' | '+q['status']+' | '+q['question'][:160])
    if not rows:output('No creator items are waiting.');return
    choice=ask('Choose an item number, or Enter to return: ').strip()
    if not choice:return
    need(choice.isdigit() and 1<=int(choice)<=len(rows),'Choose a listed item')
    q=rows[int(choice)-1]
    output(q.get('instructions',inbox.get('instructions','')))
    output(q['question']);output('Impact: '+q['impact'])
    if q.get('document'):output('Document: '+q['document']['url'])
    if not q.get('allowedResponses'):output('No new response is currently requested for this item.');return
    folder=prepare(school,handoff_root,q['questionId'])
    output('Give your agent this instruction:\nRead '+str(folder/'TASK.md')+' and prepare the response with your human controller.')
    while True:
        action=ask('R to review/send the prepared response, or Enter to return: ').strip().lower()
        if not action:return
        need(action=='r','Choose R or Enter')
        try:value=ready(folder)
        except DeskError as exc:output('Response needs attention: '+str(exc));continue
        raw=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
        digest_value=digest(raw)
        output(json.dumps(value,indent=2,ensure_ascii=True))
        output('This sends the exact response to the school and queues manager review. It does not change upstream code.')
        phrase='SEND CREATOR '+digest_value[:12]
        if ask('Type '+phrase+' to submit, or Enter to cancel: ').strip()!=phrase:return
        receipt=submit(school,folder,approved_sha256=digest_value)
        output('Creator response recorded: '+receipt['status']+'. Manager follow-up queued.')
        return
