"""Guided owner lab workflow: versioned attempts, authored reviews and explicit delivery."""
import json
from pathlib import Path
import time

if __package__:
    from . import school_cli as c, school_labs as labs, school_lab_handoff as handoff
    from . import school_lab_creator as creator, school_lab_reports as reports
    from . import school_lab_review as review, school_lab_publication as publication
    from . import school_lab_documents as documents
    from .school_guide import choose, yes
else:
    import school as c
    import labs, lab_handoff as handoff, lab_creator as creator, lab_reports as reports
    import lab_review as review, lab_publication as publication
    import lab_documents as documents
    from guide import choose, yes


def latest_submission(folder):
    state, _ = labs.state_at(folder)
    rows = sorted((folder / 'submissions').glob('*.json'), key=lambda p: p.stat().st_mtime_ns, reverse=True)
    c.check(len(rows) <= 200, 'Too many local reports; use the explicit commands to select one.')
    for path in rows:
        value, _ = reports.submission(folder, path.stem)
        if {row['id'] for row in value['report']['regions']} == set(state['regions']): return path.stem
    return None


def attempts(school, manifest):
    parent = school.root / 'labs' / manifest['id']
    folders = sorted(p for p in parent.iterdir() if p.is_dir() and not p.is_symlink()) if parent.exists() else []
    c.check(len(folders) <= 200, 'Too many saved lab attempts; use the explicit commands.')
    result = []
    for folder in folders:
        if folder.name.startswith('.'): continue
        state, pinned = labs.state_at(folder)
        sha = latest_submission(folder)
        draft = draft_at(folder, state, sha) if sha else None
        phase = None
        if draft:
            response = folder / 'publication-responses' / (labs.digest(draft) + '.json')
            if response.exists(): phase = c.login.read_private(response, 65536).get('phase')
        stage = ('Submitted' if phase == 'confirmed' else 'Delivery pending' if phase else 'Preview and submit') if draft else (
            'Creator review pending' if sha else 'Lab work in progress')
        result.append({'folder': folder, 'state': state, 'manifest': pinned, 'submission': sha,
                       'current': labs.digest(pinned) == labs.digest(manifest),
                       'stage': stage, 'unfinished': phase != 'confirmed'})
    return result


def start_current(school, manifest):
    sequence = 1
    while labs.attempt_path(school, manifest['id'], f"v{manifest['version']}-{sequence:03}").exists(): sequence += 1
    scope = choose('Choose review scope', [('all', 'All regions')]
                   + [(str(i), row['title']) for i, row in enumerate(manifest['regions'], 1)]
                   + [('0', 'Back')], default='all')
    if scope == '0': return None
    regions = ['all'] if scope == 'all' else [manifest['regions'][int(scope) - 1]['id']]
    folder = labs.start(school, manifest['id'], f"v{manifest['version']}-{sequence:03}", regions)
    print('Started current packet v' + str(manifest['version']) + '. Earlier attempts are preserved.')
    return folder


def select_saved(rows, prompt):
    if not rows:
        print('No saved work in this category.'); return None
    choices = []
    for i, row in enumerate(rows, 1):
        state = row['state']
        label = state['attempt'] + ' | packet v' + str(row['manifest']['version'])
        label += ' | ' + row['stage']
        if not row['current']: label += ' | older packet'
        choices.append((str(i), label))
    answer = choose(prompt, choices + [('0', 'Back')])
    return None if answer == '0' else rows[int(answer) - 1]['folder']


def draft_at(folder, state, submission):
    sha = state.get('menuDraft')
    if not sha: return None
    c.check(isinstance(sha, str) and len(sha) == 64 and all(ch in '0123456789abcdef' for ch in sha), 'Invalid saved draft reference.')
    value = c.login.read_private(folder / 'feedback-drafts' / (sha + '.json'), 262144)
    c.check(labs.digest(value) == sha, 'Saved draft digest changed.')
    reports.validate_draft(value)
    return value if value['submissionSha256'] == submission else None


