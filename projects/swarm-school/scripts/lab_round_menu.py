"""Foreground local round guide. GitHub and creator permissions stay outside the client."""
from pathlib import Path

if __package__:
    from . import school_cli as c, school_lab_rounds as rounds, school_labs as labs, school_lab_setup as setup
    from . import school_lab_source as source
    from .school_guide import choose
else:
    import school as c
    import lab_rounds as rounds, labs
    import lab_setup as setup
    import lab_source as source
    from guide import choose


def prompt(folder):
    frozen = rounds.manifest_at(folder)
    if (folder / 'review.json').exists():
        rounds.record_at(folder)
        print('This review is sealed. Use the creator handoff or start a successor round; do not reopen its answers.')
        return
    print('\nPaste into your auditor agent terminal:\n')
    print('Read ' + str(folder / 'TASK.md') + '. Complete this local review round in its answers/ folder. '
          'Follow control.json and correct needs_revision feedback. Stop when waiting or stopped. '
          'Do not complete the creator response, handle wallet files or run signing commands.')
    print('\n' + rounds.CONTEXT_CHECK)
    if frozen.get('changeEvidencePolicy') == 1:
        print('\nInclude changes.json: finding-linked decisions and authored before/after tests for Solidity patches. '
              'Read the change-evidence instructions and comparison template in this task. Unexecuted proposals stay unverified.')
    print('\nKeep this owner menu available. When the agent writes READY, choose Collect answers.')


def resume(folder):
    while True:
        rounds.manifest_at(folder)
        has_review = (folder / 'review.json').exists()
        has_response = (folder / 'creator-response.json').exists()
        if has_review: rounds.record_at(folder)
        if has_response: rounds.decisions_at(folder)
        print('\n' + folder.name + ' | ' + ('Creator response recorded (unverified)' if has_response else
              'Waiting for the creator' if has_review else 'Auditor work'))
        print('Workspace:', folder / 'workspace')
        choices = [('p', 'Show auditor prompt'), ('c', 'Collect answers / retry validation')]
        if has_review: choices += [('v', 'Read contributor comment / creator handoff'), ('i', 'Import response received from the creator')]
        answer = choose('Local repository round', choices + [('a', 'Full-audit checkpoint guidance'), ('0', 'Back')])
        if answer == '0': return
        try:
            if answer == 'a': print('\n' + rounds.CHECKPOINT_GUIDANCE)
            elif answer == 'p': prompt(folder)
            elif answer == 'c':
                record = rounds.collect(folder)
                print('Review recorded locally. Send creator-request to the project creator.' if record else
                      rounds.read_json(folder / 'control.json')['reason'])
                if not record:
                    print('Follow-up for your agent: Read control.json, correct answers, and write READY.json again. Do not answer as the creator.')
            elif answer == 'v':
                rounds.collect(folder)
                print((folder / 'creator-request' / 'comment.md').read_text())
                print('Detailed review:', folder / 'creator-request' / 'review.md')
                print('Creator packet:', folder / 'creator-request')
                print('Review its files before sharing manually. Only the creator and their agent should complete response-template.json.')
            elif answer == 'i':
                source = input('Path to response returned by the creator (Enter to cancel): ').strip()
                if not source: continue
                rounds.import_response(folder, source)
                print('Recorded as an unverified creator declaration. No edit, merge, upload or publication was authorized.')
        except (c.SchoolError, OSError) as exc:
            print('Action paused:', str(exc))


