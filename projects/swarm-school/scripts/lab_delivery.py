"""Owner-terminal delivery of one exact lab REVIEW, with durable no-retry receipts."""
import json
import os
import sys
from decimal import Decimal
from eth_utils import to_checksum_address

if __package__:
    from . import school_cli as c, school_labs as labs, school_lab_publication as publication, school_lab_artifacts as artifacts
else:
    import school as c
    import labs, lab_publication as publication, lab_artifacts as artifacts


def publish(folder, plan, unlock, alive=lambda: None):
    """Called only by the foreground owner signer, under its shared controller lock."""
    c.check(sys.stdin.isatty() and sys.stdout.isatty(), 'Lab publication requires the owner terminal.')
    publication.validate_plan(plan)
    journal = publication.journal_path(folder, plan)
    prior = None
    if journal.exists():
        prior = journal.read_bytes()
        record = json.loads(prior)
        c.check(record['phase'] == 'rejected-before-submission' and not record.get('transactionHash'),
                'A submission response exists. Check delivery status; no automatic resend.')
    publication.preflight(plan)
    tx = plan['transaction']
    print('\nCREATOR REVIEW — Ethereum mainnet\n' + plan['bundle']['reviewText'])
    print('Sender:', tx['from'], '| Adapter:', tx['to'], '| ETH transferred:', tx['value'])
    print('Nonce:', tx['nonce'], '| gas limit:', tx['gas'], '| maximum fee:', tx['maxFeePerGas'],
          'wei/gas | priority fee:', tx['maxPriorityFeePerGas'], 'wei/gas')
    print('Maximum gas cost:', Decimal(tx['gas'] * tx['maxFeePerGas']) / 10**18, 'ETH')
    print('This sends one Adapter REVIEW. The exact report and transaction are bound to this plan.')
    print('Approving this review also makes the same text publicly downloadable as Markdown through the school API after confirmation.')
    if plan['draft'].get('evidenceBundle'): artifacts.preview(folder, plan['draft'])
    else: print('This older draft does not include a public evidence bundle.')
    phrase = 'PUBLISH LAB ' + labs.digest(plan)[:12]
    c.check(input('Type ' + phrase + ' to approve, or Enter to cancel: ').strip() == phrase,
            'Lab publication cancelled. Report saved; nothing signed or sent.')
    alive()
    account = unlock(tx['from'])
    try:
        c.check(account.address.lower() == tx['from'].lower(), 'Wallet differs from the review author.')
        alive(); publication.preflight(plan)
        artifacts.load(folder, plan['draft'])
        signing = dict(tx); signing.pop('from'); signing['to'] = to_checksum_address(signing['to'])
        signed = account.sign_transaction(signing)
        transaction_hash = '0x' + bytes(signed.hash).hex()
        record = {'schema': 'school-lab-publication-response-v1', 'planSha256': labs.digest(plan),
                  'draftSha256': labs.digest(plan['draft']), 'phase': 'submission-unknown',
                  'transactionHash': transaction_hash, 'adapterScan': 'not-verified', 'automaticRetry': False}
        # Reserve and fsync before the sole broadcast. An uncertain send is never retried.
        if prior is not None:
            c.check(journal.read_bytes() == prior, 'Wallet response changed; reconcile before sending.')
            labs.seal(folder, 'response-history', json.loads(prior))
            c.save(journal, record)
        else:
            with os.fdopen(os.open(journal, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'wb') as stream:
                stream.write(c.canonical(record)); stream.flush(); os.fsync(stream.fileno())
            fd = os.open(journal.parent, os.O_RDONLY)
            try: os.fsync(fd)
            finally: os.close(fd)
        result = publication.transport.r.rpc('eth_sendRawTransaction', ['0x' + bytes(signed.raw_transaction).hex()])
        c.check(isinstance(result, str) and result.lower() == transaction_hash.lower(),
                'Unexpected wallet response. Check the saved transaction; do not resend.')
        record['phase'] = 'submitted-unverified'; c.save(journal, record)
        print('Submitted: https://etherscan.io/tx/' + transaction_hash)
    finally:
        account = None
        signed = None
