"""Unsigned Adapter REVIEW preparation and response reconciliation. Never signs or sends."""
import json
import re
import time

from eth_utils import keccak

if __package__:
    from . import school_cli as c, school_labs as labs, school_lab_reports as reports
    from . import school_publication as transport
    from .school_chain import address, identity
else:
    import school as c
    import labs, lab_reports as reports, publication as transport
    from chain import address, identity

SCHEMA = 'school-lab-publication-plan-v1'
GAS_LIMIT = 500000
CONFIRMATIONS = 2


def hash_value(value):
    return isinstance(value, str) and re.fullmatch('0x[0-9a-fA-F]{64}', value) is not None


def resolve_identity(agent, token):
    c.decimal_id(agent); c.decimal_id(token)
    controller = transport.call(transport.COLLECTION, 'ownerOf(uint256)', ['uint256'], [int(token)])[0]
    return {'chainId': 1, 'registry': transport.REGISTRY, 'adapter': transport.ADAPTER,
            'collection': transport.COLLECTION, 'agentId': agent, 'tokenId': token,
            'controller': address(controller)}


def bundle(draft, identities, ubid):
    reports.validate_draft(draft)
    c.check(draft['report']['disclosure'] == 'public-summary-reviewed',
            'Review public disclosure and mark public-summary-reviewed before planning; this is not signing consent.')
    for role in ('grader', 'target'):identity(identities[role])
    author = draft['auditor']; recipient = draft['recipient']
    c.check((identities['grader']['agentId'], identities['grader']['tokenId']) == (author['agentId'], author['tokenId'])
            and (identities['target']['agentId'], identities['target']['tokenId']) ==
            (recipient['erc8004AgentId'], recipient['darkAgentTokenId']), 'Publication identities differ from the report.')
    sender = address(identities['grader']['controller'])
    c.check(sender.lower() != identities['target']['controller'].lower()
            and author['agentId'] != recipient['erc8004AgentId'], 'Self-feedback is not supported.')
    c.check(hash_value(ubid) and int(ubid, 16) != 0, 'Verified target UBID required.')
    text = (draft['text'] + '\nPublication: Ethereum mainnet (chain ID 1) | Adapter REVIEW only\n'
            + 'Sender/controller: ' + sender + '\nIdentity registry: ' + transport.REGISTRY
            + '\nDark Agents collection: ' + transport.COLLECTION + '\nAdapter CA: ' + transport.ADAPTER + '\n')
    c.check(len(text.encode()) <= reports.MAX_REVIEW_BYTES, 'Full public review exceeds the 12,000-byte limit; shorten it.')
    variant = '0x' + keccak(c.canonical({'domain': SCHEMA, 'draftSha256': labs.digest(draft),
                                       'auditor': author, 'submissionSha256': draft['submissionSha256']})).hex()
    tx = {'chainId': 1, 'to': transport.ADAPTER, 'value': 0,
          'data': transport.calldata('attest(uint8,bytes32,bytes32,bytes)',
                    ['uint8', 'bytes32', 'bytes32', 'bytes'],
                    [4, bytes.fromhex(ubid[2:]), bytes.fromhex(variant[2:]), text.encode()])}
    return {'sender': sender, 'ubid': ubid.lower(), 'variant': variant, 'reviewText': text,
            'transaction': tx, 'publicReview': {'rating': None}}


