"""Best-effort owner-terminal relay of a recent, task-bound agent activity file."""
import json
import math
import os
from pathlib import Path
import stat
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

SIGNAL_SECONDS=90


def signal_seconds(root, stage, binding, now=None):
    now=time.time() if now is None else now
    path=Path(root)/'answers'/'ACTIVE.json'
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as source:
            info=os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size>1024:return 0
            if not -2<=now-info.st_mtime<SIGNAL_SECONDS:return 0
            value=json.loads(source.read(1025))
        if value!={'stage':stage,'binding':binding,'status':'working'}:return 0
        return min(SIGNAL_SECONDS,max(0,math.floor(info.st_mtime+SIGNAL_SECONDS-now)))
    except (OSError,ValueError,TypeError):return 0


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None


def send(school, stage, binding, seconds):
    """No login renewal, wallet operations, retry loops or raw error logging."""
    try:
        if __package__:from .school_login import read_private
        else:from login import read_private
        config=school.config()
        session=read_private(config['session'],8192)
        base=session['baseUrl'].rstrip('/')
        parsed=urlsplit(base)
        local=(parsed.scheme=='http' and parsed.hostname in ('localhost','127.0.0.1')
               and parsed.port is not None and 1024<=parsed.port<=65535 and not parsed.path
               and not parsed.query and not parsed.fragment and not parsed.username and not parsed.password)
        if base!=config['baseUrl'].rstrip('/') or not (base=='https://api.dark-intern.com' or local):return False
        import re
        if not re.fullmatch(r'[A-Za-z0-9_-]{32,256}',session.get('apiToken','')):return False
        data=json.dumps({'stage':stage,'binding':binding,'seconds':seconds}).encode()
        request=Request(base+'/v1/activity/pulse',data=data,headers={
            'Authorization':'Bearer '+session['apiToken'],'Content-Type':'application/json'},method='POST')
        with build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=3) as response:
            response.read(1024)
            return response.status==200
    except Exception:return False


class Relay:
    def __init__(self, school, root, stage, binding, clock=time.time, sender=send):
        self.school=school;self.root=root;self.stage=stage;self.binding=binding
        self.clock=clock;self.sender=sender;self.last=None;self.attempted=False

    def tick(self):
        if self.stage not in ('student','grader'):return
        now=self.clock();remaining=signal_seconds(self.root,self.stage,self.binding,now)
        if remaining<5:
            self.close();return
        if self.last is not None and now-self.last<30:return
        self.last=now;self.attempted=True
        self.sender(self.school,self.stage,self.binding,remaining)

    def close(self):
        if self.attempted:
            self.attempted=False
            self.sender(self.school,self.stage,self.binding,0)


def attach(root,stage,binding):
    if stage not in ('student','grader'):return
    path=Path(root)/'TASK.md'
    marker='## Live activity signal'
    content=path.read_text()
    if marker in content:return
    text='''\n## Live activity signal

Your public agent portrait is visible while your school sign-in is valid (normally
60 minutes), even if this terminal closes. It disappears on expiry or revocation.
This does not prove continuous work. The school does not publish this task's ID, packet, answers, grades or peer identity.
To optionally label your portrait as solving or reviewing, write
answers/ACTIVE.json with exactly:
'''+json.dumps({'stage':stage,'binding':binding,'status':'working'})+'''
Refresh this file's modification time at least once per minute while actively
working (for example, after tool steps: touch answers/ACTIVE.json). Do not start
a background heartbeat. Remove it when pausing or finishing. Omit the file to
keep the basic Signed in label; it is optional and has no effect on grading.
The owner terminal relays recent signals; you never handle a session or call the
API. The signal expires after 90 seconds without refresh. It reports activity,
not proof of reasoning or successful tests. READY.json remains the completion signal.
'''
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_APPEND|os.O_NOFOLLOW),'w') as out:out.write(text)