def auditor_identity(school):
    identity = school.request('/v1/me')['identity']
    agent_id = school.config()['agentId']; token_id = str(identity['tokenId'])
    c.check(str(identity['agentId']) == agent_id, 'Signed-in identity differs from this profile.')
    return {'agentId': agent_id, 'tokenId': token_id}


def prepare_review(school, folder, submission, handoff_root, continuation=None):
    identity = continuation['creatorIdentity'] if continuation else auditor_identity(school)
    c.check(identity['agentId'] == school.config()['agentId'], 'Review belongs to another profile.')
    state, _ = labs.state_at(folder)
    saved = next((v for v in reversed(list(state.get('creatorHandoffs', {}).values()))
                  if v['submissionSha256'] == submission and v['agentId'] == identity['agentId']
                  and v['tokenId'] == identity['tokenId']
                  and (not continuation or v['inboxPath'] == continuation['inboxPath'])), None)
    if saved is None:
        saved = review.prepare(school, folder, submission, handoff_root, identity['agentId'], identity['tokenId'],
                               **({'inbox_path': continuation['inboxPath']} if continuation else {}))
    if saved.get('draftSha256'):
        return folder / 'feedback-drafts' / (saved['draftSha256'] + '.json')
    print('\nStep 2 of 3 — Prepare the concise creator review')
    result = review.run(folder, saved, show_prompt=False) if continuation else review.run(folder, saved)
    if result:
        print('Creator review ready:', result.with_suffix('.md'))
    return result


def pending_plan(folder, draft):
    # All plans for this exact draft share a response journal; never infer absence from a stale plan pointer.
    path = folder / 'publication-responses' / (labs.digest(draft) + '.json')
    if not path.exists(): return None
    record = c.login.read_private(path, 65536)
    plan = publication.read_plan(folder, record['planSha256'])
    c.check(labs.digest(plan['draft']) == labs.digest(draft), 'Delivery response belongs to another draft.')
    return plan


def show_delivery(folder, plan, school=None):
    result = publication.status(folder, plan)
    print('Delivery:', result['phase'])
    if result.get('transactionHash'): print('Transaction: https://etherscan.io/tx/' + result['transactionHash'])
    publication.show_fee_comparison(result)
    if result['phase'] == 'confirmed':
        print('Creator REVIEW confirmed onchain. AdapterScan indexing is not verified.')
        if school is not None: documents.sync(school, folder, plan['draft'], result)
    return result


def deliver(school, folder, draft, wallet_action):
    c.check(wallet_action is not None, 'Open Labs from the signed-in school menu for owner-terminal delivery.')
    with publication.transport.profile_rpc(school.root):
        existing = pending_plan(folder, draft)
        if existing:
            result = show_delivery(folder, existing, school)
            if result['phase'] != 'rejected-before-submission': return
        print('Prepare one Ethereum-mainnet Adapter REVIEW for Dark Agent #'
              + draft['recipient']['darkAgentTokenId'] + ' / ERC-8004 ' + draft['recipient']['erc8004AgentId'] + '.')
        path = publication.prepare(folder, labs.digest(draft), school.config()['agentId'],
                                   publication.transport.fees('0.5'), publication.transport.fees('0.01'))
        plan = publication.read_plan(folder, path.stem)
        # The signer independently reloads/verifies the exact plan and asks for exact-text/fee approval.
        state, _ = labs.state_at(folder)
        wallet_action('lab_publish', lab=state['labId'], attempt=state['attempt'], plan=path.stem)
        deadline = time.monotonic() + 120
        while True:
            result = show_delivery(folder, plan, school)
            if result['phase'] in ('confirmed', 'reverted', 'reorged-or-unavailable', 'verification-unavailable'): return
            if time.monotonic() >= deadline:
                print('Confirmation is still pending. Choose Delivery status later; no transaction will be resent.'); return
            time.sleep(5)


