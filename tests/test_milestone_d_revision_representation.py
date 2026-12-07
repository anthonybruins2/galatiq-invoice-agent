"""Independent revision-version regression. Synthetic local data, no network."""
import json
import sqlite3
import pytest
from acme import ledger
from acme.contracts import Config
from acme.evidence import EvidenceStore
from acme.workflow import Workflow


@pytest.mark.parametrize('revoke_prior', [True, False], ids=['stale_prior_blocks_alternate', 'eligible_prior_allows_alternate'])
def test_revision_authorization_follows_active_financial_version(tmp_path, monkeypatch, revoke_prior):
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    def deny(*args, **kwargs):
        pytest.fail('Unexpected network request')
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)
    root = tmp_path / 'invoices'
    root.mkdir()
    runtime = tmp_path / 'runtime'
    cfg = Config(invoice_root=str(root), runtime_dir=str(runtime))
    def write(name, qty):
        path = root / name
        path.write_text(f'Invoice ID: REV-ALT\nVendor: Test Supplier\nAmount: 125.00\nDue Date: 2027-01-15\nWidgetA x {qty}\n', encoding='utf-8')
        return path
    def run(path):
        return Workflow(cfg).run(path)
    def count():
        with sqlite3.connect(runtime / 'inventory.db') as db:
            return db.execute('SELECT count(*) FROM payments').fetchone()[0]
    first = run(write('original.txt', 20))
    revised = write('revised.txt', 16)
    proposed = run(revised)
    assert first['status'] == 'rejected' and proposed['status'] == 'held'
    with sqlite3.connect(runtime / 'inventory.db') as db:
        store = EvidenceStore(db, root, runtime, cfg)
        ledger.authorize_revision(db, store, first['source_id'], proposed['source_id'], 'Correct ordered quantity')
    activated = run(revised)
    assert activated['status'] == 'rejected' and count() == 0
    assert activated['identity']['version'] == 2
    with sqlite3.connect(runtime / 'inventory.db') as db:
        store = EvidenceStore(db, root, runtime, cfg)
        if revoke_prior:
            store.revoke(first['source_id'])
        db.execute("UPDATE inventory SET stock=20 WHERE item='WidgetA'")
    if revoke_prior:
        assert run(revised)['status'] == 'held' and count() == 0
    alternate = root / 'alternate.json'
    alternate.write_text(json.dumps({'invoice_id': 'REV-ALT', 'vendor': 'Test Supplier', 'amount': '125.00', 'due_date': '2027-01-15', 'items': [{'item': 'WidgetA', 'quantity': 16}]}), encoding='utf-8')
    result = run(alternate)
    if revoke_prior:
        assert result['status'] == 'held' and count() == 0, result
    else:
        assert result['status'] == 'paid_mock' and count() == 1, result
        assert run(revised)['status'] == 'duplicate' and count() == 1
