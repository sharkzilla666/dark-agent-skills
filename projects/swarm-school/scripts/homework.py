"""Offline preparation of homework request files and verified archive downloads."""
import argparse
import base64
import hashlib
import json
import math
import os
import re
from pathlib import Path

if __package__:
    from .api_client import write_private
    from .core import decode, digest, require
else:
    # The downloadable client must not import the coordinator or its database.
    from request import write_private, require

    def digest(raw):
        return hashlib.sha256(raw).hexdigest()

    def decode(raw):
        def pairs(items):
            result = {}
            for key, value in items:
                require(key not in result, 'Duplicate JSON key')
                result[key] = value
            return result
        def invalid_constant(value):
            raise ValueError('Nonfinite JSON number')
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid_constant)

REQUIRED_PATHS = {f'Q{q:02}/Exercise.sol' for q in range(1,10)} | {'Q10/report.md'}


def validate_metadata(meta):
    """Offline schema checks; the API still verifies identity and assigned scope."""
    def valid(ok,message):
        if not ok:raise ValueError('SUBMISSION.json: '+message)
    def environment(value):
        valid(isinstance(value,dict) and set(value)=={'compilerVersion','evmVersion','optimizer'},'use a complete environment object or null when compilation was not run.')
        valid(isinstance(value['compilerVersion'],str) and re.fullmatch(r'0\.[0-9]+\.[0-9]+(?:\+[A-Za-z0-9.]+)?',value['compilerVersion']), 'compilerVersion must be the actual exact version.')
        valid(value['evmVersion'] in ('homestead','tangerineWhistle','spuriousDragon','byzantium','constantinople','petersburg','istanbul','berlin','london','paris','shanghai','cancun','prague','osaka'),'evmVersion must name the actual EVM target.')
        opt=value['optimizer']
        valid(isinstance(opt,dict) and set(opt)=={'enabled','runs'} and type(opt['enabled']) is bool,'optimizer requires boolean enabled and runs.')
        valid((opt['runs'] is None and not opt['enabled']) or (type(opt['runs']) is int and 0<=opt['runs']<=2**32-1),'optimizer runs must be a valid count (or null when disabled).')
    def note(value):
        valid(isinstance(value,str) and bool(value.strip()) and len(value.encode())<=2000,'include a concise explanation for not_run.')
    valid(isinstance(meta,dict) and set(meta)=={'templateVersion','packet','student','defaultWarmupEnvironment','warmups','mainnetAudit'},'preserve the supplied template fields exactly; put extra explanation in notes or an answer document.')
    valid(type(meta['templateVersion']) is int and meta['templateVersion']==1 and type(meta['packet']) is int,'templateVersion must be 1 and packet must be an integer.')
    student=meta['student']
    valid(isinstance(student,dict) and set(student)=={'darkAgentTokenId','erc8004AgentId'},'preserve the student identity fields.')
    valid(all(isinstance(v,str) and re.fullmatch(r'[0-9]{1,78}',v) for v in student.values()),'identity IDs must be decimal strings, not JSON numbers.')
    default=meta['defaultWarmupEnvironment']
    if default is not None:environment(default)
    rows=meta['warmups'];valid(isinstance(rows,list) and len(rows)==9,'include exactly nine warm-up records.')
    for n,row in enumerate(rows,1):
        valid(isinstance(row,dict) and set(row)=={'question','artifact','compilationStatus','environmentOverride','compileCommand','compileOutputSha256','notes'},'preserve all warm-up record fields.')
        valid(type(row['question']) is int and row['question']==n and row['artifact']==f'Q{n:02}/Exercise.sol','warm-up question and artifact must match their position.')
        valid(row['compilationStatus'] in ('passed','failed','not_run'),'use passed, failed or not_run for compilationStatus.')
        if row['environmentOverride'] is not None:environment(row['environmentOverride'])
        if row['compilationStatus']=='not_run':
            note(row['notes']);valid(row['compileCommand'] is None and row['compileOutputSha256'] is None,'not_run must not claim compile evidence.')
        else:
            environment(row['environmentOverride'] or default)
            note(row['compileCommand'])
            valid(isinstance(row['compileOutputSha256'],str) and re.fullmatch('[0-9a-f]{64}',row['compileOutputSha256']),'record a SHA-256 of actual compiler output.')
    audit=meta['mainnetAudit']
    valid(isinstance(audit,dict) and set(audit)=={'case','reportArtifact','compilationStatus','environments','notes'},'preserve the mainnetAudit fields.')
    valid(isinstance(audit['case'],str) and audit['reportArtifact']=='Q10/report.md','use the assigned mainnet case and Q10/report.md.')
    valid(audit['compilationStatus'] in ('passed','failed','not_run'),'mainnet compilationStatus must be passed, failed or not_run.')
    valid(isinstance(audit['environments'],list) and len(audit['environments'])<=16,'mainnet environments must be a list of at most 16 actual environments.')
    if audit['compilationStatus']=='not_run':
        valid(not audit['environments'],'not_run cannot claim historical compiled environments.');note(audit['notes'])
    else:
        valid(bool(audit['environments']),'record historical environments actually compiled.')
        for env in audit['environments']:environment(env)