def validate_plan(plan):
    c.check(plan.get('schema') == SCHEMA and plan.get('broadcastEnabled') is False, 'Invalid unsigned lab plan.')
    expected = bundle(plan['draft'], plan['identities'], plan['bundle']['ubid'])
    c.check(expected == plan['bundle'], 'Plan calldata differs from the report, recipient or auditor.')
    tx = plan['transaction']
    c.check(set(tx) == set(expected['transaction']) | {'from', 'type', 'nonce', 'gas', 'maxFeePerGas', 'maxPriorityFeePerGas'}
            and all(tx[k] == v for k, v in expected['transaction'].items())
            and tx['from'] == expected['sender'] and tx['gas'] == GAS_LIMIT and tx['type'] == 2
            and type(tx['nonce']) is int and tx['nonce'] >= 0
            and type(tx['maxFeePerGas']) is int and type(tx['maxPriorityFeePerGas']) is int
            and 0 <= tx['maxPriorityFeePerGas'] <= tx['maxFeePerGas'] <= 100 * 10**9
            and tx['maxFeePerGas'] > 0, 'Unsigned transaction differs from the bounded plan.')
    c.check(type(plan['startBlock']) is int and plan['startBlock'] >= 0
            and hash_value(plan['startBlockHash']) and type(plan['createdAt']) is int
            and plan['expiresAt'] == plan['createdAt'] + 600, 'Invalid plan snapshot or review window.')


def duplicate_check(plan, head):
    start = plan['startBlock']; end = int(head['number'], 16)
    c.check(start <= end and end - start <= 10000, 'Plan history exceeds the bounded duplicate check.')
    b = plan['bundle']
    topics = [transport.ATTEST_EVENT, '0x' + '0' * 24 + b['sender'][2:].lower(),
              '0x' + format(4, '064x'), b['ubid']]
    logs = transport.r.rpc('eth_getLogs', [{'address': transport.ADAPTER, 'fromBlock': hex(start),
                                           'toBlock': hex(end), 'topics': topics}])
    c.check(isinstance(logs, list) and len(logs) <= 1000, 'Publication history is unavailable or too large.')
    for log in logs:
        if log.get('removed'):continue
        _, variant, _ = transport.decode(['bytes32', 'bytes32', 'bytes'], bytes.fromhex(log['data'][2:]))
        c.check('0x' + variant.hex() != b['variant'], 'Matching review already exists; reconcile its transaction, do not submit again.')


def preflight(plan, allow_expired=False):
    validate_plan(plan)
    c.check(allow_expired or time.time() < plan['expiresAt'], 'Plan review window expired; prepare and review a fresh plan.')
    head, ubid = transport.chain_state(plan['identities'])
    c.check(ubid.lower() == plan['bundle']['ubid'], 'Target identity binding changed.')
    c.check(transport.r.rpc('eth_getBlockByNumber', [hex(plan['startBlock']), False])['hash'].lower()
            == plan['startBlockHash'].lower(), 'Planning snapshot is no longer canonical.')
    duplicate_check(plan, head)
    tx = plan['transaction']; sender = tx['from']
    c.check(int(transport.r.rpc('eth_getTransactionCount', [sender, 'latest']), 16) == tx['nonce']
            == int(transport.r.rpc('eth_getTransactionCount', [sender, 'pending']), 16), 'Nonce changed or wallet has a pending transaction.')
    if int(head['baseFeePerGas'], 16) + tx['maxPriorityFeePerGas'] > tx['maxFeePerGas']:
        raise transport.FeeCapExceeded(int(head['baseFeePerGas'], 16) + tx['maxPriorityFeePerGas'], tx['maxFeePerGas'])
    c.check(int(transport.r.rpc('eth_getBalance', [sender, 'pending']), 16) >= tx['gas'] * tx['maxFeePerGas'],
            'Insufficient balance for the maximum gas cost.')
    c.check(transport.r.rpc('eth_call', [transport.wire(tx), head['number']]) == '0x', 'Review simulation returned unexpected data.')
    estimate = int(transport.r.rpc('eth_estimateGas', [transport.wire(tx), head['number']]), 16)
    c.check(0 < estimate <= GAS_LIMIT, 'Review exceeds gas limit; shorten or split the report.')
    return {'status': 'checked-not-approved', 'gasEstimate': estimate,
            'maxCostWei': tx['gas'] * tx['maxFeePerGas'], 'expiresAt': plan['expiresAt']}


def journal_path(folder, plan):
    return c.private_dir(folder / 'publication-responses') / (labs.digest(plan['draft']) + '.json')


