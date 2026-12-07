"""Rate-limit pacing. The clock is local and no provider request is sent."""
import io, json, random
from pathlib import Path
from urllib.error import HTTPError
from acme.contracts import Config
from acme.model import Grok, Offline, classify_transport_error
from acme.pace import RequestScheduler, parse_retry_after
from acme.workflow import Workflow
from acme.extraction import offline_extract

ROOT=Path(__file__).resolve().parents[1]
CLEAN=ROOT/'data'/'fixtures'/'clean.txt'

class Clock:
    def __init__(self):
        self.now=0.0
        self.sleeps=[]
    def clock(self):
        return self.now
    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now+=seconds

def http(code, retry=None):
    headers={'x-request-id':'req-h7'}
    if retry is not None: headers['Retry-After']=retry
    return HTTPError('https://api.x.ai/v1/responses', code, 'status', headers, io.BytesIO(b''))

def paced(tmp_path, monkeypatch, transport, **updates):
    monkeypatch.setenv('XAI_API_KEY','test-only-not-real')
    root=tmp_path/'invoices'
    root.mkdir()
    clock=Clock()
    cfg=Config(invoice_root=str(root), runtime_dir=str(tmp_path/'runtime'), allow_external_evidence=True, **updates)
    pace=RequestScheduler(cfg, clock=clock.clock, sleep=clock.sleep, rng=random.Random(0))
    workflow=Workflow(cfg, mode='grok')
    workflow.pace=pace
    workflow.model_factory=lambda trace: Grok(cfg, trace, transport=transport, pace=pace, clock=clock.clock)
    return workflow, clock, root

def text_of(iid):
    return CLEAN.read_text(encoding='utf-8').replace('DEMO-001', iid)

def test_retry_after_and_backoff_are_distinct():
    assert parse_retry_after('4', 0)==4
    assert parse_retry_after('601', 0)==601
    assert parse_retry_after('Wed, 01 Jan 2020 00:00:10 GMT', 1_577_836_800)==10
    assert parse_retry_after('Wed, 01 Jan 2020 00:10:01 GMT', 1_577_836_800)==601
    assert parse_retry_after('not-a-delay', 0) is None
    assert parse_retry_after('nan', 0) is None and parse_retry_after('inf', 0) is None
    guided=classify_transport_error(http(429, '4'), now=0)
    assert guided['category']=='rate_limit' and guided['transient'] is True and guided['retry_after_seconds']==4
    plain=classify_transport_error(http(429), now=0)
    assert plain['category']=='rate_limit' and 'retry_after_seconds' not in plain
    billing=classify_transport_error(http(402, '9'), now=0)
    assert billing['category']=='billing' and billing['transient'] is False

def test_retry_after_waits_then_holds_when_the_repeat_is_also_limited(tmp_path, monkeypatch):
    calls={'n':0}
    def transport(body, timeout):
        calls['n']+=1
        raise http(429, '5')
    workflow, clock, root=paced(tmp_path, monkeypatch, transport, rate_limit_backoff_seconds=1)
    path=root/'a.txt'
    path.write_text(text_of('SYN-7101'), encoding='utf-8')
    result=workflow.run(path)
    assert calls['n']==2
    assert clock.sleeps==[5]
    assert result['mode']=='grok_live' and result['status']=='held' and result['payment'] is None
    assert result['rate_limit_wait_ms']==5000
    failure=[event for event in result['trace'] if event.get('event')=='model_failure']
    assert [event.get('wait_source') for event in failure]==['retry_after','retry_after']
    assert 'offline_mock' not in result['mode']

