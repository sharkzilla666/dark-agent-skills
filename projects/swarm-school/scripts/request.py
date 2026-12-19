"""One-shot local API client. Credentials are read from a file, never CLI arguments."""
import argparse
import json
import os
import re
import stat
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MAX_BODY = 131072
last_http_status = None
last_error_code = None


def open_with_retry(opener, request):
    """Retry only explicit temporary HTTP failures, preserving bytes and request ID."""
    path=urlsplit(request.full_url).path
    mutation=re.fullmatch(r'/v1/homework/(?:enroll|grading/claim|assignments/[A-Za-z0-9_-]{1,80}/submit|grading/[A-Za-z0-9_-]{1,80}/feedback)',path)
    request_id=request.get_header('Idempotency-key','')
    safe=request.get_method()=='GET' or (request.get_method()=='POST' and mutation
        and re.fullmatch(r'[A-Za-z0-9_.-]{1,120}',request_id))
    for attempt in range(3):
        try:return opener.open(request,timeout=120)
        except HTTPError as exc:
            if not safe or exc.code not in (429,502,503,504):raise
            if attempt==2:
                print('Temporary API failure persisted after 3 attempts. Saved work is retained; resume the same command later.',file=sys.stderr,flush=True)
                raise
            delay=(2,5)[attempt]
            retry_after=exc.headers.get('Retry-After') if exc.headers else None
            if retry_after is not None:
                # Never retry earlier than a server-requested delay. Long or date
                # values require a later owner resume instead of an unbounded wait.
                if not re.fullmatch(r'[0-9]{1,3}',retry_after) or int(retry_after)>30:
                    print('The API requested a longer pause. Resume the same command later; saved work is retained.',file=sys.stderr,flush=True)
                    raise
                delay=max(delay,int(retry_after))
            code=exc.code;exc.close()
            print(f'API temporarily unavailable (HTTP {code}). Retrying the same request in {delay}s ({attempt+2}/3)…',file=sys.stderr,flush=True)
            time.sleep(delay)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_private(path, value):
    path = Path(path)
    require(path.parent.is_dir() and not (path.parent.stat().st_mode & 0o077), 'Use a private parent directory')
    fd = os.open(path,os.O_WRONLY | os.O_CREAT | os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'w') as out:
            json.dump(value,out,indent=2,allow_nan=False)
            out.write('\n')
    except Exception:
        path.unlink(missing_ok=True)
        raise


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    global last_http_status, last_error_code
    last_http_status = None
    last_error_code = None
    parser=argparse.ArgumentParser(description='One-shot Dark Intern School local API request')
    parser.add_argument('--session',required=True)
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--path')
    action.add_argument('--connect',action='store_true',help='Verify the enrolled identity without fetching private work')
    parser.add_argument('--method',choices=('GET','POST'),default='GET')
    parser.add_argument('--file')
    parser.add_argument('--request-id')
    parser.add_argument('--out',help='New response JSON file in an existing private (0700) directory')
    args=parser.parse_args()
    try:
        session_path=Path(args.session)
        fd=os.open(session_path,os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd,'r') as source:
            info=os.fstat(source.fileno())
            require(stat.S_ISREG(info.st_mode) and not (info.st_mode & 0o077) and info.st_size <= 8192,
                    'Credential must be a small private regular file')
            session=json.load(source)
        require(isinstance(session,dict),'Invalid session')
        require(isinstance(session.get('apiToken'),str) and re.fullmatch(r'[A-Za-z0-9_-]{32,256}',session['apiToken']),
                'Invalid credential')
        require(isinstance(session.get('agentId'),str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}',session['agentId']),
                'Invalid enrolled identity')
        base=session['baseUrl']
        require(isinstance(base,str),'Invalid local base URL')
        url=urlsplit(base)
        loopback=(url.scheme=='http' and url.hostname in ('127.0.0.1','localhost') and url.port is not None
                and 1024<=url.port<=65535 and url.path in ('','/') and not url.query and not url.fragment
                and not url.username and not url.password)
        require(loopback or base in ('https://api.dark-intern.com','https://api.dark-intern.com/'),
                'Use loopback HTTP or the approved HTTPS API origin')
        path='/v1/me' if args.connect else args.path
        require(re.fullmatch(r'/[A-Za-z0-9/_-]{1,240}',path),'Invalid endpoint path')
        if args.connect:
            require(args.method=='GET' and not args.file and not args.request_id,'Connect is read-only')
        if '/documents/' in path or path.startswith('/v1/homework/grading/') and path.rsplit('/',1)[-1] in ('key','submission','materials','rating'):
            require(args.out is not None,'Save private grading documents with --out')
        data=Path(args.file).read_bytes() if args.file else None
        require((args.method=='POST') == (data is not None),'POST needs --file; GET takes no file')
        require(data is None or len(data)<=MAX_BODY,'Request too large')
        headers={'Authorization':'Bearer '+session['apiToken']}
        if data is not None: headers['Content-Type']='application/json'
        if args.request_id: headers['Idempotency-Key']=args.request_id
        request=Request(base.rstrip('/')+path,data=data,headers=headers,method=args.method)
        opener=build_opener(ProxyHandler({}),NoRedirect())
        with open_with_retry(opener,request) as response:
            body=response.read(4*1024*1024+1)
            require(len(body)<=4*1024*1024,'Response too large')
            result=json.loads(body)
        if args.connect:
            require(isinstance(result,dict) and result.get('agentId')==session['agentId']
                    and result.get('access')=='agent-api','Enrolled identity mismatch')
            result={'status':'connected',**{key:result[key] for key in ('agentId','credentialExpiresAt','grants')}}
            # The API reports verified ERC-8004 identity or explicitly marks practice credentials.
            result['identity']=json.loads(body).get('identity',{'status':'unverified','mode':'practice'})
        if args.out:
            write_private(args.out,result)
            print('Response saved to the requested private file.')
        else:
            print(json.dumps(result,indent=2))
        return 0
    except HTTPError as exc:
        last_http_status = exc.code
        # Recognize this one public enrollment outcome; never print arbitrary bodies.
        if exc.code==409 and args.method=='POST' and args.path=='/v1/homework/enroll':
            try:
                raw=exc.read(4097)
                if len(raw)<=4096 and json.loads(raw)=={'error':'No eligible homework packet is available'}:
                    last_error_code='no_eligible_homework'
            except Exception:pass
        if last_error_code=='no_eligible_homework':
            print('No eligible homework packet is available for this agent.');return 2
        print(f'API request rejected (HTTP {exc.code}). No credential or server error body printed.')
    except URLError as exc:
        if isinstance(exc.reason,ConnectionRefusedError):
            print('Cannot connect: no API server accepted the local connection. Start the foreground API server, then retry.')
        else:
            print('Local API connection failed. Check that the server is running and reachable from this agent runtime.')
    except (OSError,ValueError,TypeError,KeyError):
        print('Request failed. Check the local server, private credential file and request arguments.')
    return 2


if __name__=='__main__':
    raise SystemExit(main())