def prepare(folder, draft_sha, agent_id, max_fee, tip):
    c.check(isinstance(draft_sha, str) and re.fullmatch('[a-f0-9]{64}', draft_sha), 'Choose the structured draft digest.')
    draft = c.login.read_private(folder / 'feedback-drafts' / (draft_sha + '.json'), 524288)
    c.check(labs.digest(draft) == draft_sha, 'Draft digest differs.')
    reports.validate_draft(draft)
    c.check(draft['schema'] in (reports.SCHEMA, 'dark-school-lab-audit-v3', 'dark-school-lab-audit-v4'),
            'Prepare a fresh feedback draft with the security-guarantee disclaimer before creating a new publication plan.')
    reports.submission(folder, draft['submissionSha256'])
    c.check(draft['auditor']['agentId'] == agent_id, 'Auditor differs from the selected school profile.')
    identities = {'grader': resolve_identity(draft['auditor']['agentId'], draft['auditor']['tokenId']),
                  'target': resolve_identity(draft['recipient']['erc8004AgentId'], draft['recipient']['darkAgentTokenId'])}
    head, ubid = transport.chain_state(identities)
    body = bundle(draft, identities, ubid)
    nonce = int(transport.r.rpc('eth_getTransactionCount', [body['sender'], 'latest']), 16)
    now = int(time.time())
    plan = {'schema': SCHEMA, 'draft': draft, 'identities': identities, 'bundle': body,
            'startBlock': int(head['number'], 16), 'startBlockHash': head['hash'],
            'createdAt': now, 'expiresAt': now + 600, 'broadcastEnabled': False,
            'transaction': dict(body['transaction'], type=2, nonce=nonce, gas=GAS_LIMIT,
                                maxFeePerGas=max_fee, maxPriorityFeePerGas=tip, **{'from': body['sender']})}
    journal = journal_path(folder, plan)
    if journal.exists():
        prior = c.login.read_private(journal, 65536)
        c.check(prior['phase'] == 'rejected-before-submission' and not prior.get('transactionHash'),
                'A response already exists for this report. Reconcile it; no replacement plan is prepared.')
    preflight(plan)
    path = labs.seal(folder, 'publication-plans', plan)
    return path


def read_plan(folder, sha):
    c.check(isinstance(sha, str) and re.fullmatch('[a-f0-9]{64}', sha), 'Choose a saved plan digest.')
    plan = c.login.read_private(folder / 'publication-plans' / (sha + '.json'), 524288)
    c.check(labs.digest(plan) == sha, 'Saved plan digest differs.')
    validate_plan(plan)
    return plan


def response(folder, plan, raw):
    """Normalize only a transaction hash or error category; never persist raw wallet responses."""
    validate_plan(plan)
    c.check(isinstance(raw, dict), 'Use a wallet/RPC response object.')
    h = None; phase = 'submission-unknown'
    if set(raw) == {'transactionHash'}:
        h = raw['transactionHash']
    elif set(raw) <= {'jsonrpc', 'id', 'result', 'error'} and raw.get('jsonrpc') == '2.0':
        c.check(('result' in raw) != ('error' in raw), 'RPC response must have either result or error.')
        if 'result' in raw:h = raw['result']
        else:
            c.check(isinstance(raw['error'], dict) and type(raw['error'].get('code')) is int, 'Invalid RPC error response.')
            if raw['error']['code'] == 4001:phase = 'rejected-before-submission'
    elif raw == {'status': 'timeout'}:
        pass
    else:
        c.check(False, 'Use transactionHash, JSON-RPC result/error, or status timeout; never supply signed transaction bytes.')
    if h is not None:
        c.check(hash_value(h), 'Response must contain a 32-byte transaction hash.')
        h = h.lower(); phase = 'submitted-unverified'
    path = journal_path(folder, plan)
    prior = c.login.read_private(path, 65536) if path.exists() else None
    if prior and prior.get('transactionHash'):
        c.check(h is None or h == prior['transactionHash'], 'Conflicting transaction hash; no automatic replacement.')
        return prior
    if prior and prior['phase'] == 'submission-unknown' and h is None:
        return prior  # A later rejection cannot prove a prior timeout never broadcast.
    value = {'schema': 'school-lab-publication-response-v1', 'planSha256': labs.digest(plan),
             'draftSha256': labs.digest(plan['draft']), 'phase': phase, 'transactionHash': h,
             'adapterScan': 'not-verified', 'automaticRetry': False}
    c.save(path, value)
    return value