def test_missing_retry_after_uses_bounded_backoff_and_can_recover(tmp_path, monkeypatch):
    calls={'n':0}
    def transport(body, timeout):
        calls['n']+=1
        if calls['n']==1: raise http(429)
        choice=body.get('tool_choice')
        if isinstance(choice, dict):
            return {'id':'lookup','status':'completed','output':[{'type':'function_call','id':'f1','call_id':'call-1','name':'lookup_inventory','arguments':'{"items":["WidgetA"]}'}],'usage':{'input_tokens':2,'output_tokens':1,'total_tokens':3,'cost_in_usd_ticks':1}}
        if choice=='none':
            return {'id':'ack','status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'acknowledged'}]}],'usage':{'input_tokens':2,'output_tokens':1,'total_tokens':3,'cost_in_usd_ticks':1}}
        payload=json.loads(body['input'][-1]['content'])
        if 'passages' in payload: value=offline_extract(payload['passages']).model_dump()
        elif 'opinion' in payload: value=Offline().critique(payload).model_dump()
        else: value=Offline().opinion(payload).model_dump()
        return {'id':'msg','status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(value)}]}],'usage':{'input_tokens':2,'output_tokens':1,'total_tokens':3,'cost_in_usd_ticks':1}}
    workflow, clock, root=paced(tmp_path, monkeypatch, transport, rate_limit_backoff_seconds=1, rate_limit_backoff_cap_seconds=8)
    path=root/'b.txt'
    path.write_text(text_of('SYN-7102'), encoding='utf-8')
    result=workflow.run(path)
    assert result['status']=='paid_mock', result
    assert clock.sleeps and 1<=clock.sleeps[0]<=1.2
    assert any(event.get('event')=='rate_limit_wait' and event.get('scope')=='request' for event in result['trace'])
    attempts=sum(1 for event in result['trace'] if event.get('event')=='provider_transmission_attempted')
    failures=sum(1 for event in result['trace'] if event.get('event')=='model_failure')
    responses=sum(1 for event in result['trace'] if event.get('event')=='provider_response_received')
    assert attempts==failures+responses and failures==1 and responses==5 and result['model_calls']==6

def test_shared_cooldown_delays_the_next_document(tmp_path, monkeypatch):
    seen=[]
    def transport(body, timeout):
        if 'SYN-7103' in json.dumps(body): raise http(429, '4')
        seen.append(1)
        raise http(401)
    workflow, clock, root=paced(tmp_path, monkeypatch, transport)
    (root/'a.txt').write_text(text_of('SYN-7103'), encoding='utf-8')
    (root/'b.txt').write_text(text_of('SYN-7104'), encoding='utf-8')
    first=workflow.run(root/'a.txt')
    second=workflow.run(root/'b.txt')
    assert first['status']=='held' and second['status']=='held'
    assert second['mode']=='grok_live' and second['payment'] is None
    assert clock.sleeps==[4, 4]
    assert seen==[1]
    assert any(event.get('scope')=='batch' for event in second['trace'])

def test_cooldown_beyond_the_deadline_does_not_send_another_request(tmp_path, monkeypatch):
    calls={'n':0}
    def transport(body, timeout):
        calls['n']+=1
        raise http(429, '30')
    workflow, clock, root=paced(tmp_path, monkeypatch, transport, run_deadline_seconds=3)
    path=root/'c.txt'
    path.write_text(text_of('SYN-7105'), encoding='utf-8')
    result=workflow.run(path)
    assert calls['n']==1 and clock.sleeps==[]
    assert result['status']=='held' and result['mode']=='grok_live' and result['payment'] is None
    assert any(event.get('event')=='rate_limit_wait' and event.get('sent') is False for event in result['trace'])

def test_permanent_failure_is_not_retried_or_paced_as_a_rate_limit(tmp_path, monkeypatch):
    calls={'n':0}
    def transport(body, timeout):
        calls['n']+=1
        raise http(401)
    workflow, clock, root=paced(tmp_path, monkeypatch, transport)
    path=root/'d.txt'
    path.write_text(text_of('SYN-7106'), encoding='utf-8')
    result=workflow.run(path)
    assert calls['n']==1 and clock.sleeps==[]
    assert result['status']=='held' and result['provider_failure']['category']=='authentication'
    assert result['mode']=='grok_live'

def test_retry_after_beyond_the_waiting_budget_holds_without_an_earlier_backoff(tmp_path, monkeypatch):
    calls={'n':0}
    def transport(body, timeout):
        calls['n']+=1
        raise http(429, '900')
    workflow, clock, root=paced(tmp_path, monkeypatch, transport, rate_limit_backoff_seconds=1)
    (root/'a.txt').write_text(text_of('SYN-7107'), encoding='utf-8')
    (root/'b.txt').write_text(text_of('SYN-7108'), encoding='utf-8')
    first=workflow.run(root/'a.txt')
    second=workflow.run(root/'b.txt')
    assert calls['n']==1 and clock.sleeps==[]
    assert first['status']=='held' and first['mode']=='grok_live' and first['payment'] is None
    assert second['status']=='held' and second['mode']=='grok_live' and second['payment'] is None
    failure=[event for event in first['trace'] if event.get('event')=='model_failure']
    assert failure[0]['wait_source']=='retry_after' and failure[0]['cooldown_ms']==900000
    assert first['rate_limit_wait_ms']==0 and second['rate_limit_wait_ms']==0
    assert any(event.get('event')=='rate_limit_wait' and event.get('sent') is False and event.get('scope')=='batch' for event in second['trace'])
    assert not any(event.get('event')=='provider_transmission_attempted' for event in second['trace'])
    assert 'offline_mock' not in first['mode'] and 'offline_mock' not in second['mode']

def test_failed_attempts_count_toward_the_request_window():
    clock=Clock()
    cfg=Config(max_requests_per_window=2, request_window_seconds=10, min_request_interval_seconds=0, rate_limit_backoff_seconds=0)
    pace=RequestScheduler(cfg, clock=clock.clock, sleep=clock.sleep, rng=random.Random(0))
    pace.wait_for_turn(100, lambda *args, **kwargs: None)
    pace.note_rate_limit(None)
    pace.wait_for_turn(100, lambda *args, **kwargs: None)
    pace.note_rate_limit(None)
    pace.wait_for_turn(100, lambda *args, **kwargs: None)
    assert clock.sleeps==[10]

def test_request_and_token_windows_wait_for_recorded_usage():
    clock=Clock()
    cfg=Config(max_requests_per_window=2, request_window_seconds=10, max_tokens_per_window=100, token_window_seconds=10, min_request_interval_seconds=0)
    pace=RequestScheduler(cfg, clock=clock.clock, sleep=clock.sleep, rng=random.Random(0))
    events=[]
    def trace(name, **details): events.append((name, details))
    pace.wait_for_turn(100, trace)
    pace.note_success(40)
    pace.wait_for_turn(100, trace)
    pace.note_success(70)
    pace.wait_for_turn(100, trace)
    assert clock.sleeps==[10]
    assert events[-1][0]=='rate_limit_wait'
