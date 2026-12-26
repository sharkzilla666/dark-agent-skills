"""Private, reusable lab setup. Defaults are packet context, never fresh remote state."""
import re

if __package__:
    from . import school_cli as c, school_labs as labs, school_lab_rounds as rounds
else:
    import school as c
    import labs
    import lab_rounds as rounds


def path(school, lab_id):
    return rounds.local_path(school.root / 'lab-round-profiles' / (c.safe_id(lab_id) + '.json'))


def validate(value, lab_id):
    c.check(isinstance(value, dict) and set(value) == {'schema', 'labId', 'engagement', 'repositoryUrl',
            'repoPath', 'scope', 'requirementsPath', 'requirementsSha256', 'revision', 'originNote'}
            and value['schema'] == 1 and value['labId'] == lab_id, 'Invalid saved lab setup.')
    c.safe_id(value['engagement']); rounds.text(value['originNote'], 'Setup provenance')
    if value['repositoryUrl'] is not None: rounds.source_kind(value['repositoryUrl'])
    c.check(isinstance(value['scope'], list) and len(value['scope']) <= 30, 'Save at most 30 scope paths.')
    for name in value['scope']: rounds.safe_name(name)
    for key in ('repoPath', 'requirementsPath'):
        if value[key] is not None:
            c.check(isinstance(value[key], str) and value[key] == str(rounds.local_path(value[key])), 'Setup paths must be absolute local paths without symlinks.')
    for key, pattern in (('revision', '[a-fA-F0-9]{40}|[a-fA-F0-9]{64}'), ('requirementsSha256', '[a-f0-9]{64}')):
        c.check(value[key] is None or isinstance(value[key], str) and re.fullmatch(pattern, value[key]), 'Invalid saved ' + key + '.')
    return value


def save(school, lab_id, value):
    validate(value, lab_id)
    c.save(path(school, lab_id), value)
    return value


def packet_file(manifest, name):
    data = rounds.read_bytes(labs.CATALOG / manifest['id'] / name)
    c.check(rounds.sha(data) == manifest.get('files', {}).get(name), 'Default setup packet evidence changed; restore the packet.')
    return data


def ensure(school, lab_id):
    target = path(school, lab_id)
    if target.exists(): return validate(rounds.read_json(target), lab_id)
    manifest = labs.load_manifest(lab_id)
    value = {'schema': 1, 'labId': lab_id, 'engagement': 'creator-review', 'repositoryUrl': None,
             'repoPath': None, 'scope': [], 'requirementsPath': None, 'requirementsSha256': None,
             'revision': None, 'originNote': 'User-configured local setup; remote state and ownership are unverified.'}
    if lab_id == 'lab-001':
        import json
        source = json.loads(packet_file(manifest, 'source-provenance.json'))
        data = packet_file(manifest, 'CREATOR_CLARIFICATIONS.md')
        reference = ('Lab 1 packet v' + str(manifest['version']) + ' CREATOR_CLARIFICATIONS.md, SHA-256 '
                     + rounds.sha(data) + '; owner-relayed creator statement, not independently authenticated.')
        items = []
        for line in data.decode().splitlines():
            cells = [v.strip() for v in line.split('|')]
            if len(cells) == 5 and cells[1] in ('Q1a', 'Q1b', 'Q2a', 'Q2b', 'Q3', 'Q4'):
                items.append({'id': cells[1], 'statement': cells[2], 'provenance': reference, 'status': 'creator-stated'})
        c.check({v['id'] for v in items} == {'Q1a', 'Q1b', 'Q2a', 'Q2b', 'Q3', 'Q4'}, 'Cannot derive the known creator requirements from this packet.')
        items.append({'id': 'Q5', 'statement': 'Obtain independently checkable deployment, configuration and dependency provenance before claiming equivalence to the reviewed source.',
                      'provenance': reference + ' See Q5 deployment assertions awaiting verification.', 'status': 'unresolved'})
        req = rounds.requirements({'schema': 1, 'items': items})
        req_path = target.with_name(lab_id + '-requirements.json')
        # Preserve a user's existing requirements even if only the setup pointer was removed.
        if not req_path.exists(): c.save(req_path, req)
        else: req = rounds.requirements(rounds.read_json(req_path))
        url, revision = source['sourceUrl'].rsplit('/', 1)
        c.check(revision == source['gistRevision'], 'Packet source revision is inconsistent.')
        value.update(repositoryUrl=url, scope=sorted(source['gistFiles']), revision=revision,
                     requirementsPath=str(req_path), requirementsSha256=labs.digest(req),
                     originNote='Lab 1 packet v' + str(manifest['version']) + ' defaults. Saved Gist revision is a historical pin, not a latest-source check. Creator intent is owner-relayed and unverified.')
    return save(school, lab_id, value)


def requirements_digest(value):
    c.check(value['requirementsPath'], 'Choose a requirements JSON file in saved setup.')
    return labs.digest(rounds.requirements(rounds.read_json(value['requirementsPath'])))


def show(value):
    print('\nSaved lab setup:', value['labId'])
    print('Engagement:', value['engagement'])
    print('Creator URL:', value['repositoryUrl'] or 'not set')
    print('Local clone:', value['repoPath'] or 'choose once on first start')
    print('Scope:', ', '.join(value['scope']) or 'not set')
    print('Requirements:', value['requirementsPath'] or 'not set')
    print('Saved commit:', value['revision'] or 'not set')
    print(value['originNote'])


def configure(school, lab_id):
    value = dict(ensure(school, lab_id)); show(value)
    print('Enter keeps each saved value. Changes apply to future rounds; existing rounds stay pinned.')
    for key, label in (('engagement', 'Engagement name'), ('repositoryUrl', 'Creator repository/Gist URL'),
                       ('repoPath', 'Local Git clone folder')):
        answer = input(label + ' [' + (value[key] or 'not set') + ']: ').strip()
        if answer: value[key] = str(rounds.local_path(answer)) if key == 'repoPath' else answer
    answer = input('Scope [' + ','.join(value['scope']) + ']: ').strip()
    if answer: value['scope'] = [v.strip() for v in answer.split(',')]
    answer = input('Requirements JSON [' + (value['requirementsPath'] or 'not set') + ']: ').strip()
    if answer: value['requirementsPath'] = str(rounds.local_path(answer))
    if value['requirementsPath']: value['requirementsSha256'] = requirements_digest(value)
    save(school, lab_id, value)
    print('Lab setup saved privately. No clone, pull, approval or publication performed.')
    return value