def status(folder, plan):
    validate_plan(plan)
    path = journal_path(folder, plan)
    if not path.exists():
        return {'phase': 'prepared-not-submitted', 'adapterScan': 'not-verified', 'automaticRetry': False}
    record = c.login.read_private(path, 65536)
    c.check(record['planSha256'] == labs.digest(plan), 'Response belongs to another plan; use its recorded plan digest.')
    c.check(record['draftSha256'] == labs.digest(plan['draft']), 'Response belongs to another review.')
    h = record.get('transactionHash')
    if not h:return record
    c.check(hash_value(h), 'Invalid saved transaction hash.')
    previous = record['phase']
    # Every check revalidates canonical state. A previous confirmation is not permanent proof.
    record['phase'] = 'verification-unavailable'
    for key in ('attestationId', 'feeComparison', 'confirmations', 'gasPaidWei', 'blockHash'):
        record.pop(key, None)
    c.save(path, record)
    c.check(int(transport.r.rpc('eth_chainId', []), 16) == 1, 'Wrong publication chain.')
    receipt = transport.r.rpc('eth_getTransactionReceipt', [h])
    if receipt is None:
        record['phase'] = 'reorged-or-unavailable' if previous in ('confirmed', 'included', 'reverted', 'reorged-or-unavailable') else 'pending-or-unknown'
        c.save(path, record); return record
    tx = transport.r.rpc('eth_getTransactionByHash', [h]); expected = plan['transaction']
    c.check(tx and tx['hash'].lower() == receipt['transactionHash'].lower() == h,
            'Transaction and receipt hashes differ.')
    for key in ('from', 'to'):
        c.check(tx[key].lower() == receipt[key].lower() == expected[key].lower(), 'Transaction parties differ from the plan.')
    c.check(tx['input'].lower() == expected['data'].lower()
            and all(int(tx[k], 16) == expected[k] for k in ('chainId', 'type', 'nonce', 'value')),
            'Mined transaction content differs from the unsigned plan.')
    c.check(tx['blockHash'].lower() == receipt['blockHash'].lower()
            and int(tx['blockNumber'], 16) == int(receipt['blockNumber'], 16)
            and int(tx['transactionIndex'], 16) == int(receipt['transactionIndex'], 16),
            'Transaction inclusion differs from its receipt.')
    block = transport.r.rpc('eth_getBlockByNumber', [receipt['blockNumber'], False])
    if not block or block['hash'].lower() != receipt['blockHash'].lower():
        record['phase'] = 'reorged-or-unavailable'; c.save(path, record); return record
    confirmations = int(transport.r.rpc('eth_blockNumber', []), 16) - int(receipt['blockNumber'], 16) + 1
    # Delivery is separate from fee-plan compliance. This only reconciles a mined
    # transaction; signing/preflight still enforce the exact approved gas fields.
    fee_keys = ('gas', 'maxFeePerGas', 'maxPriorityFeePerGas')
    mined = {k: int(tx[k], 16) for k in fee_keys}
    used = int(receipt['gasUsed'], 16); price = int(receipt['effectiveGasPrice'], 16)
    c.check(0 < used <= mined['gas'] and 0 <= mined['maxPriorityFeePerGas'] <= mined['maxFeePerGas']
            and mined['maxFeePerGas'] > 0 and 0 <= price <= mined['maxFeePerGas'],
            'Receipt gas or fees are inconsistent with the mined transaction.')
    cost = used * price
    differences = {k: {'planned': expected[k], 'mined': mined[k]}
                   for k in fee_keys if mined[k] != expected[k]}
    record['feeComparison'] = {'status': 'different' if differences else 'matched',
        'differences': differences, 'gasUsed': used, 'effectiveGasPriceWei': price,
        'plannedMaximumCostWei': expected['gas'] * expected['maxFeePerGas'],
        'minedMaximumCostWei': mined['gas'] * mined['maxFeePerGas'],
        'actualCostWithinPlanCeiling': cost <= expected['gas'] * expected['maxFeePerGas']}
    record.update(confirmations=max(0, confirmations), gasPaidWei=cost, blockHash=receipt['blockHash'])
    c.check(int(receipt['status'], 16) in (0, 1), 'Invalid receipt execution status.')
    if confirmations < CONFIRMATIONS:
        record['phase'] = 'included'; c.save(path, record); return record
    if int(receipt['status'], 16) == 0:
        record['phase'] = 'reverted'; c.save(path, record); return record
    proof = transport.verify_event(plan['identities'], plan['bundle'], 'review', receipt)
    record.update(phase='confirmed', attestationId=proof['attestationId'], adapterScan='not-verified')
    c.save(path, record)
    return record


