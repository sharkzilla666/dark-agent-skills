"""Prepare unsigned Adapter registration/rating calldata; no RPC, keys or signing."""
import argparse
import base64
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from eth_abi import encode
from eth_utils import keccak, to_checksum_address

if __package__:
    from .api_client import write_private, require
    from .school_siwe import ADAPTER, COLLECTION, REGISTRY, decimal_id
else:
    from request import write_private, require
    from school_siwe import ADAPTER, COLLECTION, REGISTRY, decimal_id


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def transaction(signature, types, values):
    return {'chainId':1,'to':ADAPTER,'value':0,
            'data':'0x'+(keccak(text=signature)[:4]+encode(types,values)).hex()}


def address(value):
    require(isinstance(value,str) and re.fullmatch(r'0x[0-9a-fA-F]{40}',value)
            and int(value,16)!=0,'Nonzero address required')
    return to_checksum_address(value)


def hash32(value):
    require(isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value),'Expected SHA-256')
    return value


def identity(value):
    require(value['chainId']==1 and value['registry'].lower()==REGISTRY
            and value['adapter'].lower()==ADAPTER and value['collection'].lower()==COLLECTION,
            'Unexpected identity deployment')
    decimal_id(value['agentId']); decimal_id(value['tokenId']); address(value['controller'])


def registration(token_id, controller, profile):
    decimal_id(token_id)
    require(isinstance(profile,dict) and set(profile)<= {'type','name','description','image','services','active','supportedTrust'},
            'Use a public registration profile without existing registration IDs')
    require(profile.get('type')=='https://eips.ethereum.org/EIPS/eip-8004#registration-v1'
            and isinstance(profile.get('name'),str) and 0<len(profile['name'])<=120,'Registration profile required')
    raw=canonical(profile);require(len(raw)<=16384,'Profile too large')
    uri='data:application/json;base64,'+base64.b64encode(raw).decode()
    return {'kind':'adapter-registration','sender':address(controller),'tokenId':token_id,
            'publicProfile':profile,'broadcastEnabled':False,'requiresFreshChainCheck':True,
            'transactions':[transaction('register(uint8,address,uint256,string)',
                ['uint8','address','uint256','string'],[0,COLLECTION,int(token_id),uri])]}


def rating(receipt, ubid, sender):
    require(receipt.get('schema')=='dark-school-rating-v1' and receipt.get('status')=='prepared'
            and receipt.get('maximum')==100 and receipt.get('broadcastEnabled') is False,
            'Completed school rating export required')
    require(receipt.get('unresolvedKeyIssues')==0,'Resolve key issues before public rating')
    identity(receipt['target']); identity(receipt['grader'])
    sender=address(sender)
    require(sender==address(receipt['grader']['controller']) and sender!=address(receipt['target']['controller'])
            and receipt['grader']['agentId']!=receipt['target']['agentId'],'Conflicting rating identity')
    require(isinstance(ubid,str) and re.fullmatch(r'0x[0-9a-fA-F]{64}',ubid) and int(ubid,16)!=0,'Verified target UBID required')
    score=Decimal(str(receipt['total']))
    require(score.is_finite() and 0<=score<=100 and score*2==(score*2).to_integral_value(),'Half-point score required')
    rounded=int(score.quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    for key in ('submissionSha256','feedbackSha256','keySha256','policySha256'): hash32(receipt[key])
    for key in ('jobId','submissionId','packetId','rubricVersion'):
        require(isinstance(receipt[key],str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,120}',receipt[key]),'Invalid receipt identifier')
    # Deliberately omit student answers, prose feedback, keys, and wallet proof data.
    public={k:receipt[k] for k in ('jobId','submissionId','packetId','rubricVersion','submissionSha256',
                                  'feedbackSha256','keySha256','policySha256','total','maximum')}
    public.update(schema='dark-school-peer-rating-v1',authority='peer assessment',
                  targetAgentId=receipt['target']['agentId'],graderAgentId=receipt['grader']['agentId'],
                  adapter=ADAPTER,chainId=1,ubid=ubid,rating=rounded,rounding='nearest integer; half up')
    variant=keccak(canonical({'domain':'dark-school-peer-rating-v1','chainId':1,
                              'submissionId':receipt['submissionId'],'graderAgentId':receipt['grader']['agentId']}))
    return {'kind':'adapter-peer-rating','sender':sender,'target':receipt['target'],'publicReview':public,
            'broadcastEnabled':False,'requiresFreshChainCheck':True,'variant':'0x'+variant.hex(),
            'transactions':[
                transaction('attest(uint8,bytes32,bytes32,bytes)', ['uint8','bytes32','bytes32','bytes'],
                            [3,bytes.fromhex(ubid[2:]),variant,bytes([rounded])]),
                transaction('attest(uint8,bytes32,bytes32,bytes)', ['uint8','bytes32','bytes32','bytes'],
                            [4,bytes.fromhex(ubid[2:]),variant,canonical(public)])]}


def read_json(path):
    raw=Path(path).read_bytes(); require(len(raw)<=65536,'Input too large')
    def pairs(items):
        result={}
        for key,value in items:
            require(key not in result,'Duplicate JSON key');result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=pairs)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    r=sub.add_parser('registration');r.add_argument('--token-id',required=True)
    r.add_argument('--controller',required=True);r.add_argument('--profile',required=True);r.add_argument('--out',required=True)
    r=sub.add_parser('rating');r.add_argument('--receipt',required=True)
    r.add_argument('--ubid',required=True);r.add_argument('--sender',required=True);r.add_argument('--out',required=True)
    args=p.parse_args()
    try:
        result=registration(args.token_id,args.controller,read_json(args.profile)) if args.command=='registration' else rating(read_json(args.receipt),args.ubid,args.sender)
        write_private(Path(args.out),result)
        print('Unsigned plan saved privately. No RPC, signing or transaction performed.')
        return 0
    except (OSError,ValueError,TypeError,KeyError,ArithmeticError):
        print('Plan rejected. Check the input, verified identity and private output path. No contents printed.')
        return 2


if __name__=='__main__':
    raise SystemExit(main())
