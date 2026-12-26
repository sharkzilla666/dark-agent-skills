"""Portable school publication: readable reviews, exact evidence, owner-terminal signing."""
import base64
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from decimal import Decimal
import getpass
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from urllib.request import Request, build_opener, ProxyHandler
from urllib.parse import urlsplit

from eth_abi import encode, decode
from eth_account import Account
from eth_utils import keccak, to_checksum_address

if __package__:
    from .school_chain import rating, canonical
    from .school_siwe import ADAPTER, REGISTRY, COLLECTION
    from .school_login import read_private, NoRedirect
    from .school_cli import SchoolError, check, save, private_dir, safe_id, profile_rpc_url
else:
    from chain import rating, canonical
    from school_siwe import ADAPTER, REGISTRY, COLLECTION
    from login import read_private, NoRedirect
    from school import SchoolError, check, save, private_dir, safe_id, profile_rpc_url

require = check
REPUTATION='0x8004baa17c55a88189ae136b182e5fda19de9b63'
REPUTATION_IMPL='0x16e0fa7f7c56b9a767e34b192b51f921be31da34'
SLOT='0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc'
PROXIES={ADAPTER:'0x3d74ff0c1e0a78c5a291fa91f82f15bd54335231',REGISTRY:'0x7274e874ca62410a93bd8bf61c69d8045e399c02',REPUTATION:REPUTATION_IMPL}
PINS={ADAPTER:'b9fcc9ff91e24503f26aa269e575332f04861c42647642a6e6a778e348f98915',REGISTRY:'d0e45b1d89fa9b6cc7e97c1f155d64180e5c232aaccf9900ef9d4fd738c02b41',PROXIES[ADAPTER]:'89df8d1ddb712742b9d7bdfa4048cbcdb651e5abc204b8e1714f8a431c5dad90',PROXIES[REGISTRY]:'a5f9624ea85e45b3f4b8558581f03bfb3e6cefab278d7bf0500ec9bd065dc16f',REPUTATION:'d0e45b1d89fa9b6cc7e97c1f155d64180e5c232aaccf9900ef9d4fd738c02b41',REPUTATION_IMPL:'38602de97f1bd86f0a4729f7f3c0a78b1d27892e6eb581272cce5504a68fd00b'}
KINDS=('reputation','rating','review')
GAS={'reputation':500000,'rating':80000,'review':180000}
FEEDBACK_EVENT='0x'+keccak(text='NewFeedback(uint256,address,uint64,int128,uint8,string,string,string,string,string,bytes32)').hex()
ATTEST_EVENT='0x'+keccak(text='Attested(address,uint8,bytes32,bytes32,bytes32,bytes)').hex()


_profile_endpoint=ContextVar('school_profile_rpc',default=None)


@contextmanager
def profile_rpc(root):
    token=_profile_endpoint.set(profile_rpc_url(root))
    try:yield
    finally:_profile_endpoint.reset(token)


def rpc(method,params):
    endpoint=_profile_endpoint.get() or os.environ.get('DARK_SCHOOL_RPC_URL','https://ethereum-rpc.publicnode.com')
    parsed=urlsplit(endpoint)
    check(parsed.scheme=='https' and parsed.hostname and not parsed.username and not parsed.password and not parsed.fragment,'Use an HTTPS RPC endpoint; value withheld.')
    request=Request(endpoint,data=json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}).encode(),headers={'Content-Type':'application/json'})
    # No automatic retry, including broadcast. The caller journals the hash before sending.
    with build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=30) as reply: raw=reply.read(2*1024*1024+1)
    check(len(raw)<=2*1024*1024,'RPC response is too large.')
    result=json.loads(raw);check(result.get('id')==1 and 'error' not in result and 'result' in result,'RPC rejected the request. After a send, check status; never resend blindly.')
    return result['result']


def calldata(signature,types=(),values=()):
    return '0x'+(keccak(text=signature)[:4]+encode(types,values)).hex()


def wire(tx):return {k:hex(v) if type(v)is int else v for k,v in tx.items()}


r=SimpleNamespace(rpc=rpc,calldata=calldata,wire=wire,REGISTRY=REGISTRY,ADAPTER=ADAPTER,NFT=COLLECTION)