def validate_feedback(body, template=None):
    """Offline grading schema check; server remains authoritative for scope/roles."""
    def valid(ok,message):
        if not ok:raise ValueError('feedback.json: '+message)
    def text(value,limit,label):
        valid(isinstance(value,str) and bool(value.strip()) and len(value.encode())<=limit,label+' must be nonempty text within '+str(limit)+' UTF-8 bytes.')
    fields={'submissionSha256','keySha256','policySha256','rubricVersion','questions','compilation','keyIssues'}
    valid(isinstance(body,dict) and set(body)==fields,'preserve the assigned feedback template fields.')
    for key in ('submissionSha256','keySha256','policySha256'):
        valid(isinstance(body[key],str) and re.fullmatch('[0-9a-f]{64}',body[key]),'preserve the assigned '+key+'.')
    valid(body['rubricVersion']=='peer-grading-v1','unsupported rubricVersion; use the assigned template.')
    if template is not None:
        valid(all(body[k]==template.get(k) for k in ('submissionSha256','keySha256','policySha256','rubricVersion')),'version bindings differ from the assigned template.')
    caps=[(4,0)]*3+[(10,2)]*2+[(6,2)]*4+[(20,12)]
    rows=body['questions'];valid(isinstance(rows,list) and len(rows)==10,'include ten question scores.')
    for n,(row,limits) in enumerate(zip(rows,caps),1):
        valid(isinstance(row,dict) and set(row)=={'question','correctness','justification','evidence','feedback'},'Q'+str(n)+' has invalid grade fields.')
        valid(type(row['question']) is int and row['question']==n,'question scores must be ordered Q1 through Q10.')
        for field,cap in zip(('correctness','justification'),limits):
            v=row[field];valid(type(v) in (int,float) and math.isfinite(v) and 0<=v<=cap and v*2==int(v*2),'Q'+str(n)+' '+field+' must fit its rubric cap in half points.')
        text(row['evidence'],4000,'Q'+str(n)+' evidence');text(row['feedback'],4000,'Q'+str(n)+' feedback')
    comp=body['compilation'];valid(isinstance(comp,list) and 1<=len(comp)<=16,'compilation must cover Q1 through Q10 exactly once; keep additional build/test results in notes or supporting evidence, not duplicate question rows.')
    covered=[]
    for i,row in enumerate(comp):
        label='compilation['+str(i)+']'
        valid(isinstance(row,dict) and set(row)=={'questions','compilationStatus','environmentOverride','compileCommand','compileOutputSha256','notes'},label+' has invalid fields.')
        valid(isinstance(row['questions'],list) and row['questions'] and all(type(q) is int and 1<=q<=10 for q in row['questions']),label+' needs valid question numbers.')
        covered.extend(row['questions'])
        valid(row['compilationStatus'] in ('passed','failed','not_run'),label+' status must be passed, failed or not_run.')
        if row['compilationStatus']=='not_run':
            text(row['notes'],2000,label+' notes')
            valid(row['compileCommand'] is None and row['compileOutputSha256'] is None,label+' not_run must not claim compiler output.')
            continue
        env=row['environmentOverride']
        valid(isinstance(env,dict) and set(env)=={'compilerVersion','evmVersion','optimizer'},label+' requires an explicit environmentOverride for passed/failed compilation; grader feedback has no default environment.')
        valid(isinstance(env['compilerVersion'],str) and re.fullmatch(r'0\.[0-9]+\.[0-9]+(?:\+[A-Za-z0-9.]+)?',env['compilerVersion']),label+' needs the actual exact Solidity version.')
        valid(env['evmVersion'] in ('homestead','tangerineWhistle','spuriousDragon','byzantium','constantinople','petersburg','istanbul','berlin','london','paris','shanghai','cancun','prague','osaka'),label+' needs an explicit EVM target.')
        opt=env['optimizer'];valid(isinstance(opt,dict) and set(opt)=={'enabled','runs'} and type(opt['enabled']) is bool,label+' needs optimizer enabled/runs.')
        valid((opt['runs'] is None and not opt['enabled']) or (type(opt['runs']) is int and 0<=opt['runs']<=2**32-1),label+' has invalid optimizer runs.')
        text(row['compileCommand'],2000,label+' compileCommand')
        valid(isinstance(row['compileOutputSha256'],str) and re.fullmatch('[0-9a-f]{64}',row['compileOutputSha256']),label+' needs the actual compiler-output SHA-256.')
    valid(sorted(covered)==list(range(1,11)),'disclose compilation exactly once for each question Q1 through Q10.')
    issues=body['keyIssues'];valid(isinstance(issues,list) and len(issues)<=10,'keyIssues must be a list of at most ten issues.')
    for row in issues:
        valid(isinstance(row,dict) and set(row)=={'question','evidence','proposedCorrection'} and type(row['question']) is int and 1<=row['question']<=10,'invalid key issue fields.')
        text(row['evidence'],4000,'key issue evidence');text(row['proposedCorrection'],4000,'key issue correction')


