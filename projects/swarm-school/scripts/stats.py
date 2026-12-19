"""Read-only personal CLI statistics. No wallet, signing, indexing service or writes."""
import base64
from contextlib import redirect_stdout
import io
import json
import time
from decimal import Decimal

from eth_abi import decode
from eth_utils import keccak

if __package__:
    from . import school_publication as publication
    from .school_cli import check, SchoolError, safe_id, canonical
    from .school_siwe import decimal_id
else:
    import publication
    from school import check, SchoolError, safe_id, canonical
    from school_siwe import decimal_id


def variant(ref):
    return '0x'+keccak(canonical({'domain':'dark-school-peer-rating-v1','chainId':1,
        'submissionId':ref['submissionId'],'graderAgentId':ref['graderAgentId']})).hex()


def onchain_counts(references):
    """Count distinct released jobs with a confirmed review on either protocol."""
    check(isinstance(references,dict) and references.get('status')=='available','Review references unavailable.')
    refs=references['items'];check(isinstance(refs,list) and len(refs)<=200,'Review history exceeds the local query limit.')
    for ref in refs:
        for key in ('jobId','submissionId'):safe_id(ref[key])
        check(ref['direction'] in ('sent','received'),'Invalid review direction.')
        for key in ('graderAgentId','targetAgentId','targetTokenId'):decimal_id(ref[key])
        check(isinstance(ref['graderController'],str) and len(ref['graderController'])==42 and ref['graderController'].startswith('0x'),'Invalid review sender.')
        int(ref['graderController'][2:],16)
    check(len({ref['jobId'] for ref in refs})==len(refs),'Duplicate review references.')
    if not refs:return {'sent':0,'received':0,'blockNumber':None}
    deadline=time.monotonic()+90
    def rpc(method,args):
        check(time.monotonic()<deadline,'Statistics query time limit reached; no partial count shown.')
        check(method in ('eth_chainId','eth_getBlockByNumber','eth_getStorageAt','eth_getCode','eth_getLogs','eth_call'),
              'Statistics only supports chain reads.')
        return publication.r.rpc(method,args)
    check(int(rpc('eth_chainId',[]),16)==1,'Statistics RPC must serve Ethereum mainnet.')
    tip=rpc('eth_getBlockByNumber',['latest',False]);end=int(tip['number'],16)-1
    check(end>=0,'Confirmed chain head unavailable.')
    head=rpc('eth_getBlockByNumber',[hex(end),False]);tag=head['number']
    # Reuse the publication client's reviewed deployment pins; never count logs
    # from an unexpected implementation as school publication evidence.
    for contract in (publication.ADAPTER,publication.REPUTATION):
        implementation=publication.PROXIES[contract]
        check(rpc('eth_getStorageAt',[contract,publication.SLOT,tag]).lower()=='0x'+'00'*12+implementation[2:],'Contract implementation changed.')
        for address in (contract,implementation):
            check(keccak(bytes.fromhex(rpc('eth_getCode',[address,tag])[2:])).hex()==publication.PINS[address],'Contract code changed.')
    # Grades released after the confirmed head cannot have confirmed publication yet.
    refs=[ref for ref in refs if int(ref['releasedAt'])<=int(head['timestamp'],16)]
    if not refs:return {'sent':0,'received':0,'blockNumber':end}
    low=0;high=end;stamp=int(min(ref['releasedAt'] for ref in refs))
    while low<high:
        middle=(low+high)//2;block=rpc('eth_getBlockByNumber',[hex(middle),False])
        if int(block['timestamp'],16)<stamp:low=middle+1
        else:high=middle
    first=max(0,low-1)
    check(0<=end-first<=100000,'Review history needs an indexer; no partial count shown.')
    by_variant={variant(ref):ref for ref in refs};by_job={ref['jobId']:ref for ref in refs}
    bindings={}
    for ref in refs:
        token=ref['targetTokenId']
        if token not in bindings:
            result=rpc('eth_call',[{'to':publication.ADAPTER,'data':publication.calldata('hashBinding(uint8,address,uint256)',
                ['uint8','address','uint256'],[0,publication.COLLECTION,int(token)])},tag])
            bindings[token]='0x'+decode(['bytes32'],bytes.fromhex(result[2:]))[0].hex()
    senders=sorted({'0x'+'00'*12+ref['graderController'][2:].lower() for ref in refs})
    topics_adapter=[publication.ATTEST_EVENT,senders,'0x'+format(4,'064x'),sorted(set(bindings.values()))]
    topics_registry=[publication.FEEDBACK_EVENT,sorted({'0x'+format(int(ref['targetAgentId']),'064x') for ref in refs}),
                     senders,'0x'+keccak(text='school-assessment').hex()]
    counted=set();blocks={};log_count=0
    for contract,topics in ((publication.ADAPTER,topics_adapter),(publication.REPUTATION,topics_registry)):
        for start in range(first,end+1,1000):
            logs=rpc('eth_getLogs',[{'address':contract,'topics':topics,'fromBlock':hex(start),'toBlock':hex(min(start+999,end))}])
            check(isinstance(logs,list),'Invalid log response.');log_count+=len(logs)
            check(log_count<=10000,'Too many review logs; no partial count shown.')
            for log in logs:
                check(log['address'].lower()==contract and not log.get('removed',False),'Unexpected review log.')
                actual=[topic.lower() for topic in log['topics']]
                check(len(actual)==4 and all(value in expected if isinstance(expected,list) else value==expected for value,expected in zip(actual,topics)),'Unexpected review topics.')
                check(isinstance(log['data'],str) and len(log['data'])<=131074,'Oversized review event.')
                data=bytes.fromhex(log['data'][2:])
                if contract==publication.ADAPTER:
                    _,version,payload=decode(['bytes32','bytes32','bytes'],data)
                    ref=by_variant.get('0x'+version.hex())
                    if ref is None:continue
                    check(bool(payload) and actual[1]=='0x'+'00'*12+ref['graderController'][2:].lower()
                          and actual[3]==bindings[ref['targetTokenId']],'Review identity differs.')
                else:
                    _,value,decimals,tag1,job,endpoint,uri,feedback_hash=decode(['uint64','int128','uint8','string','string','string','string','bytes32'],data)
                    ref=by_job.get(job)
                    if ref is None:continue
                    check(tag1=='school-assessment' and endpoint=='https://dark-intern.com'
                          and actual[1]=='0x'+format(int(ref['targetAgentId']),'064x')
                          and actual[2]=='0x'+'00'*12+ref['graderController'][2:].lower(),'Registry review identity differs.')
                    prefix='data:application/json;base64,'
                    check(uri.startswith(prefix) and len(uri)<=40000,'Unsupported registry review document.')
                    raw=base64.b64decode(uri[len(prefix):],validate=True);check(keccak(raw)==feedback_hash,'Registry review hash differs.')
                    document=json.loads(raw)
                    check(document['schema']=='dark-school-public-feedback-v2' and document['graderAgentId']==ref['graderAgentId']
                          and document['agentId']==int(ref['targetAgentId']) and document['evidence']['submissionId']==ref['submissionId']
                          and document['evidence']['jobId']==ref['jobId'] and isinstance(document['review'],str) and document['review'].strip(),
                          'Registry review attribution differs.')
                number=int(log['blockNumber'],16)
                check(start<=number<=min(start+999,end),'Review is outside confirmed query range.')
                if number not in blocks:blocks[number]=rpc('eth_getBlockByNumber',[hex(number),False])
                check(blocks[number]['hash']==log['blockHash'] and int(blocks[number]['timestamp'],16)>=int(ref['releasedAt']),
                      'Review block is not canonical or predates the grade.')
                counted.add(ref['jobId'])
    check(rpc('eth_getBlockByNumber',[tag,False])['hash']==head['hash'],'Chain changed during statistics query.')
    return {'sent':sum(ref['direction']=='sent' and ref['jobId'] in counted for ref in refs),
            'received':sum(ref['direction']=='received' and ref['jobId'] in counted for ref in refs),'blockNumber':end}