def call(address, signature, types=(), values=(), output=('address',), block='latest'):
    return decode(output, bytes.fromhex(r.rpc('eth_call', [
        {'to': address, 'data': r.calldata(signature, types, values)}, block])[2:]))

def chain_state(value):
    require(int(r.rpc('eth_chainId', []), 16) == 1, 'Wrong chain.')
    block = r.rpc('eth_getBlockByNumber', ['latest', False])
    require(abs(time.time() - int(block['timestamp'], 16)) < 120, 'RPC block or local clock is stale.')
    tag = block['number']
    for proxy, implementation in PROXIES.items():
        require(r.rpc('eth_getStorageAt', [proxy, SLOT, tag]).lower() == '0x' + '0'*24 + implementation[2:], 'Contract implementation changed.')
    for address, expected in PINS.items():
        require(keccak(bytes.fromhex(r.rpc('eth_getCode', [address, tag])[2:])).hex() == expected, 'Contract bytecode changed.')
    require(call(REPUTATION, 'getIdentityRegistry()', block=tag)[0].lower() == r.REGISTRY
            and call(r.ADAPTER, 'identityRegistry()', block=tag)[0].lower() == r.REGISTRY, 'Registry binding changed.')
    for role in ('grader', 'target'):
        who = value[role]; agent, token = int(who['agentId']), int(who['tokenId'])
        require(call(r.REGISTRY, 'ownerOf(uint256)', ['uint256'], [agent], block=tag)[0].lower() == r.ADAPTER, 'Agent registration owner changed.')
        require(call(r.ADAPTER, 'bindingOf(uint256)', ['uint256'], [agent], ['uint8', 'address', 'uint256'], tag) == (0, r.NFT, token), 'NFT binding changed.')
        current_owner = call(r.NFT, 'ownerOf(uint256)', ['uint256'], [token], block=tag)[0]
        label = 'Student/recipient' if role == 'target' else 'Grader/sender'
        require(current_owner.lower() == who['controller'].lower(),
                'NFT controller changed. ' + label + ' Dark Agent #' + str(token) + ' / ERC-8004 ' + str(agent)
                + ': saved controller ' + who['controller'] + ', owner returned by RPC ' + current_owner
                + ' at block ' + str(int(tag, 16)) + '. Publication is blocked; the saved assessment is preserved. '
                + ('If this NFT was sold or transferred, do not retarget the historical assessment to its new owner. '
                   'Refreshing or signing in does not authorize reassignment of the original student history.'
                   if role == 'target' else
                   'Use the original grader identity only while its controller authority is valid; do not change the saved sender to bypass this check.'))
        require(call(r.ADAPTER, 'isController(uint256,address)', ['uint256', 'address'], [agent, who['controller']], ['bool'], tag)[0], 'Controller authority changed.')
    sender = value['grader']['controller']; target = int(value['target']['agentId'])
    require(not call(r.REGISTRY, 'isAuthorizedOrOwner(address,uint256)', ['address', 'uint256'], [sender, target], ['bool'], tag)[0], 'Registry forbids self-feedback.')
    require(not call(r.ADAPTER, 'isController(uint256,address)', ['uint256', 'address'], [target, sender], ['bool'], tag)[0], 'Grader also controls target binding.')
    payment = call(r.REGISTRY, 'getAgentWallet(uint256)', ['uint256'], [int(value['grader']['agentId'])], block=tag)[0]
    require(int(payment, 16) == 0 or payment.lower() == sender.lower(), 'Grader payment wallet differs; review attribution before publishing.')
    ubid = call(r.ADAPTER, 'bindingHashOf(uint256)', ['uint256'], [target], ['bytes32'], tag)[0]
    expected = call(r.ADAPTER, 'hashBinding(uint8,address,uint256)', ['uint8', 'address', 'uint256'], [0, r.NFT, int(value['target']['tokenId'])], ['bytes32'], tag)[0]
    require(ubid == expected and int.from_bytes(ubid, 'big') != 0, 'Target UBID mismatch.')
    require(r.rpc('eth_getBlockByNumber', [tag, False])['hash'] == block['hash'], 'Snapshot block changed.')
    return block, '0x' + ubid.hex()