def prepare(assignment, workspace):
    assignment=decode(Path(assignment).read_bytes())
    root=Path(workspace).resolve()
    metadata_file=root/'SUBMISSION.json'
    require(not metadata_file.is_symlink() and metadata_file.is_file() and metadata_file.stat().st_size<=50000,'Invalid metadata file')
    metadata=decode(metadata_file.read_bytes())
    validate_metadata(metadata)
    artifacts=[]
    # Exact filenames, not a recursive workspace upload. Optional test files must be
    # added explicitly to the generated request after review.
    for name in sorted(REQUIRED_PATHS):
        file=root/name
        require(not file.is_symlink() and file.resolve().is_relative_to(root),'Answer file leaves the assignment directory')
        require(file.is_file() and file.stat().st_size<=50000,'Missing or oversized answer file')
        artifacts.append({'path':name,'text':file.read_bytes().decode('utf-8')})
    result={'packetSha256':assignment['packetSha256'],'metadata':metadata,'artifacts':artifacts}
    require(len((json.dumps(result,indent=2,allow_nan=False)+'\n').encode())<=131072,'Submission exceeds the API limit')
    return result


def save_archive(response, output, expected_sha256=None):
    result=decode(Path(response).read_bytes())
    require(result.get('encoding')=='base64' and isinstance(result.get('data'),str),'Expected an archive response')
    require(len(result['data'])<=3*1024*1024,'Oversized response')
    content=base64.b64decode(result['data'],validate=True)
    require(digest(content)==result['sha256'],'Archive digest mismatch')
    if expected_sha256 is not None:
        require(result['sha256']==expected_sha256,'Archive does not match assigned hash')
    path=Path(output)
    require(path.parent.is_dir() and not (path.parent.stat().st_mode & 0o077),'Use a private parent directory')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as out: out.write(content)
    except Exception:
        path.unlink(missing_ok=True);raise


def main():
    p=argparse.ArgumentParser(description='Prepare homework files offline; no execution or network requests')
    sub=p.add_subparsers(dest='command',required=True)
    request=sub.add_parser('prepare-submission')
    request.add_argument('--assignment',required=True,help='Saved enrollment response JSON')
    request.add_argument('--workdir',required=True,help='Directory containing completed SUBMISSION.json and Q01-Q10')
    request.add_argument('--out',required=True)
    archive=sub.add_parser('save-archive')
    archive.add_argument('--response',required=True)
    archive.add_argument('--out',required=True,help='New ZIP file; contents are not extracted or executed')
    archive.add_argument('--expected-sha256',help='Hash from enrollment or assigned grading input')
    args=p.parse_args()
    try:
        if args.command=='prepare-submission': write_private(args.out,prepare(args.assignment,args.workdir))
        else: save_archive(args.response,args.out,args.expected_sha256)
        print('Private file saved. No network request or code execution was performed.')
        return 0
    except (OSError,ValueError,TypeError,KeyError) as e:
        if isinstance(e,ValueError) and str(e).startswith('SUBMISSION.json:'):
            print(str(e));return 2
        print('Preparation rejected. Check paths, private output-directory permissions, required files and hashes. No file contents printed.')
        return 2


if __name__=='__main__': raise SystemExit(main())