def show_fee_comparison(record):
    fees = record.get('feeComparison', {})
    if fees.get('status') != 'different': return
    print('Mined gas/fee settings differ from the saved plan; the original plan is unchanged.')
    for name, values in fees['differences'].items():
        print(name + ': planned ' + str(values['planned']) + ', mined ' + str(values['mined']))
    print('Actual gas cost (wei):', record['gasPaidWei'], '| within original maximum:',
          fees['actualCostWithinPlanCeiling'])
    print('Delivery verification does not approve these fee changes. No transaction will be resent.')


def add_parser(actions):
    p = actions.add_parser('publish', help='Prepare unsigned REVIEW plans or reconcile responses; never signs/sends.')
    p.add_argument('publication_action', choices=('plan', 'check', 'response', 'status'))
    p.add_argument('lab_id'); p.add_argument('--attempt', default='default')
    p.add_argument('--draft'); p.add_argument('--plan'); p.add_argument('--file')
    p.add_argument('--max-fee-gwei', default='0.5'); p.add_argument('--priority-fee-gwei', default='0.01')


def dispatch(school, folder, args):
    labs.state_at(folder)
    with transport.profile_rpc(school.root):
        if args.publication_action == 'plan':
            c.check(args.draft, 'publish plan requires --draft DIGEST.')
            path = prepare(folder, args.draft, school.config()['agentId'],
                           transport.fees(args.max_fee_gwei), transport.fees(args.priority_fee_gwei))
            plan = read_plan(folder, path.stem)
            print(plan['bundle']['reviewText'])
            print('Unsigned plan:', path, '\nPlan digest:', path.stem,
                  '\nNo approval, signature or broadcast. Owner wallet must review exact text and transaction.')
            return 0
        c.check(args.plan, 'Choose --plan DIGEST.')
        plan = read_plan(folder, args.plan)
        c.check(school.config()['agentId'] == plan['draft']['auditor']['agentId'], 'Plan belongs to another profile.')
        if args.publication_action == 'check':
            path = journal_path(folder, plan)
            if path.exists():
                prior = c.login.read_private(path, 65536)
                c.check(prior['phase'] == 'rejected-before-submission' and not prior.get('transactionHash'),
                        'A response exists; reconcile status instead of checking for another submission.')
            result = preflight(plan)
        elif args.publication_action == 'response':
            c.check(args.file, 'publish response requires --file RESPONSE_JSON.')
            result = response(folder, plan, json.loads(labs.read_file(args.file)))
        else:
            result = status(folder, plan)
        print(json.dumps(result, indent=2))
        show_fee_comparison(result)
        if args.publication_action == 'status' and result['phase'] == 'confirmed':
            if __package__:
                from . import school_lab_documents as documents
            else:
                import lab_documents as documents
            documents.sync(school, folder, plan['draft'], result)
    return 0
