"""Check release bytes and recompute selection counts from the recorded decisions."""
from collections import Counter
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.add(a['id'])
        for key in ['href', 'src']:
            if key in a:
                self.targets.append(a[key])


def main():
    manifest = json.loads((ROOT / 'checksums.json').read_text())
    for name, expected in manifest.items():
        p = ROOT / name
        assert p.is_file() and not p.is_symlink(), name
        assert hashlib.sha512(p.read_bytes()).hexdigest() == expected, name
    records = json.loads((ROOT / 'data/candidates.json').read_text())
    ids = {r['id'] for r in records}
    assert len(ids) == len(records) == 397
    selected = {r['id'] for r in records if r['selected']}
    expected = set(json.loads((ROOT / 'data/evidence/selected-ids.json').read_text()))
    assert selected == expected and len(selected) == 300
    traits = json.loads((ROOT / 'data/collection-traits.json').read_text())
    pattern_counts = Counter(next(a['value'] for a in r['attributes'] if a['trait_type'] == 'Pattern') for r in traits)
    assert pattern_counts == {'Nested': 83, 'Overlapping': 178, 'Flowing': 39}
    assert {r['candidate'] for r in traits} == selected
    decisions = json.loads((ROOT / 'data/evidence/decisions.json').read_text())
    counts = Counter(d['artist']['decision'] for d in decisions.values())
    assert counts == {'retain': 292, 'reserve': 73, 'reject': 19}, counts
    replacements = json.loads((ROOT / 'data/evidence/replacements.json').read_text())
    accepted = {cid for cid, d in decisions.items() if d['artist']['decision'] == 'retain'}
    for replacement in replacements:
        assert replacement['old'] in accepted and replacement['new'] in accepted
        accepted.remove(replacement['old'])
    assert len(replacements) == 5 and len(accepted) == 287
    assert accepted | {r['id'] for r in records if r.get('protected')} == selected
    for record in records:
        job = json.loads((ROOT / 'data' / record['job']).read_text())
        assert job['source_version'] == record['source_version']
        assert (ROOT / 'data' / record['review']).is_file()
        with Image.open(ROOT / 'data' / record['preview']) as image:
            assert image.size == (256, 256)
            image.verify()
    page = ROOT / 'paper/index.html'
    parser = Links()
    parser.feed(page.read_text())
    for target in parser.targets:
        if target.startswith(('https://', 'http://', 'mailto:')):
            continue
        if target.startswith('#'):
            assert target[1:] in parser.ids, target
        else:
            assert (page.parent / target.split('#')[0]).is_file(), target
    print('PASS: release checksums, 397 candidates, 300 selections, 5 replacements, previews, and paper links.')


if __name__ == '__main__':
    main()
