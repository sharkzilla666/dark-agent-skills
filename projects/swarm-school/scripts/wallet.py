"""Foreground owner signer. Private pipe protocol, no listener, no arbitrary signing API."""
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import warnings

if __package__:
    from . import school_login as login, school_publication as publication
    from .school_cli import SchoolError, check, canonical, safe_id
    from .school_siwe import validate_challenge
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    if Path(__file__).name=='school_wallet.py':
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        from audit_bootcamp import school_login as login, school_publication as publication
        from audit_bootcamp.school_cli import SchoolError, check, canonical, safe_id
        from audit_bootcamp.school_siwe import validate_challenge
    else:
        import login, publication
        from school import SchoolError, check, canonical, safe_id
        from school_siwe import validate_challenge


class WalletSession:
    """Only instantiated in the owner signer process in production."""
    def __init__(self,keystore,minutes):
        check(type(minutes)is int and 1<=minutes<=120,'Wallet session limit must be 1–120 minutes.')
        self.keystore=keystore;self.seconds=minutes*60;self.account=None;self.deadline=None

    def alive(self):
        if self.deadline is not None and time.monotonic()>=self.deadline:
            self.close();raise SchoolError('Wallet session expired. Restart the guide to unlock again; coursework is saved.')

    def unlock(self,address=None):
        from eth_account import Account
        self.alive()
        if self.account is None:
            check(sys.stdin.isatty() and sys.stdout.isatty(),'Unlock only in the owner terminal.')
            check('secrets' in Path(self.keystore).resolve().parts,'Select an encrypted keystore under secrets/.')
            document=login.read_private(self.keystore,65536)
            check(document.get('version')==3,'Encrypted V3 keystore required.')
            with warnings.catch_warnings():
                warnings.simplefilter('error',getpass.GetPassWarning)
                password=getpass.getpass('Wallet password (hidden; local signer only): ',stream=sys.stdout)
            try:self.account=Account.from_key(Account.decrypt(document,password))
            finally:password=None
            self.deadline=time.monotonic()+self.seconds
            print('Wallet unlocked for at most',self.seconds//60,'minutes. Signing still requires your approval.')
        if address is not None:check(self.account.address.lower()==address.lower(),'Wallet differs from the selected agent controller.')
        return self.account

    def close(self):
        self.account=None
        # Removing Python references is not a guarantee of complete memory erasure.


class ForegroundWallet:
    """Owner console connection. No key/password is transferred over this pipe."""
    def __init__(self,root,keystore,minutes=30):
        check(sys.stdin.isatty() and sys.stdout.isatty(),'Start the guide in your own terminal.')
        terminal_in=os.dup(sys.stdin.fileno());terminal_out=os.dup(sys.stdout.fileno())
        try:
            self.process=subprocess.Popen([sys.executable,'-I','-B',str(Path(__file__).resolve()),'--worker',
                '--root',str(Path(root).resolve()),'--keystore',str(Path(keystore).expanduser().absolute()),
                '--minutes',str(minutes),'--terminal-in-fd',str(terminal_in),'--terminal-out-fd',str(terminal_out)],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                text=True,bufsize=1,close_fds=True,pass_fds=(terminal_in,terminal_out))
        finally:os.close(terminal_in);os.close(terminal_out)

    def request(self,action,**args):
        check(self.process.poll() is None,'Wallet session closed or expired. Restart the guide; saved work is retained.')
        try:
            self.process.stdin.write(json.dumps({'action':action,**args})+'\n');self.process.stdin.flush()
            line=self.process.stdout.readline(16385)
            check(line and len(line)<=16384,'Wallet session ended. Check saved transaction status before continuing.')
            result=json.loads(line)
            if result.get('error')=='terminal_unavailable':
                print('The signer could not open the owner terminal (OS error '+str(result.get('errno'))+'). Start the guide directly in your terminal.')
            if result.get('error')=='publication_deferred':
                raise publication.PublicationDeferred('Publication paused at your fee cap. Run the same guide later; completed transactions will not be repeated.')
            check(result.get('ok') is True,'Wallet action stopped. See the owner-terminal message above; no automatic retry.')
            return result
        except SchoolError:
            self.close();raise
        except (OSError,ValueError):
            self.close();raise SchoolError('Wallet session stopped. Resume saved work; reconcile any recorded transaction before sending again.') from None

    def close(self):
        proc=self.process
        if proc.poll() is None:
            try:proc.stdin.close();proc.wait(timeout=2)
            except (OSError,subprocess.TimeoutExpired):
                proc.terminate()
                try:proc.wait(timeout=2)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
        if proc.stdout:proc.stdout.close()


def handle(session,root,message):
    config=login.read_private(root/'profile.json');action=message.get('action')
    if action=='arm':
        print('Keep this wallet unlocked for this foreground run? It cannot sign without later approval.')
        check(input('Type UNLOCK to continue, or press Enter to cancel: ').strip()=='UNLOCK','Unlock cancelled.')
        session.unlock();return
    if action=='login':
        folder=Path(config['loginDirectory'])
        check(folder.resolve().is_relative_to(root) and not folder.is_symlink(),'Login files must belong to this profile.')
        challenge=validate_challenge(login.read_private(folder/'challenge.json'),config['baseUrl'],time.time())
        check(challenge['agentId']==config['agentId'],'Challenge belongs to another agent.')
        check(not (folder/'proof.json').exists(),'Login proof already exists; prepare a fresh challenge.')
        print('\nSIGN IN — no transaction, gas payment or spending approval.\n'+challenge['message'])
        phrase='SIGN IN '+hashlib.sha256(challenge['message'].encode()).hexdigest()[:12]
        check(input('Type '+phrase+' to sign in, or press Enter to cancel: ').strip()==phrase,'Sign-in cancelled.')
        account=session.unlock(challenge['address'])
        validate_challenge(challenge,config['baseUrl'],time.time());session.alive()
        from eth_account.messages import encode_defunct
        signature='0x'+bytes(account.sign_message(encode_defunct(text=challenge['message'])).signature).hex()
        login.new_private(folder/'proof.json',{'nonce':challenge['nonce'],'signature':signature})
        signature=None;account=None
        print('Sign-in proof saved privately.');return
    if action=='publish':
        folder=root/'grading'/safe_id(message['job'])
        check(folder.resolve().is_relative_to(root) and not folder.is_symlink(),'Publication files must belong to this profile.')
        plan=login.read_private(folder/'publication-plan.json',262144)
        check(plan['receipt']['grader']['agentId']==config['agentId'],'Publication belongs to another agent.')
        with publication.profile_rpc(root):
            publication.publish_group(plan,folder,session.unlock,publication.fees(message['maxFee']),
                publication.fees(message['tip']),session.alive)
        return
    if action == 'lab_publish':
        if __package__:
            from . import school_labs as labs, school_lab_publication as lab_publication, school_lab_delivery as delivery
        elif Path(__file__).name == 'school_wallet.py':
            from audit_bootcamp import school_labs as labs, school_lab_publication as lab_publication, school_lab_delivery as delivery
        else:
            import labs, lab_publication, lab_delivery as delivery
        folder = root / 'labs' / safe_id(message['lab']) / safe_id(message['attempt'])
        check(folder.resolve().is_relative_to(root.resolve()) and not folder.is_symlink(), 'Lab files must belong to this profile.')
        labs.state_at(folder)
        plan = lab_publication.read_plan(folder, message['plan'])
        check(plan['draft']['auditor']['agentId'] == config['agentId'], 'Lab review belongs to another agent.')
        with publication.profile_rpc(root), publication.wallet_lock(root, plan['transaction']['from']):
            delivery.publish(folder, plan, session.unlock, session.alive)
        return
    raise SchoolError('Unsupported wallet action.')


def worker(args):
    protocol_in=sys.stdin;protocol_out=sys.stdout;session=None
    owner_pid=os.getppid()
    try:
        # Owner prompts use the controlling terminal, never worker/model stdin.
        check(os.isatty(args.terminal_in_fd) and os.isatty(args.terminal_out_fd),'Signer requires the inherited owner terminal.')
        with os.fdopen(args.terminal_in_fd,'r') as terminal_in,os.fdopen(args.terminal_out_fd,'w',buffering=1) as terminal_out:
            sys.stdin=terminal_in;sys.stdout=terminal_out
            try:
                import resource
                resource.setrlimit(resource.RLIMIT_CORE,(0,0))
                session=WalletSession(args.keystore,args.minutes)
                def watchdog(signum,frame):
                    check(os.getppid()==owner_pid,'Owner console exited. Closing the signer.')
                    session.alive()
                def stop(signum,frame):
                    raise SchoolError('Owner console stopped the signer.')
                signal.signal(signal.SIGTERM,stop)
                signal.signal(signal.SIGHUP,stop)
                signal.signal(signal.SIGALRM,watchdog)
                signal.setitimer(signal.ITIMER_REAL,1,1)
                root=Path(args.root).resolve()
                while True:
                    line=protocol_in.readline(8193)
                    if not line:break
                    check(len(line)<=8192,'Oversized signer command.')
                    session.alive();message=json.loads(line)
                    handle(session,root,message)
                    protocol_out.write('{"ok":true}\n');protocol_out.flush()
            except (Exception,KeyboardInterrupt) as exc:
                label='Publication paused:' if isinstance(exc,publication.PublicationDeferred) else 'Wallet session stopped:'
                print(label,str(exc) if isinstance(exc,SchoolError) else 'Check inputs, permissions and saved transaction status. Details withheld.')
                result={'ok':False}
                if isinstance(exc,publication.PublicationDeferred):result['error']='publication_deferred'
                protocol_out.write(json.dumps(result)+'\n');protocol_out.flush()
            finally:
                signal.setitimer(signal.ITIMER_REAL,0)
                if session:session.close()
                print('Wallet signer closed. No unlocked wallet is retained by the school console.')
    except OSError as exc:
        protocol_out.write(json.dumps({'ok':False,'error':'terminal_unavailable','errno':exc.errno})+'\n');protocol_out.flush()
    finally:sys.stdin=protocol_in;sys.stdout=protocol_out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',action='store_true');parser.add_argument('--root',required=True)
    parser.add_argument('--keystore',required=True);parser.add_argument('--minutes',type=int,default=30)
    parser.add_argument('--terminal-in-fd',type=int,required=True);parser.add_argument('--terminal-out-fd',type=int,required=True)
    args=parser.parse_args()
    check(args.worker,'This helper is started by the school guide.');worker(args)