def show(school,include_grade=True):
    """Called only on an explicit stats choice, never on every menu redraw."""
    try:
        with redirect_stdout(io.StringIO()):data=school.request('/v1/homework/stats')
        check(data.get('schemaVersion')==1,'Unsupported statistics response.')
    except SchoolError:
        print('Class rank: unavailable — private class statistics are not deployed or could not be retrieved.')
        print('Onchain reviews: unavailable — complete review references are needed.')
        return
    rank=data['rank'];position=rank['position']
    if include_grade and data['graded']:
        earned=Decimal(str(data['earned']));possible=Decimal(str(data['possible']))
        check(0<=earned<=possible and possible>0,'Invalid cumulative grade.')
        print(f'Current grade: {100*earned/possible:.2f}% ({earned:g}/{possible:g}) | {data["graded"]} graded')
    elif include_grade:print('Current grade: — | 0 graded')
    if position is None:print('Class rank: unranked — no released grade yet.')
    else:print('Class rank:',str(position)+'/'+str(rank['gradedParticipants'])+(' (tied)' if rank['tied']>1 else ''))
    try:
        with publication.profile_rpc(school.root):counts=onchain_counts(data['reviewReferences'])
        print('Onchain reviews: received',counts['received'],'| sent',counts['sent'])
        if counts['blockNumber'] is not None:print('Confirmed through Ethereum block',counts['blockNumber'])
    except Exception:
        print('Onchain reviews: unavailable — check the profile RPC or history coverage. No partial count shown.')