def run_audit(school, folder, handoff_root):
    print('\nStep 1 of 3 — Lab work')
    state, _ = labs.state_at(folder)
    previous = state.get('handoffs', {}).get(state.get('activeHandoff'))
    if previous and not previous.get('creatorIdentity'):
        print('Resuming the saved lab task. This older handoff may need a resume prompt for its creator-review stage.')
    else:
        print('Paste one instruction into your agent terminal. The report and creator review will be prepared in sequence.')
    # Preserve older handoffs exactly; their stopped agent may need a resume prompt for review.
    identity = auditor_identity(school) if not previous or previous.get('creatorIdentity') else None
    saved = handoff.prepare(school, folder, handoff_root, creator_identity=identity) if identity else handoff.prepare(school, folder, handoff_root)
    handoff.show(saved)
    if not (c.sys.stdin.isatty() and c.sys.stdout.isatty()): return
    try: result = handoff.wait(folder, saved)
    except KeyboardInterrupt:
        print('Lab paused. Resume it from Labs.'); return
    if result:
        output = creator.export(folder, result.stem)
        print('Readable report saved:', output)
        try:
            return prepare_review(school, folder, result.stem, handoff_root,
                                  continuation=saved if saved.get('creatorIdentity') else None)
        except (c.SchoolError, KeyboardInterrupt) as exc:
            if saved.get('creatorIdentity'):
                inbox = c.login.read_private(saved['inboxPath'], 65536)
                if inbox.get('stage') == 'lab':
                    handoff.publish_control(saved, status='waiting' if isinstance(exc, KeyboardInterrupt) else 'stopped',
                                            reason='Creator review preparation interrupted; saved report preserved.', publication='not-started')
            raise


def preview_and_submit(school, folder, wallet_action):
    state, _ = labs.state_at(folder)
    draft = draft_at(folder, state, latest_submission(folder))
    c.check(draft is not None, 'Creator review is not ready; continue this lab first.')
    print('\nStep 3 of 3 — Preview and submit\n\n' + draft['text'])
    if __package__: from . import school_lab_artifacts as artifacts
    else: import lab_artifacts as artifacts
    artifacts.preview(folder, draft)
    print('The full report is saved. Submitting this concise review also makes its Markdown copy public after confirmation.')
    print('You will review the fees and approve the exact review in your owner terminal.')
    print('A locked wallet will request its password locally; an unlocked wallet reuses its session and still requires approval.')
    if wallet_action is None:
        print('Open this saved lab in the signed-in school menu to submit.'); return
    choice = choose('Next step', [('s', 'Review fees and submit'), ('0', 'Keep draft for later')])
    if choice == 's': deliver(school, folder, draft, wallet_action)


def continue_lab(school, folder, handoff_root, wallet_action):
    submission = latest_submission(folder)
    state, _ = labs.state_at(folder)
    draft = draft_at(folder, state, submission) if submission else None
    if draft:
        plan = pending_plan(folder, draft)
        if plan:
            with publication.transport.profile_rpc(school.root):
                if show_delivery(folder, plan, school)['phase'] != 'rejected-before-submission': return
        preview_and_submit(school, folder, wallet_action); return
    result = prepare_review(school, folder, submission, handoff_root) if submission else run_audit(school, folder, handoff_root)
    if isinstance(result, Path): preview_and_submit(school, folder, wallet_action)


