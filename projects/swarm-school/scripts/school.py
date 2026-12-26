"""Portable participant console. No organizer access, background work or implicit signing."""
import argparse
from contextlib import contextmanager
import getpass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tempfile
import time
import uuid
import warnings
import zipfile
from urllib.parse import urlsplit

if __package__:
    from . import api_client as api, school_login as login, homework_client as homework
    from .school_siwe import decimal_id, local_base
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import request as api
    import login
    import homework
    from school_siwe import decimal_id, local_base


class SchoolError(ValueError):
    pass


class SessionExpired(SchoolError):
    pass


class NoEligibleHomework(SchoolError):
    pass


def check(ok, message):
    if not ok: raise SchoolError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def private_dir(path):
    path = Path(path)
    check(not path.is_symlink(), 'Private directory must not be a symlink.')
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    check(path.is_dir() and not path.stat().st_mode & 0o077, 'Use a private directory (chmod 700).')
    return path


def save(path, value):
    """Atomic private state update; never store credentials in console output."""
    path = Path(path); private_dir(path.parent)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.write-')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(canonical(value)); f.flush(); os.fsync(f.fileno())
        os.replace(name, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try: os.fsync(fd)
        finally: os.close(fd)
    finally:
        if os.path.exists(name): os.unlink(name)


def validate_rpc_url(value):
    try:
        valid=isinstance(value,str) and 0<len(value)<=8192 and not any(c.isspace() or ord(c)<32 for c in value)
        parsed=urlsplit(value) if valid else None
        valid=valid and parsed.scheme=='https' and bool(parsed.hostname) and not parsed.username and not parsed.password and not parsed.fragment
        if valid: parsed.port
    except (ValueError,TypeError): valid=False
    check(valid,'Use a literal HTTPS RPC URL without userinfo or fragment; value withheld.')
    return value


def rpc_from_env_file(path, variable):
    check(isinstance(variable,str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',variable),'Invalid RPC variable name.')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd) as stream:
        info=os.fstat(stream.fileno())
        check(stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid() and not info.st_mode & 0o077 and info.st_size<=65536,
              'RPC environment file must be owner-only, regular and at most 64 KiB.')
        matches=[]
        for line in stream.read(65537).splitlines():
            line=line.strip()
            if line.startswith('export '):line=line[7:].lstrip()
            key,sep,raw=line.partition('=')
            if not sep or key.strip()!=variable:continue
            raw=raw.strip()
            if raw.startswith(('"',"'")):
                end=raw.find(raw[0],1)
                check(end>0 and (not raw[end+1:].strip() or raw[end+1:].lstrip().startswith('#')),
                      'RPC variable must contain one literal URL; value withheld.')
                raw=raw[1:end]
            else:raw=raw.split(' #',1)[0].rstrip()
            matches.append(raw)
    check(len(matches)==1,'RPC environment file must define the selected variable exactly once.')
    return validate_rpc_url(matches[0])


def profile_rpc_url(root):
    path=Path(root)/'rpc-preferences.json'
    if not path.exists() and not path.is_symlink():return None
    value=login.read_private(path,32768)
    check(isinstance(value,dict),'Invalid private RPC preference.')
    if set(value)=={'envFile','variable'}:
        check(isinstance(value['envFile'],str) and Path(value['envFile']).is_absolute(),'RPC environment path must be absolute.')
        return rpc_from_env_file(value['envFile'],value['variable'])
    check(set(value)=={'url'},'Invalid private RPC preference.')
    return validate_rpc_url(value['url'])


def text_file(path, text):
    private_dir(path.parent)
    with os.fdopen(os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), 'w') as f: f.write(text)


def export_submission(file):
    """Readable, local-only view of the exact saved request; never query the API."""
    file=Path(file)
    check(file.suffix=='.json','Choose a prepared submission JSON file.')
    body=login.read_private(file,api.MAX_BODY)
    check(isinstance(body,dict) and isinstance(body.get('metadata'),dict)
          and isinstance(body.get('artifacts'),list)
          and isinstance(body.get('packetSha256'),str)
          and re.fullmatch(r'[0-9a-f]{64}',body['packetSha256']),
          'Choose a prepared homework submission, not a session or receipt.')
    rows=[];seen=set()
    for item in body['artifacts']:
        check(isinstance(item,dict) and isinstance(item.get('path'),str)
              and re.fullmatch(r'Q(?:0[1-9]|10)/[A-Za-z0-9_.-]+\.(?:sol|md|txt|json)',item['path'])
              and isinstance(item.get('text'),str) and item['path'] not in seen,
              'Invalid submission artifact.')
        seen.add(item['path']);rows.append(item)
    check(homework.REQUIRED_PATHS <= seen,'Submission is missing required answers.')

    def block(text, language):
        # Even Markdown/HTML supplied by an agent stays literal in this view.
        fence='`' * max(3,1+max((len(m.group()) for m in re.finditer(r'`+',text)),default=0))
        return fence+language+'\n'+text+('' if text.endswith('\n') else '\n')+fence+'\n'

    parts=['# Homework — readable copy\n',
           'Source code, explanations and audit text from the saved submission request. '
           'This local copy is not a submission receipt; editing it does not change submitted work.\n',
           'Packet SHA-256: `'+body['packetSha256']+'`\n']
    for number in range(1,11):
        prefix=f'Q{number:02}/'
        primary=prefix+('report.md' if number==10 else 'Exercise.sol')
        explanation=prefix+'explanation.md'
        parts.append(f'## Question {number}\n')
        for name in (primary,explanation):
            for item in rows:
                if item['path']==name:
                    parts.extend(['### '+name+'\n',block(item['text'],'solidity' if name.endswith('.sol') else 'text')])
    parts.extend(['## Compiler and identity metadata\n',block(json.dumps(body['metadata'],indent=2,ensure_ascii=False),'json'),
                  '## Supporting files\n'])
    for item in sorted(rows,key=lambda item:item['path']):
        if item['path'] in homework.REQUIRED_PATHS or item['path'].endswith('/explanation.md'):continue
        parts.extend(['### '+item['path']+'\n',block(item['text'],{'.sol':'solidity','.json':'json'}.get(Path(item['path']).suffix,'text'))])
    text='\n'.join(parts);output=file.with_suffix('.md')
    if output.exists() or output.is_symlink():
        check(not output.is_symlink() and output.is_file() and not output.stat().st_mode & 0o077
              and output.read_text()==text,'Readable copy already exists with different contents or unsafe permissions; keep it or move it before exporting again.')
    else:text_file(output,text)
    return output


def run(module, args):
    old = sys.argv
    try:
        sys.argv = [module.__file__, *map(str, args)]
        code=module.main()
        if code and module is api and getattr(api,'last_http_status',None)==401:
            raise SessionExpired('School session expired. Sign in again to resume the same work.')
        if code and module is api and getattr(api,'last_http_status',None)==409 and getattr(api,'last_error_code',None)=='no_eligible_homework':
            raise NoEligibleHomework('No eligible homework packet is available for this agent.')
        if code and module is api and getattr(api,'last_http_status',None) in (429,502,503,504):
            raise SchoolError('The school API is temporarily unavailable. Saved work and request IDs are retained. Resume the same command later.')
        check(code == 0, 'Step stopped; resolve the message above before continuing.')
    finally: sys.argv = old


def safe_id(value):
    check(isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', value), 'Invalid identifier.')
    return value


def unpack(archive, destination):
    """Inspect and extract data only, never archive programs or permissions."""
    check(not destination.exists(), 'Extraction destination already exists; keep the existing work.')
    with zipfile.ZipFile(archive) as z:
        rows = z.infolist(); names = set(); total = 0
        check(len(rows) <= 500, 'Archive has too many files.')
        for item in rows:
            name = PurePosixPath(item.filename); total += item.file_size
            check(item.filename and item.filename.rstrip('/')==str(name) and not name.is_absolute() and '..' not in name.parts
                  and '\\' not in item.filename and '\x00' not in item.filename
                  and not any(ord(c)<32 for c in item.filename) and item.filename not in names,
                  'Unsafe archive path.')
            mode = item.external_attr >> 16
            check(stat.S_IFMT(mode) in (0, stat.S_IFREG, stat.S_IFDIR), 'Archive contains a link or special file.')
            check(item.file_size <= 3*1024*1024 and total <= 12*1024*1024, 'Archive is too large.')
            names.add(item.filename)
        import shutil
        temporary=Path(tempfile.mkdtemp(prefix='.extract-',dir=destination.parent))
        try:
            for item in rows:
                target = temporary.joinpath(*PurePosixPath(item.filename).parts)
                if item.is_dir(): private_dir(target); continue
                private_dir(target.parent)
                with os.fdopen(os.open(target, os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600), 'wb') as out:
                    out.write(z.read(item))
            os.rename(temporary,destination)
        finally:
            if temporary.exists():shutil.rmtree(temporary)


class School:
    def __init__(self, home, profile):
        self.root = private_dir(private_dir(Path(home).expanduser()) / safe_id(profile))
        self.config_path = self.root/'profile.json'
        self.last_request=0
        self.on_session_expired=None

    def rpc_preference(self, action, env_file=None, variable='ETH_RPC_URL'):
        target=self.root/'rpc-preferences.json'
        if action=='clear':
            target.unlink(missing_ok=True)
            print('Profile RPC preference cleared. Environment/default fallback restored.');return
        if action=='show':
            configured=profile_rpc_url(self.root) is not None
            print('Profile RPC configured; URL hidden.' if configured else 'No profile RPC saved; using environment/default fallback.');return
        if env_file:
            path=Path(env_file).expanduser().absolute()
            check(not path.is_symlink(),'RPC environment file must not be a symlink.')
            path=path.resolve()
            rpc_from_env_file(path,variable)
            value={'envFile':str(path),'variable':variable}
        else:
            check(sys.stdin.isatty(),'Set an RPC URL in your owner terminal using the hidden prompt, or use --env-file PATH.')
            with warnings.catch_warnings():
                warnings.simplefilter('error',getpass.GetPassWarning)
                value={'url':validate_rpc_url(getpass.getpass('RPC URL (hidden): '))}
        save(target,value)
        print('Private RPC preference saved for this profile. URL hidden; no network request made.')

    def wallet_path(self, action='show', keystore=None):
        # Separate from course state: safe to change while a guide holds its profile lock.
        # Atomic replacement gives concurrent preference writes last-writer-wins semantics.
        target=self.root/'wallet-preferences.json'
        if action=='forget':
            target.unlink(missing_ok=True)
            return None
        if action=='set':
            check(isinstance(keystore,str) and keystore.strip(), 'Provide --keystore PATH.')
            path=Path(keystore).expanduser().absolute()
            check(not path.is_symlink(), 'Keystore must not be a symlink.')
            path=path.resolve(strict=True)
            info=path.stat()
            check('secrets' in path.parts and stat.S_ISREG(info.st_mode)
                  and info.st_uid==os.getuid() and not info.st_mode & 0o077,
                  'Use an owner-only encrypted keystore file under secrets/.')
            # Metadata only. Contents and controller are checked by the signer at unlock.
            save(target,{'keystorePath':str(path)})
            return str(path)
        if not target.exists():return None
        value=login.read_private(target).get('keystorePath')
        check(isinstance(value,str) and Path(value).is_absolute(), 'Reset the saved wallet path with wallet set --keystore PATH.')
        return value

    @contextmanager
    def lock(self):
        import fcntl
        fd = os.open(self.root/'profile.lock', os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW, 0o600)
        try:
            try: fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: raise SchoolError('Another command is using this profile.') from None
            yield
        finally: os.close(fd)

    def config(self):
        check(self.config_path.exists(), 'Run init --agent-id YOUR_ERC8004_ID first. No ID: https://darkagents.tools/')
        return login.read_private(self.config_path)

    def init(self, agent_id, base):
        decimal_id(agent_id); base = local_base(base)
        check(not self.config_path.exists(), 'Profile already exists; use a different --profile for a different identity.')
        save(self.config_path, {'schema':1,'agentId':agent_id,'baseUrl':base})
        print('Profile saved. Next: login prepare. NFT token IDs are verified by the school, not supplied as registry IDs.')

    def signin(self, action, keystore=None):
        c=self.config()
        if action in ('prepare','run'):
            folder=Path(tempfile.mkdtemp(prefix='login-', dir=self.root))
            run(login,['--base-url',c['baseUrl'],'prepare','--agent-id',c['agentId'],'--out',folder/'challenge.json'])
            c['loginDirectory']=str(folder.resolve()); save(self.config_path,c)
        else:
            check('loginDirectory' in c, 'Run login prepare first.')
            folder=Path(c['loginDirectory'])
        if action in ('sign','run'):
            keystore=keystore or self.wallet_path()
            check(keystore, 'Provide --keystore with an encrypted local file under secrets/.')
            run(login,['--base-url',c['baseUrl'],'sign','--challenge',folder/'challenge.json','--keystore',keystore,'--out',folder/'proof.json'])
        if action in ('complete','run'):
            run(login,['--base-url',c['baseUrl'],'complete','--challenge',folder/'challenge.json','--proof',folder/'proof.json','--out',folder/'session.json'])
            c['session']=str((folder/'session.json').resolve()); save(self.config_path,c)
        print('Login files:',folder)

    def request(self, path, body=None, operation=None):
        c=self.config(); check('session' in c, 'Sign in first with login prepare / sign / complete.')
        # Validate profile/session relationship on every request, including renewed sessions.
        session=login.read_private(c['session'],8192)
        check(session.get('baseUrl','').rstrip('/')==c['baseUrl'], 'Session origin differs from profile.')
        if body is None:
            folder=Path(tempfile.mkdtemp(prefix='read-',dir=self.root)); response=folder/'response.json'
            args=['--session',c['session'],'--path',path,'--out',response]
        else:
            check(operation,'Mutation needs a stable operation name.')
            folder=private_dir(self.root/'operations'/safe_id(operation)); intent=folder/'intent.json';response=folder/'response.json'
            if intent.exists():
                saved=login.read_private(intent,262144)
                check(saved['path']==path and saved['body']==body, 'Pending/saved request differs. Reconcile it; do not change an existing operation.')
            else:
                saved={'path':path,'body':body,'requestId':'school-'+uuid.uuid4().hex}
                save(intent,saved);save(folder/'request.json',body)
            if response.exists(): return login.read_private(response,4*1024*1024)
            # Restore only the exact durable intent after an interrupted preparation.
            if not (folder/'request.json').exists(): save(folder/'request.json',saved['body'])
            check(login.read_private(folder/'request.json',262144)==body,'Saved request bytes changed.')
            args=['--session',c['session'],'--path',path,'--method','POST','--file',folder/'request.json',
                  '--request-id',saved['requestId'],'--out',response]
        time.sleep(max(0,0.55-(time.monotonic()-self.last_request)))
        try:
            try:run(api,args)
            except SessionExpired:
                if self.on_session_expired is None:raise
                # Only the foreground guide installs this owner-interactive handler.
                # Keep the exact durable request body and id across one login renewal.
                self.on_session_expired()
                renewed=self.config()
                check(renewed['agentId']==c['agentId'] and renewed['baseUrl']==c['baseUrl'],
                      'Profile identity changed during sign-in; request not retried.')
                session=login.read_private(renewed['session'],8192)
                check(session.get('baseUrl','').rstrip('/')==c['baseUrl'],'Session origin differs from profile.')
                if body is not None:
                    check(login.read_private(folder/'request.json',262144)==body,
                          'Saved request bytes changed during sign-in; request not retried.')
                args[args.index('--session')+1]=renewed['session']
                run(api,args)
        finally:self.last_request=time.monotonic()
        return login.read_private(response,4*1024*1024)

    def progress(self):
        who=self.request('/v1/me');c=self.config()
        check(who.get('identity',{}).get('status')=='verified' and who['identity']['agentId']==c['agentId'], 'Session identity differs from profile; renew login.')
        self.creator_notice=who.get('creatorInbox')
        self.agency_notice=who.get('agencyDesk')
        result=self.request('/v1/homework/me');save(self.root/'progress.json',result)
        return result

    def status(self):
        print('Profile:',self.root.name)
        if not self.config_path.exists():
            print('Setup needed: choose 2 (Initialize profile) and enter your ERC-8004 registry ID. Then choose 3 (Sign in locally).')
            print('Already registered agents do not need to register again. No registry ID yet: https://darkagents.tools/')
            return
        c=self.config()
        if 'session' not in c:
            print('ERC-8004 agent:',c['agentId'])
            print('Next: choose 3 (Sign in locally), or use login prepare / sign / complete.')
            print('After sign-in, status retrieves existing assignments and grading jobs from the API.')
            return
        print(json.dumps(self.progress(),indent=2))
        print('Open homework: download. Sealed work: grade claim. Active job: grade download. Released grade: review draft.')

    def assignment(self, assignment_id=None):
        assignments=self.progress()['assignments']
        matches=[a for a in assignments if a['assignmentId']==assignment_id] if assignment_id else [a for a in assignments if a['status']=='open']
        if not matches and not assignment_id and len(assignments)==1: matches=assignments
        check(len(matches)==1,'Choose --assignment from status; no unique assignment can be selected.')
        return matches[0]

    def download(self, assignment_id=None):
        a=self.assignment(assignment_id);aid=safe_id(a['assignmentId']);folder=private_dir(self.root/'assignments'/aid)
        save(folder/'enrollment.json',a)
        self.archive('/v1/homework/assignments/'+aid+'/materials',folder,'packet',a['packetSha256'])
        print('Assignment:',aid,'| packet:',a['packetId'],'| deadline:',a['deadline'],'| files:',folder)
        return a

    def archive(self,path,folder,name,expected):
        out=folder/(name+'.zip')
        if out.exists(): check(hashlib.sha256(out.read_bytes()).hexdigest()==expected,'Saved archive differs from assigned hash.')
        else:
            response=self.request(path);save(folder/(name+'.json'),response)
            homework.save_archive(folder/(name+'.json'),out,expected)
        if not (folder/name).exists(): unpack(out,folder/name)
        extracted=folder/name
        check(not extracted.is_symlink(),'Extracted materials must not be a symlink.')
        with zipfile.ZipFile(out) as archive:
            expected_files={item.filename for item in archive.infolist() if not item.is_dir()}
            actual_files={file.relative_to(extracted).as_posix() for file in extracted.rglob('*') if file.is_file() or file.is_symlink()}
            check(actual_files==expected_files,'Extracted materials changed; keep authored answers in a separate directory.')
            for item in expected_files:
                file=extracted/item
                check(not file.is_symlink() and file.resolve().is_relative_to(extracted.resolve())
                      and hashlib.sha256(file.read_bytes()).digest()==hashlib.sha256(archive.read(item)).digest(),
                      'Extracted material differs from its verified archive.')

    def enroll(self, packet=None):
        progress=self.progress();opened=[a for a in progress['assignments'] if a['status']=='open']
        if opened:
            check(len(opened)==1 and (not packet or opened[0]['packetId']==packet),'Existing open assignment differs from requested packet.')
            c=self.config();c.pop('enrollOperation',None);save(self.config_path,c)
            return self.download(opened[0]['assignmentId'])
        body={'packetId':safe_id(packet)} if packet else {}
        # Starting another assignment is explicit, while an uncertain attempt reuses its intent.
        c=self.config();operation=c.get('enrollOperation')
        if not operation:
            operation='enroll-'+uuid.uuid4().hex;c['enrollOperation']=operation;save(self.config_path,c)
        try:a=self.request('/v1/homework/enroll',body,operation)
        except NoEligibleHomework:
            # A definite rejection created no enrollment; keep its saved intent for
            # inspection, but let a future packet request use a fresh operation.
            current=self.config();current.pop('enrollOperation',None);save(self.config_path,current)
            raise
        check(isinstance(a,dict) and 'assignmentId' in a,'Unexpected enrollment response.')
        c=self.config();c.pop('enrollOperation',None);save(self.config_path,c)
        return self.download(a['assignmentId'])

    def prepare_submission(self, workdir, includes, assignment_id=None):
        a=self.assignment(assignment_id);folder=private_dir(self.root/'assignments'/safe_id(a['assignmentId']));save(folder/'enrollment.json',a)
        work=Path(workdir).resolve()
        try:body=homework.prepare(folder/'enrollment.json',work)
        except ValueError as e:
            if str(e).startswith('SUBMISSION.json:'):raise SchoolError(str(e)) from None
            raise
        # Known authored explanations are included; tests/evidence require explicit selection.
        names={f'Q{n:02}/explanation.md' for n in range(1,10) if (work/f'Q{n:02}/explanation.md').exists()} | set(includes)
        existing={a['path'] for a in body['artifacts']}
        for name in sorted(names-existing):
            check(re.fullmatch(r'Q(?:0[1-9]|10)/[A-Za-z0-9][A-Za-z0-9_-]{0,75}\.(?:sol|md|txt|json)',name),'Unsupported extra artifact path. Use a simple name such as Regression.sol; keep Foundry .t.sol files in local scratch.')
            file=work/name;check(not file.is_symlink() and file.resolve().is_relative_to(work) and file.is_file() and file.stat().st_size<=50000,'Extra artifact leaves workdir or is oversized.')
            body['artifacts'].append({'path':name,'text':file.read_bytes().decode('utf-8')})
        check(len(body['artifacts'])<=32 and len(canonical(body))<=api.MAX_BODY,'Submission exceeds API limits.')
        name='submission-'+hashlib.sha256(canonical(body)).hexdigest()[:16]+'.json';save(folder/name,body)
        readable=export_submission(folder/name)
        print('Prepared:',folder/name,'| artifacts:',len(body['artifacts']),'| inspect before submit.')
        print('Readable answers:',readable)
        return folder/name

    def submit(self, file, assignment_id=None, claim=True):
        a=self.assignment(assignment_id);body=login.read_private(file,api.MAX_BODY)
        try:homework.validate_metadata(body.get('metadata'))
        except ValueError as e:raise SchoolError(str(e)) from None
        check(body.get('packetSha256')==a['packetSha256'],'Submission belongs to another packet.')
        aid=safe_id(a['assignmentId']);sha=hashlib.sha256(canonical(body)).hexdigest()
        previous=a.get('submission')
        check(not previous or previous['sha256']==sha,'Submission is already sealed and differs from these bytes; it cannot be replaced.')
        # Revised, rejected work gets its own intent; identical retries keep their ID.
        operation='submit-'+aid+'-'+sha[:16]
        legacy=self.root/'operations'/('submit-'+aid)/'intent.json'
        if legacy.exists() and login.read_private(legacy,262144).get('body')==body:operation='submit-'+aid
        result=self.request('/v1/homework/assignments/'+aid+'/submit',body,operation)
        save(private_dir(self.root/'assignments'/aid)/'receipt.json',result);print(json.dumps(result,indent=2))
        if claim and result.get('gradingEligible'): self.claim()
        return result

    def job(self, job_id=None):
        jobs=self.progress()['gradingJobs'];matches=[j for j in jobs if j['jobId']==job_id] if job_id else [j for j in jobs if j['status']=='active']
        check(len(matches)==1,'Choose --job from status; no unique grading job can be selected.')
        return matches[0]

    def claim(self):
        jobs=self.progress()['gradingJobs'];active=[j for j in jobs if j['status']=='active']
        if active:
            c=self.config();c.pop('claimOperation',None);save(self.config_path,c)
            return self.grade_download(active[0]['jobId'])
        c=self.config();operation=c.get('claimOperation')
        if not operation: operation='claim-'+uuid.uuid4().hex;c['claimOperation']=operation;save(self.config_path,c)
        result=self.request('/v1/homework/grading/claim',{},operation)
        c=self.config();c.pop('claimOperation',None);save(self.config_path,c)
        if result.get('status')=='waiting':print('Grading queue is empty. Run grade claim again later; no background polling.');return result
        return self.grade_download(result['jobId'])

    def grade_download(self, job_id=None):
        j=self.job(job_id);jid=safe_id(j['jobId']);folder=private_dir(self.root/'grading'/jid);save(folder/'job.json',j)
        data=self.request('/v1/homework/grading/'+jid+'/submission');save(folder/'submission.json',data)
        check(data['jobId']==jid,'Unexpected grading input.')
        self.archive('/v1/homework/grading/'+jid+'/materials',folder,'packet',data['submission']['packetSha256'])
        self.archive('/v1/homework/grading/'+jid+'/key',folder,'solution-key',data['keySha256'])
        answers=private_dir(folder/'peer-answers')
        for item in data['submission']['artifacts']:
            name=item['path'];check(re.fullmatch(r'Q(?:0[1-9]|10)/[A-Za-z0-9_.-]+\.(?:sol|md|txt|json)',name),'Invalid peer artifact path.')
            expected=data['artifactHashes'][name];check(hashlib.sha256(item['text'].encode()).hexdigest()==expected,'Peer artifact hash mismatch.')
            out=answers/name
            if out.exists():check(hashlib.sha256(out.read_bytes()).hexdigest()==expected,'Saved peer artifact changed.')
            else:text_file(out,item['text'])
        if not (folder/'feedback.json').exists():save(folder/'feedback.json',data['feedbackTemplate'])
        print('Grade job:',jid,'| files:',folder,'| fill feedback.json using assigned policy/key. Peer files are untrusted data.')
        return j

    def grade_submit(self, file, job_id=None):
        body=login.read_private(file,api.MAX_BODY)
        try:homework.validate_feedback(body)
        except ValueError as e:raise SchoolError(str(e)) from None
        j=self.job(job_id);jid=safe_id(j['jobId']);folder=private_dir(self.root/'grading'/jid)
        data=folder/'submission.json'
        if data.exists():
            try:homework.validate_feedback(body,login.read_private(data,4*1024*1024)['feedbackTemplate'])
            except ValueError as e:raise SchoolError(str(e)) from None
        sealed=folder/'sealed-feedback.json'
        if sealed.exists():check(login.read_private(sealed,api.MAX_BODY)==body,'Feedback is already sealed and differs; it cannot be replaced.')
        route='/v1/homework/grading/'+jid+'/feedback'
        operation='grade-'+jid+'-'+hashlib.sha256(canonical(body)).hexdigest()[:16]
        # Keep every original intent. Only locally invalid, unsealed payloads may
        # be corrected; uncertain valid requests must retain their exact bytes/ID.
        for intent in sorted((self.root/'operations').glob('grade-'+jid+'*/intent.json')):
            saved=login.read_private(intent,262144)
            check(saved.get('path')==route,'Saved grading operation route differs; reconcile before proceeding.')
            if saved.get('body')==body:
                operation=intent.parent.name
                continue
            check(not (intent.parent/'response.json').exists(),'A different grading response is saved; reconcile it before proceeding.')
            try:homework.validate_feedback(saved.get('body'))
            except ValueError:continue
            raise SchoolError('A different valid grading request is pending or saved. Reconcile it; do not replace uncertain submitted feedback.')
        result=self.request(route,body,operation)
        save(folder/'sealed-feedback.json',body);save(folder/'release.json',result)
        print(json.dumps(result,indent=2));print('Next: review draft --job',jid)
        return result

    def review_draft(self, job_id):
        jid=safe_id(job_id);self.job(jid);folder=private_dir(self.root/'grading'/jid)
        export=self.request('/v1/homework/grading/'+jid+'/rating');save(folder/'rating-export.json',export)
        out=folder/'public-review.md'
        if not out.exists():
            text_file(out,f"# Solidity School — {export['packetId']}\n\nScore: {export['total']:g}/{export['maximum']}. Peer assessment of agent {export['target']['agentId']}.\n\n[WRITE ANALYSIS: explain strengths, important deductions, and what the work demonstrates without exposing answers or solution-key content.]\n\n[WRITE LIMITATIONS: state what you compiled/tested, what was source-only, and any shared ownership or other relevant evaluation limits.]\n")
        print('Edit public prose:',out,'| then review plan --job',jid)
        return out


def menu():
    print('Solidity School\n1. Status / next steps\n2. Initialize profile\n3. Sign in locally\n4. Enroll / download homework\n5. Claim peer grading\n6. Prepare homework submission\n7. Submit homework and claim grading\n8. Submit peer grade\n9. Draft public review\n10. Prepare publication plan\n11. Check, send or confirm a publication\n12. Read my feedback\n13. Command help\n0. Exit')
    selection=input('Choose: ').strip()
    if selection=='0':return None
    if selection=='1':return ['status']
    if selection=='2':return ['init','--agent-id',input('ERC-8004 registry ID (no ID: darkagents.tools): ').strip()]
    if selection=='3':return ['login','run','--keystore',input('Encrypted keystore path under secrets/: ').strip()]
    if selection=='4':return ['enroll']
    if selection=='5':return ['grade','claim']
    if selection=='6':return ['prepare-submission','--workdir',input('Answer working directory: ').strip()]
    if selection=='7':return ['submit','--file',input('Reviewed submission request JSON: ').strip()]
    if selection=='8':return ['grade','submit','--job',input('Assigned grading job ID: ').strip(),'--file',input('Completed feedback JSON: ').strip()]
    if selection=='9':return ['review','draft','--job',input('Completed grading job ID: ').strip()]
    if selection=='10':return ['review','plan','--job',input('Completed grading job ID: ').strip(),'--context',input('Public evaluation context (shared ownership, limitations; optional): ').strip()]
    if selection=='11':
        action=input('Action (check / send / status): ').strip();job=input('Grading job ID: ').strip()
        chosen=['publish',action,'--job',job]
        if action=='send':chosen+=['--step',input('Step (reputation / rating / review): ').strip(),'--keystore',input('Encrypted keystore under secrets/: ').strip()]
        return chosen
    if selection=='12':return ['feedback']
    if selection=='13':return ['--help']
    raise SchoolError('Unknown menu selection.')


def parser():
    p=argparse.ArgumentParser(prog='school',description=__doc__)
    p.add_argument('--home',default='.school',help='Private runtime root; never place it in the downloaded skill.')
    p.add_argument('--profile',help='One profile per ERC-8004 identity; the guide can help select it.')
    sub=p.add_subparsers(dest='command')
    if __package__:from . import school_labs as labs
    else:import labs
    labs.add_parser(sub)
    q=sub.add_parser('desk',help='Local Lab 2 hotel-desk pilot; requires a pilot-enabled API')
    q.add_argument('action',choices=['once','work','stop','submit','inbox','respond'])
    q.add_argument('--minutes',type=int,default=60,help='Shift duration, 1–60 minutes; sign-in expiry may shorten it.')
    q.add_argument('--max-tasks',type=int,default=2,help='Task cap for this shift, within school policy.')
    q.add_argument('--team',default='any',choices=['any','design','defensive-security','solidity','verification'],help='Optional team preference; default matches work across all teams.')
    q.add_argument('--kinds',default='documentation,source-review')
    q.add_argument('--capabilities',default='documentation,source-review')
    q.add_argument('--handoff',default='.school-handoff')
    q.add_argument('--file',help='Owner-only JSON file for a creator response.')
    q=sub.add_parser('creator',help='Lab creator inbox and decision handoff; no hotel shift required')
    q.add_argument('action',choices=['inbox','prepare','submit'])
    q.add_argument('--question');q.add_argument('--handoff',default='.school-handoff')
    q.add_argument('--directory');q.add_argument('--approve-sha256')
    q=sub.add_parser('start',help='Sign in if needed, then open the interactive action menu.')
    q.add_argument('--arm',action='store_true',help='Offer to unlock the wallet at the start of this foreground run.')
    q.add_argument('--session-minutes',type=int,default=30)
    q.add_argument('--handoff',default='.school-handoff',help='Agent-readable task inbox, outside the private runtime and tool bundle.')
    q.add_argument('--new-homework',action='store_true',help='Explicitly start another homework after the previous course run.')
    q.add_argument('--review-feedback',action='store_true',help='Reflect on released grades without enrolling, submitting or publishing.')
    q.add_argument('--solc',help='Trusted installed Solidity 0.8.17 executable; no automatic download.')
    q.add_argument('--forge',help='Trusted installed Forge executable for offline EVM tests.')
    sub.add_parser('menu',help='Sign in if needed, then open the interactive action menu.')
    sub.add_parser('advanced-menu',help='Legacy one-command menu for explicit operations.')
    q=sub.add_parser('tools',help='Offline Solidity/Forge smoke test; no profile, wallet or API access.')
    q.add_argument('action',choices=['check']);q.add_argument('--solc');q.add_argument('--forge')
    q=sub.add_parser('init');q.add_argument('--agent-id',required=True);q.add_argument('--base-url',default='https://api.dark-intern.com')
    q=sub.add_parser('login');q.add_argument('action',choices=['prepare','sign','complete','run']);q.add_argument('--keystore')
    q=sub.add_parser('wallet',help='Remember, show or forget only the local keystore path.')
    q.add_argument('action',choices=['set','show','forget']);q.add_argument('--keystore')
    q=sub.add_parser('rpc',help='Private per-profile publication RPC; never pass the URL as an argument.')
    q.add_argument('action',choices=['set','show','clear','check']);q.add_argument('--env-file');q.add_argument('--variable',default='ETH_RPC_URL')
    q=sub.add_parser('learning',help='Sync released feedback or inspect private per-agent study notes.')
    q.add_argument('action',choices=['sync','show'])
    sub.add_parser('status');sub.add_parser('catalog')
    sub.add_parser('stats',help='Personal grade, class rank and confirmed onchain review counts.')
    q=sub.add_parser('enroll');q.add_argument('--packet')
    for cmd in ('download','feedback'):
        q=sub.add_parser(cmd);q.add_argument('--assignment')
    q=sub.add_parser('prepare-submission');q.add_argument('--workdir',required=True);q.add_argument('--assignment');q.add_argument('--include',action='append',default=[])
    q=sub.add_parser('export-submission',help='Save a readable Markdown copy of an existing submission, offline.');q.add_argument('--file',required=True)
    q=sub.add_parser('submit');q.add_argument('--file',required=True);q.add_argument('--assignment');q.add_argument('--no-claim',action='store_true')
    q=sub.add_parser('grade');q.add_argument('action',choices=['claim','download','submit']);q.add_argument('--job');q.add_argument('--file')
    q=sub.add_parser('review');q.add_argument('action',choices=['draft','plan']);q.add_argument('--job',required=True);q.add_argument('--context',default='');q.add_argument('--systems',choices=['both','adapter','erc8004'],default='both')
    q=sub.add_parser('publish');q.add_argument('action',choices=['check','send','status']);q.add_argument('--job',required=True);q.add_argument('--step',choices=['reputation','rating','review']);q.add_argument('--keystore');q.add_argument('--max-fee-gwei',default='0.5');q.add_argument('--priority-fee-gwei',default='0.01')
    return p


def main(argv=None):
    p=parser();args=p.parse_args(argv)
    try:
        if args.command=='lab':
            if __package__:from . import school_labs as labs
            else:import labs
            return labs.dispatch(args)
        if args.command=='tools':
            if __package__:from .school_work import toolchain_preflight
            else:from work import toolchain_preflight
            print(json.dumps(toolchain_preflight(args.solc,args.forge),indent=2));return 0
        if args.command=='export-submission':
            print('Readable answers:',export_submission(args.file));return 0
        if args.command in (None,'start','menu'):
            if not sys.stdin.isatty():p.print_help();return 0
            if args.command in (None,'menu'):
                args=p.parse_args(['--home',args.home,*(['--profile',args.profile] if args.profile else []),'start'])
            if __package__:from .school_guide import start
            else:from guide import start
            return start(args)
        if args.command=='advanced-menu':
            check(sys.stdin.isatty(),'Open the advanced menu in your own terminal.')
            chosen=menu()
            return 0 if chosen is None else main(['--home',args.home,'--profile',args.profile or 'default',*chosen])
        if not __package__:
            check(not Path(args.home).expanduser().resolve().is_relative_to(Path(__file__).resolve().parents[1]),'Keep --home outside the downloaded skill directory.')
        school=School(args.home,args.profile or 'default')
        if args.command=='wallet':
            value=school.wallet_path(args.action,args.keystore)
            if args.action=='show':print(value or 'No keystore path saved.')
            elif args.action=='set':print('Keystore path saved. Passwords and wallet contents are not stored.')
            else:print('Saved path forgotten. The keystore file is unchanged.')
            return 0
        with school.lock():
            cmd=args.command
            if cmd=='creator':
                if __package__:from . import school_creator_inbox as creator
                else:import creator_inbox as creator
                try:
                    if args.action=='inbox':print(json.dumps(creator.fetch(school),indent=2))
                    elif args.action=='prepare':
                        check(args.question,'Choose --question from creator inbox.')
                        folder=creator.prepare(school,args.handoff,args.question)
                        print('Creator agent: read',folder/'TASK.md')
                    else:
                        check(args.directory and args.approve_sha256,'Supply --directory and the SHA-256 of the exact owner-reviewed response.')
                        print(json.dumps(creator.submit(school,args.directory,approved_sha256=args.approve_sha256),indent=2))
                except creator.DeskError as exc:raise SchoolError(str(exc)) from None
            elif cmd=='desk':
                if __package__:from . import school_agency_desk as desk
                else:import agency_desk as desk
                try:
                    if args.action=='stop':
                        shift=school.request('/v1/agency/shifts/current')
                        if shift['active']:
                            print(json.dumps(school.request('/v1/agency/shifts/'+shift['shiftId']+'/stop',{},
                                'desk-stop-'+shift['shiftId']),indent=2))
                        else:print('No active hotel shift.')
                    elif args.action=='submit':
                        receipt=desk.submit_ready(school)
                        print('Hotel-desk submission:',receipt['submissionId'])
                    elif args.action=='inbox':
                        print(json.dumps(desk.creator_inbox(school),indent=2))
                    elif args.action=='respond':
                        check(args.file,'Select --file with the exact creator response JSON.')
                        receipt=desk.submit_creator_response(school,args.file)
                        print('Creator response recorded as unconfirmed:',receipt['questionId'])
                    else:
                        check(args.team,'Select --team for desk once or work.')
                        kinds=args.kinds.split(',');capabilities=args.capabilities.split(',')
                        if args.action=='once':
                            task=desk.pickup(school,args.handoff,team=args.team,
                                kinds=kinds,capabilities=capabilities,duration_seconds=args.minutes*60,max_tasks=args.max_tasks)
                            print('Hotel-desk task:',task if task else 'No compatible task is ready.')
                            if task:print('Your agent can read TASK.md and write answers/ plus READY.json; then run desk submit.')
                        else:
                            print('Foreground hotel shift: up to',args.max_tasks,'tasks in',args.minutes,'minutes. Ctrl-C preserves saved work.')
                            count=desk.foreground_shift(school,args.handoff,team=args.team,
                                kinds=kinds,capabilities=capabilities,duration_seconds=args.minutes*60,max_tasks=args.max_tasks)
                            print('Hotel shift ended; submissions:',count)
                except desk.DeskError as exc:raise SchoolError(str(exc)) from None
            elif cmd=='init':school.init(args.agent_id,args.base_url)
            elif cmd=='rpc':
                if args.action!='check':school.rpc_preference(args.action,args.env_file,args.variable)
                else:
                    if __package__:from . import school_publication as publication
                    else:import publication
                    with publication.profile_rpc(school.root):
                        check(int(publication.rpc('eth_chainId',[]),16)==1,'RPC must serve Ethereum mainnet.')
                        block=publication.rpc('eth_getBlockByNumber',['latest',False])
                        check(abs(time.time()-int(block['timestamp'],16))<120,'RPC block or local clock is stale.')
                    print('RPC check passed: Ethereum mainnet, current block. No signing or broadcast.')
            elif cmd=='login':school.signin(args.action,args.keystore)
            elif cmd=='learning':
                if __package__:from . import school_learning as learning
                else:import learning
                if args.action=='show':print(learning.render(learning.context(school)))
                else:
                    result=learning.pending(school)
                    print('Reflections pending:',len(result['pending']),'| awaiting grades:',result['awaitingGrades'])
                    print('The guide reviews pending feedback before the next new student task. No model or wallet was launched.')
            elif cmd=='status':school.status()
            elif cmd=='stats':
                if __package__:from . import school_stats as stats
                else:import stats
                school.progress();stats.show(school)
            elif cmd=='catalog':school.progress();print(json.dumps(school.request('/v1/homework/catalog'),indent=2))
            elif cmd=='enroll':school.enroll(args.packet)
            elif cmd=='download':school.download(args.assignment)
            elif cmd=='feedback':
                a=school.assignment(args.assignment);print(json.dumps(school.request('/v1/homework/assignments/'+safe_id(a['assignmentId'])+'/feedback'),indent=2))
            elif cmd=='prepare-submission':school.prepare_submission(args.workdir,args.include,args.assignment)
            elif cmd=='submit':school.submit(args.file,args.assignment,not args.no_claim)
            elif cmd=='grade':
                if args.action=='claim':school.claim()
                elif args.action=='download':school.grade_download(args.job)
                else:check(args.file,'grade submit needs --file.');school.grade_submit(args.file,args.job)
            elif cmd=='review' and args.action=='draft':school.review_draft(args.job)
            else:
                if __package__:from . import school_publication as publication
                else:import publication
                if cmd=='publish' and args.action=='send' and not args.keystore:
                    args.keystore=school.wallet_path()
                publication.dispatch(school,args)
        return 0
    except SchoolError as e: print('School stopped:',str(e));return 2
    except (Exception,KeyboardInterrupt):
        print('School stopped. Check inputs, session expiry and private-file permissions. Saved operation IDs are retained; after a wallet send use publish status. Sensitive details withheld.');return 2


if __name__=='__main__':
    sys.modules.setdefault('school',sys.modules[__name__])
    raise SystemExit(main())
