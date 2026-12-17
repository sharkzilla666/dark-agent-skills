"""Exact, bounded SIWE message format shared by the school server and local signer."""
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from eth_utils import to_checksum_address

CHAIN_ID = 1
REGISTRY = '0x8004a169fb4a3325136eb29fa0ceb6d2e539a432'
ADAPTER = '0xde152afb7db5373f34876e1499fbd893a82dd336'
COLLECTION = '0xfb76734ba3ff2f336894a263fe80fb43e4a6101b'
CHALLENGE_SECONDS = 300
SESSION_SECONDS = 3600
PUBLIC_ORIGIN = 'https://api.dark-intern.com'


def require(condition, message='Invalid school login data'):
    if not condition:
        raise ValueError(message)


def decimal_id(value):
    require(isinstance(value,str) and re.fullmatch(r'0|[1-9][0-9]{0,77}',value))
    require(int(value) < 2**256)
    return value


def local_base(value):
    """Historical name retained for clients: accept loopback or the pinned HTTPS origin."""
    require(isinstance(value,str))
    if value in (PUBLIC_ORIGIN, PUBLIC_ORIGIN+'/'):
        return PUBLIC_ORIGIN
    parsed = urlsplit(value)
    require(parsed.scheme == 'http' and parsed.hostname in ('127.0.0.1','localhost')
            and parsed.port is not None and 1024 <= parsed.port <= 65535
            and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment
            and parsed.path in ('','/'), 'Use loopback HTTP or the approved HTTPS API origin')
    return f'http://{parsed.hostname}:{parsed.port}'


def message_for(c):
    require(c['version']==1 and c['chainId']==CHAIN_ID and c['registry']==REGISTRY
            and c['adapter']==ADAPTER and c['collection']==COLLECTION)
    base=local_base(c['baseUrl'])
    require(base==c['baseUrl'])
    decimal_id(c['agentId']); decimal_id(c['tokenId'])
    require(isinstance(c['address'],str) and re.fullmatch(r'0x[0-9a-fA-F]{40}',c['address']))
    address=to_checksum_address(c['address'])
    require(c['address']==address and int(address,16)!=0)
    require(isinstance(c['nonce'],str) and re.fullmatch(r'[0-9a-f]{48}',c['nonce']))
    require(type(c['issuedAt']) is int and type(c['expiresAt']) is int
            and c['expiresAt']-c['issuedAt']==CHALLENGE_SECONDS)
    def stamp(value):
        return datetime.fromtimestamp(value,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    return (f"{base} wants you to sign in with your Ethereum account:\n{address}\n\n"
            f"Sign in to Dark Intern School as ERC-8004 agent {c['agentId']}. No transactions, payments, or approvals.\n\n"
            f"URI: {base}/v1/auth/verify\nVersion: 1\nChain ID: {CHAIN_ID}\nNonce: {c['nonce']}\n"
            f"Issued At: {stamp(c['issuedAt'])}\nExpiration Time: {stamp(c['expiresAt'])}\nResources:\n"
            f"- urn:erc8004:{CHAIN_ID}:{REGISTRY}:{c['agentId']}\n"
            f"- urn:erc721:{CHAIN_ID}:{COLLECTION}:{c['tokenId']}")


def validate_challenge(c, base, now):
    require(isinstance(c,dict) and set(c)=={'version','chainId','registry','adapter','collection','baseUrl',
            'agentId','tokenId','address','nonce','issuedAt','expiresAt','message'})
    require(c['baseUrl']==local_base(base))
    require(c['message']==message_for(c))
    require(c['issuedAt'] <= now+30 and now < c['expiresAt'], 'Login challenge expired; prepare a new one')
    return c