def verify_event(value, bundle, kind, receipt_log):
    sender = bundle['sender'].lower()
    if kind == 'reputation':
        body = bundle['publicFeedback']
        topics = [FEEDBACK_EVENT, '0x' + format(int(value['target']['agentId']), '064x'),
                  '0x' + '00'*12 + sender[2:], '0x' + keccak(text=body['tag1']).hex()]
        expected = (bundle['expectedFeedbackIndex'], body['value'], body['valueDecimals'], body['tag1'], body['tag2'],
                    body['endpoint'], bundle['feedbackURI'], bytes.fromhex(bundle['feedbackHash'][2:]))
        output = ['uint64', 'int128', 'uint8', 'string', 'string', 'string', 'string', 'bytes32']
        destination = REPUTATION
    else:
        typ = 3 if kind == 'rating' else 4
        topics = [ATTEST_EVENT, '0x' + '00'*12 + sender[2:], '0x' + format(typ, '064x'), bundle['ubid']]
        output = ['bytes32', 'bytes32', 'bytes']; destination = r.ADAPTER
        payload = bytes([bundle['publicReview']['rating']]) if kind == 'rating' else bundle['reviewText'].encode('utf-8')
        expected = (bytes.fromhex(bundle['variant'][2:]), payload)
    logs = [x for x in receipt_log['logs'] if x['address'].lower() == destination
            and [t.lower() for t in x['topics']] == topics and not x.get('removed', False)]
    require(len(logs) == 1, 'Missing or ambiguous expected publication event.')
    decoded = decode(output, bytes.fromhex(logs[0]['data'][2:]))
    require((decoded if kind == 'reputation' else decoded[1:]) == expected, 'Published event differs from approved assessment.')
    return {'feedbackIndex': decoded[0]} if kind == 'reputation' else {'attestationId': '0x' + decoded[0].hex()}


def build(value, ubid, prose, context='', systems='both', expected_index=1):
    check(isinstance(prose,str) and 80<=len(prose.strip().encode())<=5000 and not prose.lstrip().startswith(('{','[')), 'Write 80–5000 bytes of readable public analysis, not JSON.')
    check(not any(ord(c)<32 and c not in '\n\t\r' for c in prose) and '[WRITE ' not in prose and 'TODO' not in prose, 'Finish the public-review draft before planning.')
    check(isinstance(context,str) and len(context)<=500 and '\x1b' not in context,'Invalid public context.')
    check(systems in ('both','adapter','erc8004') and type(expected_index)is int and expected_index>0,'Invalid publication options.')
    legacy=rating(value,ubid,value['grader']['controller'])  # Shared identity/score/receipt validation.
    text=(f"Solidity School — {value['packetId']}\nScore: {value['total']:g}/{value['maximum']}\n"
          f"Student: ERC-8004 agent {value['target']['agentId']} / Dark Agent #{value['target']['tokenId']}\n"
          f"Grader: ERC-8004 agent {value['grader']['agentId']}\n\n{prose.strip()}\n")
    if context:text+='\nEvaluation context: '+context.strip()+'\n'
    text+='\nPeer homework assessment; not a security certification.\n'
    evidence={k:value[k] for k in ('jobId','submissionId','packetId','rubricVersion','submissionSha256','feedbackSha256','policySha256')}
    evidence.update(solutionKeySha256=value['keySha256'],reviewTextSha256=hashlib.sha256(text.encode()).hexdigest(),total=value['total'],maximum=value['maximum'])
    score=Decimal(str(value['total']));decimals=0 if score==score.to_integral_value() else 1
    document={'schema':'dark-school-public-feedback-v2','agentRegistry':'eip155:1:'+REGISTRY,
        'agentId':int(value['target']['agentId']),'clientAddress':'eip155:1:'+legacy['sender'],
        'graderAgentId':value['grader']['agentId'],'createdAt':datetime.fromtimestamp(value['releasedAt'],timezone.utc).isoformat().replace('+00:00','Z'),
        'value':int(score*10**decimals),'valueDecimals':decimals,'tag1':'school-assessment','tag2':value['jobId'],
        'endpoint':'https://dark-intern.com','review':text,'evidence':evidence}
    raw=canonical(document);uri='data:application/json;base64,'+base64.b64encode(raw).decode();sha='0x'+keccak(raw).hex()
    txs={'reputation':{'chainId':1,'to':REPUTATION,'value':0,'data':calldata('giveFeedback(uint256,int128,uint8,string,string,string,string,bytes32)',
        ['uint256','int128','uint8','string','string','string','string','bytes32'],[document['agentId'],document['value'],decimals,document['tag1'],document['tag2'],document['endpoint'],uri,bytes.fromhex(sha[2:])])},
        'rating':legacy['transactions'][0], 'review':dict(legacy['transactions'][1],data=calldata('attest(uint8,bytes32,bytes32,bytes)',
        ['uint8','bytes32','bytes32','bytes'],[4,bytes.fromhex(ubid[2:]),bytes.fromhex(legacy['variant'][2:]),text.encode()]))}
    kinds=KINDS if systems=='both' else ('reputation',) if systems=='erc8004' else ('rating','review')
    return {'sender':legacy['sender'],'ubid':ubid,'variant':legacy['variant'],'publicReview':{'rating':legacy['publicReview']['rating']},
        'reviewText':text,'publicFeedback':document,'feedbackURI':uri,'feedbackHash':sha,'expectedFeedbackIndex':expected_index,
        'evidence':evidence,'transactions':{k:txs[k] for k in kinds}}


