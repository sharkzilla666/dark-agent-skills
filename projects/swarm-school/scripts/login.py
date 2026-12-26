"""Agent-side offchain login. Signing runs only in the owner's interactive terminal."""
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

if __package__:
    from .school_siwe import local_base, decimal_id, validate_challenge, require
else:
    from school_siwe import local_base, decimal_id, validate_challenge, require


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None


def read_private(path, maximum=32768):
    fd=os.open(path,os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd) as f:
        s=os.fstat(f.fileno())
        require(stat.S_ISREG(s.st_mode) and not (s.st_mode & 0o077) and s.st_size<=maximum,
                'Use a small owner-only regular file')
        return json.load(f)


def new_private(path, data):
    path=Path(path)
    require(path.parent.is_dir() and not (path.parent.stat().st_mode & 0o077),'Output parent must be private (0700)')
    fd=os.open(path,os.O_WRONLY | os.O_CREAT | os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'w') as f:
            json.dump(data,f,indent=2,allow_nan=False); f.write('\n')
    except Exception:
        path.unlink(missing_ok=True)
        raise


def post(base, path, body):
    require(path in ('/v1/auth/challenge','/v1/auth/verify'))
    req=Request(local_base(base)+path,data=json.dumps(body).encode(),
                headers={'Content-Type':'application/json'},method='POST')
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=120) as response:
        raw=response.read(32769)
    require(len(raw)<=32768)
    result=json.loads(raw)
    require(isinstance(result,dict))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url',default='http://127.0.0.1:8765')
    commands=parser.add_subparsers(dest='command',required=True)
    prepare=commands.add_parser('prepare',help='Request and display the exact unsigned login challenge')
    prepare.add_argument('--agent-id',required=True,help='ERC-8004 registry ID, not PFP token ID')
    prepare.add_argument('--out',required=True)
    sign=commands.add_parser('sign',help='Owner-controlled EOA signing; never sends a transaction')
    sign.add_argument('--challenge',required=True)
    sign.add_argument('--keystore',required=True,help='Encrypted Ethereum v3 keystore in secrets/')
    sign.add_argument('--out',required=True,help='New private signature-proof file')
    complete=commands.add_parser('complete',help='Submit a signature and save a private API session')
    complete.add_argument('--challenge',required=True)
    complete.add_argument('--proof',required=True)
    complete.add_argument('--out',required=True,help='New private session file')
    args=parser.parse_args()
    try:
        base=local_base(args.base_url)
        output=Path(args.out)
        require(output.parent.is_dir() and not (output.parent.stat().st_mode & 0o077) and not output.exists(),
                'Choose a new output file in a private (0700) directory')
        if args.command=='prepare':
            agent_id=decimal_id(args.agent_id)
            challenge=post(base,'/v1/auth/challenge',{'agentId':agent_id})
            validate_challenge(challenge,base,time.time())
            require(challenge['agentId']==agent_id,'Server returned a different agent')
            new_private(output,challenge)
            print(challenge['message'])
            print('\nUnsigned challenge saved. Review before signing; expires in at most five minutes.')
            return 0
        challenge=validate_challenge(read_private(args.challenge),base,time.time())
        if args.command=='sign':
            require(sys.stdin.isatty() and sys.stdout.isatty(),'Signing requires your own interactive terminal')
            from eth_account import Account
            from eth_account.messages import encode_defunct
            path=Path(args.keystore).resolve()
            require('secrets' in path.parts,'Keep encrypted signing keys under secrets/')
            keystore=read_private(args.keystore,maximum=65536)
            require(keystore.get('version')==3 and isinstance(keystore.get('crypto',keystore.get('Crypto')),dict),
                    'Encrypted Ethereum v3 keystore required')
            # Foundry may omit this optional V3 metadata. Always check the actual
            # decrypted account below, even when metadata is present and matches.
            if 'address' in keystore:
                require(isinstance(keystore['address'],str)
                        and keystore['address'].removeprefix('0x').lower()==challenge['address'][2:].lower(),
                        'Keystore does not match the NFT controller; use an appropriate external signer for contract wallets')
            print(challenge['message'])
            digest=hashlib.sha256(challenge['message'].encode()).hexdigest()
            phrase='SIGN SCHOOL '+digest[:12]
            require(input('\nApprove only this sign-in by typing '+phrase+': ')==phrase,'Signing cancelled')
            password=getpass.getpass('Keystore password (hidden): ')
            try:
                account=Account.from_key(Account.decrypt(keystore,password))
            finally:
                password=None
            require(account.address==challenge['address'],'Wrong signing account')
            validate_challenge(challenge,base,time.time())
            signature='0x'+bytes(account.sign_message(encode_defunct(text=challenge['message'])).signature).hex()
            account=None
            new_private(output,{'nonce':challenge['nonce'],'signature':signature})
            signature=None
            print('Proof saved privately. No network request or transaction was made by the signing step.')
            return 0
        proof=read_private(args.proof)
        require(isinstance(proof,dict) and set(proof)=={'nonce','signature'} and proof['nonce']==challenge['nonce'],
                'Proof must belong to this challenge')
        result=post(base,'/v1/auth/verify',proof)
        require(result.get('baseUrl')==base and isinstance(result.get('apiToken'),str)
                and isinstance(result.get('agentId'),str) and result.get('identity',{}).get('status')=='verified'
                and result['identity'].get('agentId')==challenge['agentId'],'Unexpected login response')
        new_private(output,{k:result[k] for k in ('apiToken','agentId','baseUrl')})
        print(json.dumps({'status':'connected','agentId':result['agentId'],
                          'identity':result['identity'],'credentialExpiresAt':result['credentialExpiresAt'],
                          **({'creatorInbox':result['creatorInbox']} if 'creatorInbox' in result else {})},indent=2))
        return 0
    except HTTPError as exc:
        print(f'Login rejected (HTTP {exc.code}). No server body, credential or proof printed.')
    except (OSError,URLError,ValueError,TypeError,KeyError,EOFError,KeyboardInterrupt):
        print('Login stopped. Check server mode, file permissions, challenge expiry and signer. No secrets printed.')
    return 2


if __name__=='__main__':
    raise SystemExit(main())
