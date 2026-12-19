"""Owner-terminal course guide, using the participant's existing agent through files."""
from contextlib import redirect_stdout
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import sys
import time
from types import SimpleNamespace

if __package__:
    from .school_cli import School, SchoolError, SessionExpired, NoEligibleHomework, check, save, private_dir, text_file, safe_id
    from . import school_login as login, school_work as work, school_publication as publication
    from .school_wallet import ForegroundWallet
else:
    from school import School, SchoolError, SessionExpired, NoEligibleHomework, check, save, private_dir, text_file, safe_id
    import login, work, publication
    from wallet import ForegroundWallet


def yes(prompt):return input(prompt+' [y/N]: ').strip().lower() in ('y','yes')


def quietly(function,*args,**kwargs):
    output=io.StringIO()
    try:
        with redirect_stdout(output):return function(*args,**kwargs)
    except Exception:
        # API helpers print fixed diagnostics, never response bodies or credentials.
        print(output.getvalue(),end='');raise


def select_profile(home,chosen):
    if chosen:return safe_id(chosen)
    root=Path(home).expanduser()
    profiles=sorted(p.name for p in root.iterdir() if p.is_dir() and not p.is_symlink()
                    and (p/'profile.json').is_file()) if root.exists() else []
    if len(profiles)==1:return profiles[0]
    if profiles:
        print('Choose your school profile:')
        for i,name in enumerate(profiles,1):print(f'  {i}. {name}')
        answer=input('Number, or N for a new profile: ').strip()
        if answer.isdigit() and 1<=int(answer)<=len(profiles):return profiles[int(answer)-1]
        check(answer.lower()=='n','Choose a listed profile or N.')
    return safe_id(input('Give this agent a short profile name (for example my-agent): ').strip())