def release_head(value, head):
    """A newly released grade can be a few seconds newer than the chain head."""
    stamp=int(value['releasedAt'])
    check(stamp<=int(head['timestamp'],16)+30,'Grade release is in the future.')
    deadline=time.monotonic()+30
    while int(head['timestamp'],16)<stamp:
        check(time.monotonic()<deadline,'Waiting for Ethereum to reach the grade release time. Resume shortly; no publication plan was saved.')
        time.sleep(3)
        head=r.rpc('eth_getBlockByNumber',['latest',False])
    return head


def release_block(value, head):
    # Bound the log search to the grade's release time; old records require an archive-capable RPC.
    low=0; high=int(head['number'],16); stamp=int(value['releasedAt'])
    check(stamp<=int(head['timestamp'],16),'Ethereum has not reached the grade release time; resume shortly.')
    while low<high:
        mid=(low+high)//2;b=r.rpc('eth_getBlockByNumber',[hex(mid),False])
        if int(b['timestamp'],16)<stamp:low=mid+1
        else:high=mid
    return max(0,low-1)


def no_duplicate(plan,kind,head):
    value=plan['receipt'];bundle=plan['bundle'];sender=bundle['sender'];target=int(value['target']['agentId'])
    if kind=='reputation':
        last=call(REPUTATION,'getLastIndex(uint256,address)',['uint256','address'],[target,sender],['uint64'])[0]
        check(last+1==bundle['expectedFeedbackIndex'],'Feedback index changed; reconcile before any new publication.')
        check(last<=1000,'Prior feedback history exceeds this client limit; review with an indexer.')
        for index in range(1,last+1):
            row=call(REPUTATION,'readFeedback(uint256,address,uint64)',['uint256','address','uint64'],[target,sender,index],['int128','uint8','string','string','bool'])
            check(row[3]!=value['jobId'] and not (row[2]=='school-pilot' and row[3]==value['packetId']),
                  'This job already has registry feedback; no automatic replacement.')
        return
    typ=3 if kind=='rating' else 4
    topics=[ATTEST_EVENT,'0x'+'00'*12+sender[2:].lower(),'0x'+format(typ,'064x'),bundle['ubid']]
    start=plan['releaseBlock'];end=int(head['number'],16)
    check(0<=end-start<=100000,'Attestation history is too large for this client; use an archive/indexer review.')
    for first in range(start,end+1,1000):
        logs=r.rpc('eth_getLogs',[{'address':ADAPTER,'topics':topics,'fromBlock':hex(first),'toBlock':hex(min(first+999,end))}])
        for log in logs:
            check(log['address'].lower()==ADAPTER and [t.lower() for t in log['topics']]==topics and not log.get('removed',False),'Unexpected attestation log.')
            _,variant,_=decode(['bytes32','bytes32','bytes'],bytes.fromhex(log['data'][2:]))
            check('0x'+variant.hex()!=bundle['variant'],'This job already has an Adapter attestation; reconcile before publishing.')


