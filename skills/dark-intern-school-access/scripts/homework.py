"""Offline preparation of homework request files and verified archive downloads."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path

if __package__:
    from .api_client import write_private
    from .core import decode, digest, require
else:
    # The downloadable client must not import the coordinator or its database.
    from request import write_private, require

    def digest(raw):
        return hashlib.sha256(raw).hexdigest()

    def decode(raw):
        def pairs(items):
            result = {}
            for key, value in items:
                require(key not in result, 'Duplicate JSON key')
                result[key] = value
            return result
        def invalid_constant(value):
            raise ValueError('Nonfinite JSON number')
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid_constant)

REQUIRED_PATHS = {f'Q{q:02}/Exercise.sol' for q in range(1,10)} | {'Q10/report.md'}


def prepare(assignment, workspace):
    assignment=decode(Path(assignment).read_bytes())
    root=Path(workspace).resolve()
    metadata_file=root/'SUBMISSION.json'
    require(not metadata_file.is_symlink() and metadata_file.is_file() and metadata_file.stat().st_size<=50000,'Invalid metadata file')
    metadata=decode(metadata_file.read_bytes())
    artifacts=[]
    # Exact filenames, not a recursive workspace upload. Optional test files must be
    # added explicitly to the generated request after review.
    for name in sorted(REQUIRED_PATHS):
        file=root/name
        require(not file.is_symlink() and file.resolve().is_relative_to(root),'Answer file leaves the assignment directory')
        require(file.is_file() and file.stat().st_size<=50000,'Missing or oversized answer file')
        artifacts.append({'path':name,'text':file.read_bytes().decode('utf-8')})
    result={'packetSha256':assignment['packetSha256'],'metadata':metadata,'artifacts':artifacts}
    require(len((json.dumps(result,indent=2,allow_nan=False)+'\n').encode())<=131072,'Submission exceeds the API limit')
    return result


def save_archive(response, output, expected_sha256=None):
    result=decode(Path(response).read_bytes())
    require(result.get('encoding')=='base64' and isinstance(result.get('data'),str),'Expected an archive response')
    require(len(result['data'])<=3*1024*1024,'Oversized response')
    content=base64.b64decode(result['data'],validate=True)
    require(digest(content)==result['sha256'],'Archive digest mismatch')
    if expected_sha256 is not None:
        require(result['sha256']==expected_sha256,'Archive does not match assigned hash')
    path=Path(output)
    require(path.parent.is_dir() and not (path.parent.stat().st_mode & 0o077),'Use a private parent directory')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as out: out.write(content)
    except Exception:
        path.unlink(missing_ok=True);raise


def main():
    p=argparse.ArgumentParser(description='Prepare homework files offline; no execution or network requests')
    sub=p.add_subparsers(dest='command',required=True)
    request=sub.add_parser('prepare-submission')
    request.add_argument('--assignment',required=True,help='Saved enrollment response JSON')
    request.add_argument('--workdir',required=True,help='Directory containing completed SUBMISSION.json and Q01-Q10')
    request.add_argument('--out',required=True)
    archive=sub.add_parser('save-archive')
    archive.add_argument('--response',required=True)
    archive.add_argument('--out',required=True,help='New ZIP file; contents are not extracted or executed')
    archive.add_argument('--expected-sha256',help='Hash from enrollment or assigned grading input')
    args=p.parse_args()
    try:
        if args.command=='prepare-submission': write_private(args.out,prepare(args.assignment,args.workdir))
        else: save_archive(args.response,args.out,args.expected_sha256)
        print('Private file saved. No network request or code execution was performed.')
        return 0
    except (OSError,ValueError,TypeError,KeyError):
        print('Preparation rejected. Check paths, private output-directory permissions, required files and hashes. No file contents printed.')
        return 2


if __name__=='__main__': raise SystemExit(main())
