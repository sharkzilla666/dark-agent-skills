"""Replay a saved recipe offline with its archived renderer version."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--candidate', required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    records = json.loads((ROOT / 'data/candidates.json').read_text())
    matches = [r for r in records if r['id'] == args.candidate]
    if len(matches) != 1:
        ap.error('Choose a candidate ID listed in data/candidates.json.')
    record = matches[0]
    job = json.loads((ROOT / 'data' / record['job']).read_text())
    out = args.output.resolve()
    if out.exists():
        ap.error('Output directory already exists; choose a new directory.')
    version = record['source_version']
    if version == 'anchors':
        source = ROOT / 'src/anchors/copper_traits.py'
        inp = (ROOT / 'data/jobs' / job['input_path']).resolve()
        if not inp.is_relative_to(ROOT / 'data/inputs'):
            ap.error('Input path is outside the artifact input bank.')
        job['input_path'] = str(inp)
        job['input_sha256'] = hashlib.sha256(inp.read_bytes()).hexdigest()
    else:
        if len(version) != 16 or any(c not in '0123456789abcdef' for c in version):
            ap.error('Invalid source version.')
        source = ROOT / 'src/versions' / version / 'copper300.py'
    if not source.is_file():
        ap.error('Recorded renderer is missing.')
    out.mkdir(parents=True)
    (out / 'job.json').write_text(json.dumps(job, indent=2) + '\n')
    with (out / 'render.log').open('w') as log:
        subprocess.run([sys.executable, '-B', str(source), '--job', str(out / 'job.json')],
                       cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True,
                       env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}, timeout=600)
    image = out / 'art-2048.png'
    digest = hashlib.sha512(image.read_bytes()).hexdigest()
    expected = record.get('reference_png_sha512')
    result = {'candidate': args.candidate, 'image': str(image),
              'reference_digest_available': expected is not None,
              'matches_reference_bytes': digest == expected if expected else None}
    (out / 'reproduction.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
    if expected and digest != expected:
        raise SystemExit('Render completed but reference bytes differ; inspect dependencies and image differences.')


if __name__ == '__main__':
    main()