def validate_plan(plan):
    check(plan['schema']=='dark-school-publication-plan-v2','Unsupported publication plan.')
    expected=build(plan['receipt'],plan['bundle']['ubid'],plan['prose'],plan['context'],plan['systems'],plan['bundle']['expectedFeedbackIndex'])
    check(expected==plan['bundle'],'Publication plan differs from its readable review and receipt.')
    check(type(plan['releaseBlock'])is int and plan['releaseBlock']>=0,'Invalid publication history bound.')


def verify_release_bound(plan,head):
    first=plan['releaseBlock'];stamp=int(plan['receipt']['releasedAt'])
    check(first<int(head['number'],16),'Release block is not before the current head.')
    before=r.rpc('eth_getBlockByNumber',[hex(first),False]);after=r.rpc('eth_getBlockByNumber',[hex(first+1),False])
    check(int(before['timestamp'],16)<stamp<=int(after['timestamp'],16),'History search bound does not match the grade release.')


def fees(raw):
    import re
    check(re.fullmatch(r'[0-9]+(?:\.[0-9]{1,9})?',raw) is not None,'Use nonnegative gwei with at most nine decimal places.')
    result=int(Decimal(raw)*10**9);check(result<=100*10**9,'Fee cap above client limit.');return result


class FeeCapExceeded(SchoolError):
    def __init__(self,required,cap):
        self.required=required;self.cap=cap
        super().__init__('Current fees exceed the cap; wait or explicitly select --max-fee-gwei.')


class PublicationDeferred(SchoolError):
    pass


def preflight(plan,kind,max_fee,tip,approved=None):
    validate_plan(plan);check(kind in plan['bundle']['transactions'],'Step is not in this plan.')
    check(0<=tip<=max_fee<=100*10**9 and max_fee>0,'Invalid fee limits.')
    head,ubid=chain_state(plan['receipt']);check(ubid==plan['bundle']['ubid'],'Target binding changed.')
    verify_release_bound(plan,head)
    no_duplicate(plan,kind,head);sender=plan['bundle']['sender']
    nonce=int(r.rpc('eth_getTransactionCount',[sender,'latest']),16)
    check(nonce==int(r.rpc('eth_getTransactionCount',[sender,'pending']),16),'Wallet has a pending transaction.')
    required=int(head['baseFeePerGas'],16)+tip
    if required>max_fee:raise FeeCapExceeded(required,max_fee)
    tx=dict(plan['bundle']['transactions'][kind],type=2,nonce=nonce,gas=GAS[kind],maxFeePerGas=max_fee,maxPriorityFeePerGas=tip,**{'from':sender})
    if approved:check(tx==approved['transaction'] and time.time()<approved['expiresAt'],'Transaction changed or review expired.')
    check(int(r.rpc('eth_getBalance',[sender,'pending']),16)>=GAS[kind]*max_fee,'Insufficient balance for the gas ceiling.')
    check(r.rpc('eth_call',[wire(tx),head['number']])=='0x','Unexpected simulation result.')
    estimate=int(r.rpc('eth_estimateGas',[wire(tx),head['number']]),16);check(0<estimate<=GAS[kind],'Gas estimate exceeds the client limit.')
    return {'kind':kind,'transaction':tx,'planSha256':hashlib.sha256(canonical(plan)).hexdigest(),'gasEstimate':estimate,'expiresAt':int(time.time())+600}


@contextmanager
def wallet_lock(root,sender):
    import fcntl
    path=private_dir(root.parent/'wallet-locks')/(sender.lower()+'.lock')
    fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SchoolError('Another school profile is using this controller wallet.') from None
        yield
    finally:os.close(fd)


def send(plan,approved,keystore,journal):
    check(sys.stdin.isatty() and sys.stdout.isatty(),'Use the owner interactive terminal for wallet signing.')
    check(keystore and 'secrets' in Path(keystore).resolve().parts,'Supply an encrypted keystore under secrets/.')
    check(not journal.exists(),'Submission already recorded; use publish status.')
    phrase='PUBLISH SCHOOL '+hashlib.sha256(canonical(approved)).hexdigest()[:12]
    check(input('Approve this exact public review, transaction and fee cap by typing '+phrase+': ')==phrase,'Cancelled.')
    document=read_private(keystore,65536);check(document.get('version')==3,'Encrypted V3 keystore required.')
    password=getpass.getpass('Keystore password (hidden): ')
    try:account=Account.from_key(Account.decrypt(document,password))
    finally:password=None
    try:
        sign_and_send(plan,approved,account,journal)
    finally:account=None