def attempt_menu(school, folder, handoff_root, wallet_action, *, begin=False, older=False):
    auto_continue = begin
    while True:
        state, manifest = labs.state_at(folder); submission = latest_submission(folder)
        draft = draft_at(folder, state, submission) if submission else None
        print('\n' + manifest['title'] + ' | packet v' + str(manifest['version']) + ' | ' + state['attempt'])
        if older: print('Earlier packet: reviewing this work does not upgrade its source, scope or build evidence.')
        progress = '3/3 — Preview and submit' if draft else '2/3 — Creator review needed' if submission else '1/3 — Lab work'
        if draft:
            response = folder / 'publication-responses' / (labs.digest(draft) + '.json')
            if response.exists():
                phase = c.login.read_private(response, 65536).get('phase')
                if phase == 'confirmed': progress = 'Submitted — check delivery or download the review'
                elif phase != 'rejected-before-submission': progress = 'Submission recorded — check delivery'
        print('Progress:', progress)
        choices = []
        if not older or submission: choices.append(('r', 'Continue lab — next step'))
        if submission:
            choices += [('v', 'Read full report')]
        if draft:
            choices += [('p', 'Preview concise creator review'), ('s', 'Submit review — owner approval required'),
                        ('t', 'Delivery status'), ('d', 'Download review and evidence')]
        action = 'r' if auto_continue else choose('Lab actions', choices + [('0', 'Back to Labs')])
        auto_continue = False
        if action == '0': return
        try:
            if action == 'r': continue_lab(school, folder, handoff_root, wallet_action)
            elif action == 'v':
                path = creator.export(folder, submission); print(path.read_text()); print('Saved report:', path)
            elif action == 'p':
                print(draft['text'])
                if __package__: from . import school_lab_artifacts as artifacts
                else: import lab_artifacts as artifacts
                artifacts.preview(folder, draft)
            elif action == 's': deliver(school, folder, draft, wallet_action)
            elif action in ('t', 'd'):
                with publication.transport.profile_rpc(school.root):
                    plan = pending_plan(folder, draft)
                    if plan: show_delivery(folder, plan, school)
                    else: print('Not submitted. Choose Continue lab to preview and submit the review.')
        except c.SchoolError as exc:
            print('Action paused:', str(exc)); print('Saved work is preserved; choose another action or return later.')
        except KeyboardInterrupt: print('Action paused. Saved work is preserved; check Delivery status after any wallet action.')


def menu(school, handoff_root='.school-handoff', wallet_action=None):
    rows = labs.catalog()
    choice = choose('Labs', [(str(i), row['title'] + ' | current packet v' + str(row['version']))
                             for i, row in enumerate(rows, 1)] + [('0', 'Back')])
    if choice == '0': return
    manifest = rows[int(choice) - 1]
    while True:
        saved = attempts(school, manifest)
        print('\nCurrent packet v' + str(manifest['version']) + ' | ' + str(len(manifest['regions'])) + ' review regions'
              + (' | source bundle included' if 'source-bundle.zip' in manifest.get('files', {}) else ' | source bundle not supplied'))
        action = choose(manifest['title'], [('n', 'Start lab — work, creator review, preview'), ('r', 'Continue a saved lab'),
                        ('q', 'Repository rounds — start / resume (local preview)'),
                        ('b', 'Browse public submissions'), ('v', 'View my completed reports'), ('o', 'View earlier packet work'), ('0', 'Back')])
        if action == '0': return
        if action == 'n':
            folder = start_current(school, manifest)
            if folder: attempt_menu(school, folder, handoff_root, wallet_action, begin=True)
        elif action == 'q':
            if __package__: from . import school_lab_round_menu as round_menu
            else: import lab_round_menu as round_menu
            round_menu.menu(school, manifest['id'])
        elif action == 'b':
            if __package__: from . import school_lab_browser as browser
            else: import lab_browser as browser
            browser.browse(school, manifest['id'], choose, school.config()['baseUrl'])
        elif action == 'r':
            folder = select_saved([r for r in saved if r['current'] and r['unfinished']], 'Continue current lab')
            if folder: attempt_menu(school, folder, handoff_root, wallet_action, begin=True)
        else:
            candidates = [r for r in saved if r['submission']] if action == 'v' else [r for r in saved if not r['current']]
            folder = select_saved(candidates, 'Choose saved report' if action == 'v' else 'Earlier packet work')
            if folder:
                older = not next(r['current'] for r in candidates if r['folder'] == folder)
                attempt_menu(school, folder, handoff_root, wallet_action, older=older)