def start_interactive(school, lab_id):
    saved = setup.ensure(school, lab_id)
    if not saved['repositoryUrl'] or not saved['scope'] or not saved['requirementsPath']:
        saved = setup.configure(school, lab_id)
    name = saved['engagement']
    parent = rounds.engagement_path(school, lab_id, name)
    prior = rounds.round_paths(parent)
    if prior and not (prior[-1] / 'creator-response.json').exists():
        print('Resume the current round before starting another.'); resume(prior[-1]); return
    print('Use the creator-owned GitHub repository or Gist. Each profile keeps its own local source cache and review workspaces.')
    if not saved['repoPath']:
        print('Default source folder:', source.destination(school, lab_id))
        action = choose('Prepare local source', [('d', 'Download public source into the default folder'),
                                               ('e', 'Use an existing Git clone'), ('0', 'Cancel')])
        if action == '0': return
        if action == 'd':
            if not saved['revision']:
                saved['revision'] = input('Full creator commit/revision to download: ').strip()
                setup.save(school, lab_id, saved)
            saved = source.prepare(school, lab_id)
        else:
            repo = input('Local Git clone folder (saved for reuse; Enter to cancel): ').strip()
            if not repo: return
            saved['repoPath'] = str(rounds.local_path(repo))
            c.check((rounds.local_path(repo) / '.git').is_dir(), 'Select an existing Git clone, not a source ZIP folder.')
            setup.save(school, lab_id, saved)
    setup.show(saved)
    repo = saved['repoPath']; url = saved['repositoryUrl']
    if prior:
        c.check(rounds.read_json(parent / 'engagement.json')['repositoryUrl'] == url,
                'Saved creator URL changed. Choose a new engagement name in Lab setup.')
    kind = rounds.source_kind(url)
    if kind == 'github-gist':
        print('Gist mode: share forks/comments/patches; the creator applies accepted edits. Each round pins a full Gist revision.')
    print('Before choosing the commit, check the creator-designated branch/reference and recent peer feedback. '
          'Update a clean checkout separately; preserve existing edits. Comments need a separate GitHub/Gist check. '
          'The school does not fetch or verify freshness automatically.')
    current_requirements = setup.requirements_digest(saved)
    if current_requirements != saved['requirementsSha256']:
        print('Requirements changed since setup was saved. Review the file shown above before starting; this round will pin its current contents.')
    commit = input('Full commit to review [' + (saved['revision'] or 'required') + '] (Enter keeps this pin): ').strip() or saved['revision']
    action = choose('Start with this saved setup and commit?', [('s', 'Start frozen round'), ('e', 'Edit lab setup'), ('0', 'Cancel')])
    if action == 'e': setup.configure(school, lab_id); return
    if action == '0': return
    folder = rounds.start(school, lab_id, name, repo, url, commit, saved['scope'], saved['requirementsPath'])
    saved.update(revision=commit, requirementsSha256=current_requirements)
    setup.save(school, lab_id, saved)
    prompt(folder); resume(folder)


def menu(school, lab_id):
    while True:
        print('\nRepository rounds — local preview. Creator owns upstream; auditors propose edits through repo PRs or Gist forks/comments/patches. '
              'Source download is optional and explicit; no remote edits or public submission are performed here.')
        action = choose('Repository rounds', [('n', 'Start engagement / next round'), ('r', 'Resume a saved round'),
                        ('s', 'Lab setup — view / change saved defaults'), ('0', 'Back')])
        if action == '0': return
        try:
            if action == 'n': start_interactive(school, lab_id)
            elif action == 's': setup.configure(school, lab_id)
            else:
                parent = school.root / 'labs' / c.safe_id(lab_id) / '.engagements'
                rows = []
                if parent.exists():
                    for engagement in sorted(parent.iterdir()):
                        if engagement.is_dir() and not engagement.is_symlink(): rows.extend(rounds.round_paths(engagement))
                c.check(len(rows) <= 500, 'Too many rounds for the menu; use the direct command.')
                if not rows: print('No saved repository rounds.'); continue
                selected = choose('Choose round', [(str(i), p.parent.name + ' / ' + p.name) for i, p in enumerate(rows, 1)] + [('0', 'Back')])
                if selected != '0': resume(rows[int(selected) - 1])
        except (c.SchoolError, OSError) as exc: print('Action paused:', str(exc))
        except KeyboardInterrupt: print('\nPaused. Saved rounds remain available.')


def add_parser(actions):
    parser = actions.add_parser('rounds', help='Local repository rounds; creator owns and merges upstream.')
    parser.add_argument('lab_id')
    parser.add_argument('--resume', type=Path, help='Open a saved round under this profile/lab.')


def dispatch(school, args):
    labs.load_manifest(args.lab_id)
    if args.resume:
        path = rounds.local_path(args.resume)
        parent = (school.root / 'labs' / c.safe_id(args.lab_id) / '.engagements').resolve()
        c.check(path.parent.parent == parent, 'Resume a round under this profile and lab.')
        resume(path)
    else: menu(school, args.lab_id)
    return 0