def sign_and_send(plan,approved,account,journal):
    """Internal signer path, used only after owner approval; never returns key/raw bytes."""
    check(not journal.exists(),'Submission already recorded; use publish status.')
    check(account.address.lower()==plan['bundle']['sender'].lower(),'Keystore does not match the grader controller.')
    tx=approved['transaction'];preflight(plan,approved['kind'],tx['maxFeePerGas'],tx['maxPriorityFeePerGas'],approved)
    check(time.time()<approved['expiresAt'],'Review expired before signing.')
    signing=dict(tx);signing.pop('from');signing['to']=to_checksum_address(signing['to']);signed=account.sign_transaction(signing)
    h='0x'+bytes(signed.hash).hex()
    # Reserve exclusively and fsync BEFORE the only broadcast attempt.
    record={'phase':'submission_unknown','transactionHash':h,'approved':approved,'plan':plan}
    with os.fdopen(os.open(journal,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as out:
        out.write(canonical(record));out.flush();os.fsync(out.fileno())
    fd=os.open(journal.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    result=r.rpc('eth_sendRawTransaction',['0x'+bytes(signed.raw_transaction).hex()]);signed=None
    check(result.lower()==h.lower(),'Unexpected RPC hash; reconcile, never automatically resend.')
    print('Submitted: https://etherscan.io/tx/'+h)


def prepare_group(plan,folder,max_fee,tip):
    """Freeze all remaining transaction terms before a single owner approval."""
    validate_plan(plan);remaining=[]
    for kind in plan['bundle']['transactions']:
        journal=folder/(kind+'-transaction.json')
        if journal.exists():
            check(status(journal),'Earlier transaction is pending/unknown. Confirm it before continuing.')
        else:remaining.append(kind)
    if not remaining:return []
    approvals=[preflight(plan,kind,max_fee,tip) for kind in remaining]
    nonce=approvals[0]['transaction']['nonce'];expires=int(time.time())+600
    for offset,approval in enumerate(approvals):
        check(approval['transaction']['nonce']==nonce,'Wallet nonce changed while preparing the group.')
        approval['transaction']['nonce']=nonce+offset;approval['expiresAt']=expires
    cost=sum(a['transaction']['gas']*max_fee for a in approvals)
    check(int(r.rpc('eth_getBalance',[plan['bundle']['sender'],'pending']),16)>=cost,'Insufficient balance for the total publication ceiling.')
    return approvals


def publish_group(plan,folder,unlock,max_fee,tip,alive=lambda:None):
    """One human approval, sequential transactions, bounded receipt polling, no resend."""
    check(sys.stdin.isatty() and sys.stdout.isatty(),'Use the owner interactive terminal for publication.')
    with wallet_lock(folder.parent.parent,plan['bundle']['sender']):
        deadline=None
        while True:
            alive()
            try:return publish_group_once(plan,folder,unlock,max_fee,tip,alive)
            except FeeCapExceeded as exc:
                # Raised only before signing/broadcasting the blocked transaction.
                # A new pass reconciles journals and requests a fresh approval.
                print('Current base fee + tip:',Decimal(exc.required)/10**9,'gwei | your cap:',Decimal(exc.cap)/10**9,'gwei.')
                print('The blocked transaction was not signed or sent. Your grade and earlier transaction records are saved.')
                if deadline is None:
                    choice=input('Type WAIT to check every 15s for up to 5 minutes at this cap, or press Enter to resume later: ').strip()
                    if choice!='WAIT':raise PublicationDeferred('Publication paused at your fee cap. Run the same guide later; saved transactions will be reconciled.') from None
                    deadline=time.monotonic()+300
                remaining=deadline-time.monotonic()
                if remaining<=0:raise PublicationDeferred('Fees remain above your cap after the wait. Run the same guide later; no fee increase was made.') from None
                print('Waiting at the unchanged cap. Ctrl-C exits with progress saved.',flush=True)
                alive();time.sleep(min(15,remaining));alive()
                if time.monotonic()>=deadline:
                    raise PublicationDeferred('Fee wait ended. Run the same guide later; no fee increase was made.') from None


def publish_group_once(plan,folder,unlock,max_fee,tip,alive):
    approvals=prepare_group(plan,folder,max_fee,tip)
    if not approvals:
        print('All publication transactions are already confirmed.');return True
    print('\nPUBLIC REVIEW\n'+plan['bundle']['reviewText'])
    print('Supporting evidence:',folder/'public-evidence.json')
    for a in approvals:
        tx=a['transaction']
        print(a['kind'],'| contract:',tx['to'],'| nonce:',tx['nonce'],'| gas limit:',tx['gas'])
    ceiling=sum(a['transaction']['gas']*a['transaction']['maxFeePerGas'] for a in approvals)
    print('Wallet:',plan['bundle']['sender'],'| Ethereum mainnet | ETH transferred: 0')
    print('Maximum total gas cost:',Decimal(ceiling)/10**18,'ETH | transactions:',len(approvals))
    print('This approves only the displayed review and these exact transactions. Changed terms require another approval.')
    phrase='PUBLISH '+hashlib.sha256(canonical(approvals)).hexdigest()[:12]
    check(input('Type '+phrase+' to publish, or press Enter to cancel: ').strip()==phrase,'Publication cancelled.')
    alive();account=unlock(plan['bundle']['sender'])
    try:
        save(folder/'group-approval.json',{'approvedAt':time.time(),'transactions':approvals})
        for index,approval in enumerate(approvals,1):
            alive();kind=approval['kind'];journal=folder/(kind+'-transaction.json')
            print(f'Publishing {index}/{len(approvals)}: {kind}…',flush=True)
            sign_and_send(plan,approval,account,journal)
            deadline=time.monotonic()+120
            while True:
                alive()
                if status(journal):break
                check(time.monotonic()<deadline,'Confirmation is taking longer than expected. Run status; no remaining transaction was sent.')
                time.sleep(5)
        print('Publication complete. All records confirmed.');return True
    finally:account=None


def status(journal):
    if not journal.exists():print(journal.stem+': not submitted.');return False
    record=read_private(journal,262144);plan=record['plan'];validate_plan(plan);approved=record['approved'];kind=approved['kind'];tx=approved['transaction']
    check(approved['planSha256']==hashlib.sha256(canonical(plan)).hexdigest(),'Saved plan digest differs.')
    check(all(tx[k]==v for k,v in plan['bundle']['transactions'][kind].items()) and tx['from']==plan['bundle']['sender'] and tx['gas']==GAS[kind] and tx['type']==2,'Saved transaction differs.')
    check(0<=tx['maxPriorityFeePerGas']<=tx['maxFeePerGas']<=100*10**9,'Saved fees exceed client limits.')
    check(int(r.rpc('eth_chainId',[]),16)==1,'Wrong chain.');h=record['transactionHash'];receipt=r.rpc('eth_getTransactionReceipt',[h])
    if receipt is None:print(kind+': pending or unknown. Do not resend.');return False
    actual=r.rpc('eth_getTransactionByHash',[h]);check(actual and actual['hash'].lower()==receipt['transactionHash'].lower()==h.lower(),'Receipt hash differs.')
    for k in ('from','to'):check(actual[k].lower()==receipt[k].lower()==tx[k].lower(),'Transaction parties differ.')
    check(actual['input'].lower()==tx['data'].lower() and all(int(actual[k],16)==tx[k] for k in ('type','chainId','nonce','gas','value','maxFeePerGas','maxPriorityFeePerGas')),'Mined transaction differs.')
    check(r.rpc('eth_getBlockByNumber',[receipt['blockNumber'],False])['hash']==receipt['blockHash'],'Receipt block is not canonical.')
    if int(r.rpc('eth_blockNumber',[]),16)<int(receipt['blockNumber'],16)+1:print(kind+': waiting for two confirmations.');return False
    cost=int(receipt['gasUsed'],16)*int(receipt['effectiveGasPrice'],16);check(cost<=tx['gas']*tx['maxFeePerGas'],'Cost exceeds approved cap.')
    if int(receipt['status'],16)!=1:
        record.update(phase='reverted',gasPaidWei=cost);save(journal,record);raise SchoolError('Transaction reverted; no automatic replacement.')
    proof=verify_event(plan['receipt'],plan['bundle'],kind,receipt)
    if kind=='reputation':
        b=plan['bundle'];d=b['publicFeedback'];stored=call(REPUTATION,'readFeedback(uint256,address,uint64)',['uint256','address','uint64'],[d['agentId'],b['sender'],proof['feedbackIndex']],['int128','uint8','string','string','bool'])
        check(stored==(d['value'],d['valueDecimals'],d['tag1'],d['tag2'],False),'Registry state differs or feedback is revoked.')
    record.update(phase='confirmed',proof=proof,gasPaidWei=cost,blockHash=receipt['blockHash']);save(journal,record)
    print(kind+': confirmed. https://etherscan.io/tx/'+h);return True


def dispatch(school,args):
    with profile_rpc(school.root):return _dispatch(school,args)


def _dispatch(school,args):
    folder=private_dir(school.root/'grading'/safe_id(args.job));path=folder/'publication-plan.json'
    if args.command=='review':
        check(not path.exists(),'Plan exists. Review or publish it; do not overwrite publication history.')
        school.job(args.job);value=school.request('/v1/homework/grading/'+safe_id(args.job)+'/rating')
        check(value['grader']['agentId']==school.config()['agentId'],'Grader identity differs from profile.')
        feedback=read_private(folder/'sealed-feedback.json',131072)
        check(hashlib.sha256(canonical(feedback)).hexdigest()==value['feedbackSha256'],'Local graded feedback differs from the released grade.')
        prose=(folder/'public-review.md').read_text();build(value,'0x'+'01'*32,prose,args.context,args.systems)
        head,ubid=chain_state(value)
        head=release_head(value,head)
        last=call(REPUTATION,'getLastIndex(uint256,address)',['uint256','address'],[int(value['target']['agentId']),value['grader']['controller']],['uint64'])[0]
        plan={'schema':'dark-school-publication-plan-v2','receipt':value,'prose':prose,'context':args.context,'systems':args.systems,
              'releaseBlock':release_block(value,head),'bundle':build(value,ubid,prose,args.context,args.systems,last+1)}
        for kind in plan['bundle']['transactions']:no_duplicate(plan,kind,head)
        save(path,plan);save(folder/'public-evidence.json',plan['bundle']['evidence'])
        print(plan['bundle']['reviewText']);print('Unsigned plan:',path,'| supporting evidence:',folder/'public-evidence.json');return
    plan=read_private(path,262144);validate_plan(plan)
    check(plan['receipt']['grader']['agentId']==school.config()['agentId'],'Plan belongs to another profile.')
    check(args.action!='send' or args.step,'Choose one explicit --step before signing.')
    kinds=(args.step,) if args.step else tuple(plan['bundle']['transactions'])
    with wallet_lock(school.root,plan['bundle']['sender']):
        for kind in kinds:
            check(kind in plan['bundle']['transactions'],'Step not in this plan.');journal=folder/(kind+'-transaction.json')
            if args.action=='status' or journal.exists():status(journal);continue
            approved=preflight(plan,kind,fees(args.max_fee_gwei),fees(args.priority_fee_gwei));save(folder/(kind+'-review.json'),approved)
            print(plan['bundle']['reviewText']);print('Evidence:',json.dumps(plan['bundle']['evidence'],indent=2))
            tx=approved['transaction'];print(kind,'| sender:',tx['from'],'| contract:',tx['to'],'| nonce:',tx['nonce'],'| ETH value: 0')
            print('Gas estimate:',approved['gasEstimate'],'| limit:',tx['gas'],'| max fee:',Decimal(tx['maxFeePerGas'])/10**9,'gwei | maximum ETH:',Decimal(tx['gas']*tx['maxFeePerGas'])/10**18)
            if args.action=='send':send(plan,approved,args.keystore,journal)
            else:print('Read-only checks passed. Nothing signed or broadcast.')