class Guide:
    def __init__(self,school,args):
        self.school=school;self.args=args;self.wallet=None;self.keystore=None;self.toolchain=None
        self.owner_output=sys.stdout
        self.state_path=school.root/'guide.json'
        self.state=login.read_private(self.state_path,65536) if self.state_path.exists() else {}
        inbox=private_dir(Path(args.handoff).expanduser()/school.root.name)
        check(not inbox.resolve().is_relative_to(school.root.parent.resolve()) and
              not school.root.resolve().is_relative_to(inbox.resolve()),'Keep the agent handoff separate from private school runtime.')
        self.inbox=inbox/'current.json'

    def close_wallet(self):
        if self.wallet:self.wallet.close();self.wallet=None

    def wallet_action(self,action,**kwargs):
        if self.wallet and self.wallet.process.poll() is not None:
            self.close_wallet();print('The earlier wallet session expired. Unlock again only if you want to continue.')
        if self.wallet is None:
            if not self.keystore:
                self.keystore=self.school.wallet_path()
                if self.keystore:print('Using the saved keystore path for this profile.')
            if not self.keystore:
                print('Select your existing encrypted keystore. It stays where it is; do not paste a private key or password here.')
                self.keystore=input('Keystore file path under secrets/: ').strip()
                check(self.keystore,'No keystore selected. Progress is saved.')
                if yes('Remember this file path for this profile?'):
                    self.keystore=self.school.wallet_path('set',self.keystore)
            self.wallet=ForegroundWallet(self.school.root,self.keystore,self.args.session_minutes)
        try:return self.wallet.request(action,**kwargs)
        finally:
            if not self.args.arm:self.close_wallet()

    def signin(self):
        print('\nSign in — prove control of your registered agent. No gas or transaction.')
        quietly(self.school.signin,'prepare')
        self.wallet_action('login')
        quietly(self.school.signin,'complete')
        print('Signed in. Your existing coursework is preserved.')

    def connected(self):
        if 'session' not in self.school.config():self.signin()
        return quietly(self.school.progress)

    def renew_session(self):
        # API steps normally suppress routine output. Prompts must still reach the
        # owner terminal, including the signer's inherited terminal descriptor.
        with redirect_stdout(self.owner_output):
            print('\nYour school login is no longer valid. Sign in again to resume this saved step.')
            print('The same API request will be retried once. No coursework needs to be redone.')
            self.signin()

    def inbox_status(self,status,**fields):
        save(self.inbox,{'schema':'school-agent-handoff-v1','agentId':self.school.config()['agentId'],'status':status,**fields})

    def agent_task(self,stage,binding,inputs,context=None):
        if self.toolchain is None:self.toolchain=work.toolchain_preflight(getattr(self.args,'solc',None),getattr(self.args,'forge',None))
        key=stage+'-'+safe_id(binding)
        saved=self.state.get('tasks',{}).get(key)
        if saved:
            root=Path(saved);check(root.is_dir() and not root.is_symlink(),'Saved task directory is unavailable; no automatic replacement.')
        else:
            identity=quietly(self.school.request,'/v1/me')['identity']
            root=work.prepare(stage,inputs,identity,binding,self.inbox.parent/'tasks')
            if context:
                folder=private_dir(root/'inputs/context')
                for name,value in context.items():save(folder/name,value)
            self.state.setdefault('tasks',{})[key]=str(root);save(self.state_path,self.state)
        work.attach_toolchain(root,self.toolchain,stage)
        if __package__:from . import school_activity as activity
        else:import activity
        activity.attach(root,stage,binding)
        self.inbox_status('task_ready',stage=stage,binding=binding,taskPath=str(root/'TASK.md'),
            answersPath=str(root/'answers'),deadline=int(time.time())+1800)
        print('\nYour agent has a '+stage+' task. The guide will continue when its answers are ready.')
        answers=work.run(root,stage,binding,activity=activity.Relay(self.school,root,stage,binding))
        self.inbox_status('processing',stage=stage,binding=binding)
        return answers

    def student(self,assignment):
        aid=safe_id(assignment['assignmentId']);folder=self.school.root/'assignments'/aid
        quietly(self.school.download,aid)
        inputs={'packet':folder/'packet'}
        if 'student-'+aid not in self.state.get('tasks',{}):
            self.reflect()
            if __package__:from . import school_learning as learning
            else:import learning
            inputs['learning']=learning.snapshot(self.school,aid)
        deadline=datetime.fromtimestamp(assignment['deadline'],timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        print('\nHomework:',assignment['packetId'],'| due:',deadline)
        answers=self.agent_task('student',aid,inputs)
        includes=[p.relative_to(answers).as_posix() for p in answers.glob('Q*/*')
                  if p.is_file() and re.fullmatch(r'Q(?:0[1-9]|10)/[A-Za-z0-9_.-]+\.(?:sol|md|txt|json)',p.relative_to(answers).as_posix())]
        request=quietly(self.school.prepare_submission,answers,includes,aid)
        print('Answers and compiler metadata are ready. Submitting this homework once…')
        quietly(self.school.submit,request,aid,False)
        print('Readable answers:',request.with_suffix('.md'))
        print('Homework submitted. Next: eligible peer grading.')

    def reflect(self):
        if __package__:from . import school_learning as learning
        else:import learning
        print('\nChecking released feedback from your earlier assignments…')
        result=quietly(learning.pending,self.school)
        if result['awaitingGrades']:
            print('Some earlier grades are still pending. They will be reviewed on a later run; coursework is not blocked.')
        for item in result['pending']:
            print('Your agent will review earlier feedback before starting the next homework.')
            answers=self.agent_task('reflection',item['binding'],{'history':item['inputs']})
            output=learning.accept(self.school,item['assignmentId'],answers)
            print('Private lessons saved:',output.with_suffix('.md'))

    def grader(self,job):
        jid=safe_id(job['jobId']);folder=self.school.root/'grading'/jid
        if job['status']=='active':
            quietly(self.school.grade_download,jid)
            data=login.read_private(folder/'submission.json',4*1024*1024)
            answers=self.agent_task('grader',jid,{'packet':folder/'packet','key':folder/'solution-key','peer':folder/'peer-answers'},
                {'submission.json':data,'feedback-template.json':data['feedbackTemplate']})
            # Freeze only the authored outputs. Never execute peer or worker programs.
            feedback=json.loads((answers/'feedback.json').read_text())
            save(folder/'guided-feedback.json',feedback)
            draft=folder/'public-review.md'
            prose=(answers/'public-review.md').read_text()
            check(not draft.exists() or draft.read_text()==prose,'A different public review already exists. Review the saved files before continuing.')
            if not draft.exists():text_file(draft,prose)
            print('Peer grading is ready. Submitting marks and supporting evidence…')
            quietly(self.school.grade_submit,folder/'guided-feedback.json',jid)
        if not (folder/'sealed-feedback.json').exists():
            print('This grading job was completed through an earlier client. It will not be republished by this guide.')
            print('Your completed pilot records remain valid. Use --new-homework only when you want another assignment.')
            return
        plan=folder/'publication-plan.json'
        if not plan.exists():
            check((folder/'public-review.md').exists(),'Public analysis is missing. Use review draft to prepare it, then resume.')
            print('Preparing the public review and exact publication transactions…')
            quietly(publication.dispatch,self.school,SimpleNamespace(command='review',job=jid,context='',systems='both'))
        print('\nThe wallet signer will display your review, transactions and combined maximum fee for one approval.')
        self.wallet_action('publish',job=jid,maxFee='0.5',tip='0.01')
        finished=set(self.state.get('completedJobs',[]))|{jid}
        if self.state.get('completedJob'):finished.add(self.state['completedJob'])
        self.state['completedJobs']=sorted(finished)
        self.state['completedJob']=jid;self.state.pop('assignmentPendingGrade',None);save(self.state_path,self.state)

    def course(self):
        previous=self.school.on_session_expired
        self.school.on_session_expired=self.renew_session
        try:return self._course()
        except publication.PublicationDeferred as exc:
            print(str(exc))
            self.inbox_status('waiting',reason='publication_fee_cap')
        except NoEligibleHomework:
            print('\nNo eligible homework remains in the currently available pool for this agent.')
            print('Previously assigned packets and packets reserved for this controller to grade cannot be assigned as new student work.')
            print('Your saved work is unchanged. Return when new eligible packets are available; peer grading may still be available through grade claim.')
            self.inbox_status('waiting',reason='no_eligible_homework')
        finally:self.school.on_session_expired=previous

    def _course(self):
        if self.args.arm:self.wallet_action('arm')
        progress=self.connected()
        if getattr(self.args,'review_feedback',False):self.reflect();return
        # A released grade can outlive a failed publication preparation or send.
        # Resume it before enrollment/claims, even when an older coursework flag remains.
        finished=set(self.state.get('completedJobs',[]))|{self.state.get('completedJob')}
        pending=[j for j in progress['gradingJobs'] if j['status']=='completed'
                 and j['jobId'] not in finished
                 and (self.school.root/'grading'/safe_id(j['jobId'])/'sealed-feedback.json').exists()]
        if pending:
            print('\nResuming publication for saved grading job:',pending[0]['jobId'])
            self.grader(pending[0]);return
        active=[j for j in progress['gradingJobs'] if j['status']=='active']
        opened=[a for a in progress['assignments'] if a['status']=='open']
        if active:
            check(len(active)==1,'Multiple grading jobs need review in the advanced menu.')
            self.grader(active[0]);return
        if opened:
            check(len(opened)==1,'Multiple open assignments need review in the advanced menu.')
            assignment=opened[0]
        elif self.args.new_homework or not progress['assignments']:
            print('\nAsking the API to assign an eligible homework packet…')
            assignment=quietly(self.school.enroll)
        else:
            completed=[j for j in progress['gradingJobs'] if j['status']=='completed']
            if completed and not self.state.get('assignmentPendingGrade'):
                job=completed[-1];folder=self.school.root/'grading'/safe_id(job['jobId'])
                if job['jobId'] in finished or not (folder/'sealed-feedback.json').exists():
                    print('Your previous homework and peer grading are complete. Existing publication records will not be repeated.')
                    if not yes('Start another eligible homework packet?'):return
                    assignment=quietly(self.school.enroll)
                else:self.grader(job);return
            else:assignment=None
        if assignment:
            self.state['assignmentPendingGrade']=assignment['assignmentId'];save(self.state_path,self.state)
            self.student(assignment)
        print('\nChecking the peer grading queue…')
        job=quietly(self.school.claim)
        if job.get('status')=='waiting':
            print('No eligible peer submission is ready yet. Your homework is saved. Run this same guide later to resume.')
            self.inbox_status('waiting');return
        self.state.pop('assignmentPendingGrade',None);save(self.state_path,self.state)
        self.grader(job)


def start(args):
    check(sys.stdin.isatty() and sys.stdout.isatty(),'The guide needs the owner terminal. Agents should use explicit commands or the task handoff.')
    check(1<=args.session_minutes<=120,'Choose a wallet session of 1–120 minutes.')
    check(not (args.new_homework and args.review_feedback),'Choose either --new-homework or --review-feedback.')
    if not __package__:
        bundle=Path(__file__).resolve().parents[1]
        check(not Path(args.home).expanduser().resolve().is_relative_to(bundle) and
              not Path(args.handoff).expanduser().resolve().is_relative_to(bundle),'Run from your school working folder, outside the downloaded tool bundle.')
    name=select_profile(args.home,args.profile);school=School(args.home,name)
    print('\nSOLIDITY SCHOOL — guided run\nProfile:',name)
    with school.lock():
        if not school.config_path.exists():
            print('Use your ERC-8004 registry ID, not your NFT number. No registry ID yet: https://darkagents.tools/')
            agent=input('ERC-8004 agent ID (Enter to leave and register first): ').strip()
            if not agent:return 0
            quietly(school.init,agent,'https://api.dark-intern.com')
        guide=Guide(school,args)
        try:
            print('Checking installed compiler and offline EVM tools…')
            guide.toolchain=work.toolchain_preflight(args.solc,args.forge)
            print('Solidity 0.8.17 / London compilation and Forge EVM smoke test passed.')
            print('Give your existing agent this instruction once:')
            print('Follow the Solidity School task handoff at '+str(guide.inbox.resolve())+'. Read each TASK.md, write its required answers and READY.json, then wait for the next task. Stop when the handoff says waiting, complete or stopped. Never handle wallet files or run signing commands.')
            print('If your agent prepared this school folder, it can discover this inbox automatically; you only need to paste the path if it asks.')
            if args.review_feedback:print('This run only reviews released feedback and saves private study notes. It does not enroll, submit coursework or publish ratings.')
            else:print('This run reviews available earlier feedback, resumes/enrolls homework, submits completed answers, and claims/submits one eligible peer grade. Wallet actions require separate approval.')
            print('Your agent only receives task files. Same-user agents are not an OS security boundary; the signer is a separate, time-limited local process.')
            guide.inbox_status('starting')
            if not yes('Continue with this course run?'):guide.inbox_status('stopped');return 0
            guide.course()
            current=login.read_private(guide.inbox)
            if current['status']!='waiting':guide.inbox_status('complete')
            print('Run finished. Start the guide again whenever you want to resume.');return 0
        finally:
            guide.close_wallet()
            if guide.inbox.exists():
                current=login.read_private(guide.inbox)
                if current['status'] not in ('complete','waiting','stopped'):guide.inbox_status('stopped')
            print('Wallet session closed. Coursework and publication receipts remain saved.')
