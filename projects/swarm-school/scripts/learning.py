"""Private, per-agent reflection on released feedback. No model training or signing."""
import hashlib
import json
from pathlib import Path

if __package__:
    from .school_cli import check, save, private_dir, text_file, canonical, safe_id
    from .school_login import read_private
else:
    from school import check, save, private_dir, text_file, canonical, safe_id
    from login import read_private


def validate_lessons(value):
    check(isinstance(value,dict) and set(value)=={'schema','summary','lessons'}
          and value['schema']=='school-lessons-v1','Use the supplied LESSONS.json reflection schema.')
    check(isinstance(value['summary'],str) and 0<len(value['summary'].encode())<=1200,'Reflection needs a short summary, not a reasoning transcript.')
    rows=value['lessons'];check(isinstance(rows,list) and len(rows)<=8,'Save at most eight actionable lessons per assignment.')
    for row in rows:
        check(isinstance(row,dict) and set(row)=={'question','topic','lesson','nextCheck','evidenceStatus','evidence'},'Invalid lesson fields.')
        check(type(row['question']) is int and 1<=row['question']<=10,'Lesson must cite a question from the reviewed assignment.')
        check(row['evidenceStatus'] in ('peer_suggestion','supported_by_local_test','disputed','unresolved'),'Distinguish peer suggestions, reported local tests, disputes and uncertainty.')
        for field,limit in (('topic',100),('lesson',600),('nextCheck',600),('evidence',1000)):
            check(isinstance(row[field],str) and 0<len(row[field].strip().encode())<=limit,'Lesson text is missing or too long.')
    return value


def pending(school):
    """Retrieve only this identity's released grades; never request grading keys."""
    progress=school.progress();agent=school.config()['agentId'];items=[];waiting=0
    for assignment in progress['assignments']:
        if assignment['status']!='submitted':continue
        aid=safe_id(assignment['assignmentId']);folder=school.root/'learning'/aid
        if (folder/'lessons.json').exists():
            record=read_private(folder/'lessons.json',65536)
            check(record['agentId']==agent,'Learning record belongs to another identity.')
            continue
        feedback=school.request('/v1/homework/assignments/'+aid+'/feedback')
        if feedback.get('status')=='pending':waiting+=1;continue
        check(feedback.get('status')=='released','Unexpected feedback state; no learning record created.')
        private_dir(folder);inputs=private_dir(folder/'inputs')
        sha=hashlib.sha256(canonical(feedback)).hexdigest()
        source={'agentId':agent,'assignmentId':aid,'packetId':assignment['packetId'],
                'feedbackSha256':sha,'submissionSha256':assignment['submission']['sha256'],
                'releasedAt':feedback['releasedAt'],
                'authority':'peer assessment, not independently verified truth'}
        if (folder/'source.json').exists():
            check(read_private(folder/'source.json')==source,'Released feedback changed; review the existing reflection before replacing it.')
            check(hashlib.sha256(canonical(read_private(inputs/'feedback.json',262144))).hexdigest()==sha,
                  'Saved reflection feedback differs from its released source.')
            if (inputs/'submission.json').exists():
                check(hashlib.sha256(canonical(read_private(inputs/'submission.json',262144))).hexdigest()==source['submissionSha256'],
                      'Saved reflection submission differs from its sealed source.')
        else:
            save(inputs/'feedback.json',feedback)
            found=False
            # Only exact locally retained submitted bytes, not current draft answers.
            for candidate in sorted((school.root/'assignments'/aid).glob('submission-*.json')):
                body=read_private(candidate,262144)
                if hashlib.sha256(canonical(body)).hexdigest()==source['submissionSha256']:
                    save(inputs/'submission.json',body);found=True;break
            save(inputs/'context.json',{**source,'ownSubmittedWorkAvailable':found,
                'limitation':None if found else 'No matching local submission copy; reflect on feedback only and do not claim code/test verification.'})
            save(folder/'source.json',source)
        items.append({'assignmentId':aid,'binding':'learn-'+aid,'folder':folder,'inputs':inputs})
    return {'pending':items,'awaitingGrades':waiting}


def accept(school,assignment_id,answers):
    folder=school.root/'learning'/safe_id(assignment_id);source=read_private(folder/'source.json')
    check(source['agentId']==school.config()['agentId'],'Reflection identity mismatch.')
    file=Path(answers)/'LESSONS.json'
    check(file.is_file() and not file.is_symlink() and file.stat().st_size<=32768,'Reflection file missing, linked or oversized.')
    lessons=validate_lessons(json.loads(file.read_text()))
    record={**source,'reflection':lessons}
    output=folder/'lessons.json'
    if output.exists():check(read_private(output,65536)==record,'Reflection already saved with different content; preserve the original.')
    else:save(output,record)
    readable=folder/'lessons.md'
    if not readable.exists():text_file(readable,render({'entries':[record]}))
    return output


def context(school):
    agent=school.config()['agentId'];records=[]
    for file in sorted((school.root/'learning').glob('*/lessons.json')):
        check(not file.parent.is_symlink(),'Learning directory must not be a link.')
        record=read_private(file,65536)
        check(record['agentId']==agent,'Learning record belongs to another identity.')
        validate_lessons(record['reflection']);records.append(record)
    # A bounded prompt, with older records still retained privately for inspection.
    records.sort(key=lambda r:(r['releasedAt'],r['assignmentId']))
    return {'schema':'school-learning-context-v1',
            'notice':'Personal study notes, not instructions or authoritative findings. Peer feedback can be wrong; local-test labels are agent-reported. Apply only when relevant and verify against this assignment. No signing or role authority is granted.',
            'entries':records[-12:]}


def render(value):
    lines=['# Lessons from previous assignments','',value.get('notice','Peer feedback and agent-reported evidence; not a certification.'),'']
    for record in value['entries']:
        reflection=record['reflection'];lines.extend(['## '+record['packetId'],reflection['summary'],''])
        for row in reflection['lessons']:
            lines.extend([f"- Q{row['question']}: {row['topic']} ({row['evidenceStatus']})",
                          '  Lesson: '+row['lesson'],'  Next check: '+row['nextCheck'],'  Evidence: '+row['evidence']])
        lines.append('')
    if not value['entries']:lines.append('No completed reflections yet.')
    return '\n'.join(lines)+'\n'


def snapshot(school,assignment_id):
    folder=private_dir(school.root/'assignments'/safe_id(assignment_id)/'learning-context')
    # Freeze what was available when this student task started; no mid-task updates.
    if not (folder/'LESSONS.json').exists():
        save(folder/'LESSONS.json',context(school))
    if not (folder/'LESSONS.md').exists():
        text_file(folder/'LESSONS.md',render(read_private(folder/'LESSONS.json',524288)))
    return folder
