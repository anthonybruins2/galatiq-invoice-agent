"""Live evaluation entry point. The transport is local and is not a provider call."""
import json
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[1]

def harness():
    import importlib.util
    spec=importlib.util.spec_from_file_location('heldout_eval_live', ROOT/'scripts'/'heldout_eval.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def key_file(tmp_path, names):
    documents=[{'filename':name,'status':'reviewed','expected_disposition':'paid_mock','expected_payment_amount':'125.00','reason':'FROZEN-KEY-MARKER','obligation_id':name} for name in names]
    path=tmp_path/'key.json'
    path.write_text(json.dumps({'key_id':'live-prep','frozen':True,'documents':documents}), encoding='utf-8')
    return path

def test_live_command_defaults_to_no_execution(tmp_path):
    module=harness()
    invoice=tmp_path/'invoices'
    invoice.mkdir()
    (invoice/'a.txt').write_bytes((ROOT/'data'/'fixtures'/'clean.txt').read_bytes())
    key=key_file(tmp_path, ['a.txt'])
    called=[]
    with pytest.raises(SystemExit, match='Live evaluation is disabled'):
        module.main(['evaluate-live','--invoice-dir',str(invoice),'--key',str(key),'--runtime',str(tmp_path/'runtime')])
    with pytest.raises(SystemExit, match='Live evaluation is disabled'):
        module.write_live_evaluation(invoice, key, tmp_path/'runtime', authorize=False, model_factory=lambda trace: called.append(trace))
    assert called==[]
    assert not (tmp_path/'runtime'/'inventory.db').exists()

def test_authorized_live_entry_uses_grok_records_meters_and_keeps_the_key_local(tmp_path, monkeypatch):
    from acme.contracts import Config
    from acme.model import Grok, Offline
    from acme.extraction import offline_extract
    module=harness()
    monkeypatch.setenv('XAI_API_KEY','test-only-not-real')
    invoice=tmp_path/'invoices'
    invoice.mkdir()
    (invoice/'b.txt').write_bytes((ROOT/'data'/'fixtures'/'clean.txt').read_bytes())
    (invoice/'a.txt').write_bytes((ROOT/'data'/'fixtures'/'clean.txt').read_bytes())
    key=key_file(tmp_path, ['a.txt','b.txt'])
    requests=[]
    def transport(body, timeout):
        requests.append(body)
        number=len(requests)
        assert 'FROZEN-KEY-MARKER' not in json.dumps(body)
        assert 'expected_disposition' not in json.dumps(body)
        assert 'test-only-not-real' not in json.dumps(body)
        if number%5==2:
            output=[{'type':'function_call','id':'f1','call_id':f'call-{number}','name':'lookup_inventory','arguments':'{"items":["WidgetA"]}'}]
        elif number%5==3:
            output=[{'type':'message','content':[{'type':'output_text','text':'acknowledged'}]}]
        else:
            payload=json.loads(body['input'][-1]['content'])
            if number%5==1: value=offline_extract(payload['passages']).model_dump()
            elif number%5==4: value=Offline().opinion(payload).model_dump()
            else: value=Offline().critique(payload).model_dump()
            output=[{'type':'message','content':[{'type':'output_text','text':json.dumps(value)}]}]
        return {'id':f'fake-{number}','status':'completed','output':output,'usage':{'input_tokens':11,'output_tokens':4,'total_tokens':15,'cost_in_usd_ticks':10000000}}
    live_cfg=Config(allow_external_evidence=True, invoice_root=str(invoice), runtime_dir=str(tmp_path/'runtime'))
    record=module.write_live_evaluation(invoice, key, tmp_path/'runtime', authorize=True, model_factory=lambda trace: Grok(live_cfg, trace, transport=transport))
    assert record['mode']=='grok_live'
    assert record['config']['allow_external_evidence'] is True
    assert record['processing_order']==['a.txt','b.txt']
    assert [row['mode'] for row in json.loads((tmp_path/'runtime'/'evaluation'/'invoice_results.json').read_text(encoding='utf-8'))]==['grok_live','grok_live']
    assert record['provider']['responses']==10
    assert record['provider']['input_tokens']==110
    assert record['provider']['output_tokens']==40
    assert record['provider']['total_tokens']==150
    assert record['provider']['cost_ticks']==100000000
    assert record['provider']['api_cost_usd']=='0.010000'
    assert record['provider']['measurement']=='complete'
    assert record['provider']['token_price_estimate']=='unavailable'
    assert record['ledger'] and record['metrics']['application_time_ms']['count']==2
    assert (tmp_path/'runtime'/'evaluation'/'summary.md').read_text(encoding='utf-8').startswith('# Evaluation (grok_live, live-evaluation)\n')
    assert 'FROZEN-KEY-MARKER' not in json.dumps(requests)

def test_incomplete_provider_meters_stay_null_and_the_next_document_still_runs(tmp_path, monkeypatch):
    from acme.contracts import Config
    from acme.model import Grok
    module=harness()
    monkeypatch.setenv('XAI_API_KEY','test-only-not-real')
    invoice=tmp_path/'invoices'
    invoice.mkdir()
    (invoice/'a.txt').write_bytes((ROOT/'data'/'fixtures'/'clean.txt').read_bytes())
    (invoice/'b.txt').write_bytes((ROOT/'data'/'fixtures'/'clean.txt').read_bytes())
    key=key_file(tmp_path, ['a.txt','b.txt'])
    def transport(body, timeout):
        if 'a.txt' in json.dumps(body) or len(getattr(transport,'seen',[]))==0:
            transport.seen=getattr(transport,'seen',[])+[1]
            raise TimeoutError('synthetic provider timeout')
        return {'id':'fake','status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'{}'}]}],'usage':{}}
    live_cfg=Config(allow_external_evidence=True, invoice_root=str(invoice), runtime_dir=str(tmp_path/'runtime'))
    record=module.write_live_evaluation(invoice, key, tmp_path/'runtime', authorize=True, label='post-evaluation-corrective', model_factory=lambda trace: Grok(live_cfg, trace, transport=transport))
    results=json.loads((tmp_path/'runtime'/'evaluation'/'invoice_results.json').read_text(encoding='utf-8'))
    assert record['evaluation_label']=='post-evaluation-corrective'
    assert (tmp_path/'runtime'/'evaluation'/'summary.md').read_text(encoding='utf-8').startswith('# Evaluation (grok_live, post-evaluation-corrective)\n')
    assert [row['filename'] for row in results]==['a.txt','b.txt']
    assert results[0]['mode']=='grok_live' and results[0]['status']=='held'
    assert 'offline_mock' not in {row['mode'] for row in results}
    assert record['provider']['input_tokens'] is None
    assert record['provider']['output_tokens'] is None
    assert record['provider']['total_tokens'] is None
    assert record['provider']['cost_ticks'] is None
    assert record['provider']['api_cost_usd'] is None
    assert record['provider']['measurement']=='incomplete'
    assert record['metrics']['application_time_ms']['count']==2
