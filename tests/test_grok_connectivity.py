"""Mocked grok-4.7 connectivity checks. These tests make no network calls and are not live Grok results."""
import importlib.util
import io
import json
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location('check_grok_connectivity', ROOT / 'scripts' / 'check_grok_connectivity.py')
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)

SECRET = 'xai-test-secret-not-real'
CIPHER = 'opaque-test-ciphertext'


class Clock:
    def __init__(self):
        self.now = 0.0
        self.slept = []
    def __call__(self):
        return self.now
    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError('network request')
    monkeypatch.setattr('urllib.request.urlopen', denied)
    monkeypatch.setattr('urllib.request.OpenerDirector.open', denied)
    monkeypatch.delenv('XAI_API_KEY', raising=False)


def completed(text=None, output=None, response_id='resp', usage=None):
    if output is None:
        output = [{'type': 'message', 'content': [{'type': 'output_text', 'text': text}]}]
    return {
        'http_status': 200,
        'headers': {'x-zero-data-retention': 'false'},
        'json': {'id': response_id, 'status': 'completed', 'output': output, 'usage': usage or {'input_tokens': 10, 'output_tokens': 4, 'total_tokens': 14}},
    }


def models_ok():
    return {'http_status': 200, 'headers': {'X-Zero-Data-Retention': 'false'}, 'json': {'object': 'list', 'data': [{'id': 'grok-4.7', 'aliases': ['grok-4.7-latest']}]}}


def scripted(responses):
    calls = []
    queue = list(responses)
    def send(method, url, body, timeout):
        calls.append({'method': method, 'url': url, 'body': body, 'timeout': timeout})
        if not queue:
            raise AssertionError('extra request')
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item
    return send, calls


def run(send, env=None, allow_live=True):
    clock = Clock()
    report = probe.run_probe(allow_live, env=env if env is not None else {'XAI_API_KEY': SECRET}, transport=send, sleep=clock.sleep, clock=clock)
    return report, clock


def test_valid_structured_output_and_tool_round_trip():
    tool_output = [
        {'type': 'reasoning', 'summary': [], 'encrypted_content': CIPHER},
        {'type': 'function_call', 'call_id': 'call-1', 'name': 'lookup_inventory', 'arguments': '{"items":["WidgetA"]}'},
    ]
    send, calls = scripted([
        models_ok(),
        completed(json.dumps({'probe': 'connectivity', 'item': 'WidgetA'}), response_id='resp-1'),
        completed(output=tool_output, response_id='resp-2'),
        completed(json.dumps({'item': 'WidgetA', 'stock': 15}), response_id='resp-3'),
    ])
    report, clock = run(send)
    assert report['status'] == 'passed'
    assert report['evidence'] == 'mocked_transport'
    assert report['live_provider_verified'] is False
    assert report['final_corroborated'] is True
    assert report['local_lookup'] == [{'item': 'WidgetA', 'stock': 15, 'source': 'synthetic:connectivity'}]
    assert report['response_ids'] == ['resp-1', 'resp-2', 'resp-3']
    assert report['http_request_count'] == 4
    assert report['inference_request_count'] == 3
    assert [item['method'] for item in calls] == ['GET', 'POST', 'POST', 'POST']
    assert all(item['body'] is None or item['body']['store'] is False for item in calls)
    assert all(item['body'] is None or 'previous_response_id' not in item['body'] for item in calls)
    assert calls[3]['body']['input'][-1]['call_id'] == 'call-1'
    assert calls[3]['body']['input'][-3]['encrypted_content'] == CIPHER
    assert '15' not in probe.STRUCTURED_USER and '15' not in probe.TOOL_USER and '15' not in probe.DEVELOPER
    assert SECRET not in json.dumps(report) and CIPHER not in json.dumps(report)
    assert clock.slept == [1.0, 1.0, 1.0]
    assert report['zero_data_retention'] is False
    assert report['estimated_cost_usd'] > 0


def test_malformed_structured_output_stops():
    send, calls = scripted([models_ok(), completed('not-json', response_id='resp-bad')])
    report, _ = run(send)
    assert report['status'] == 'failed'
    assert report['error_class'] == 'schema'
    assert len(calls) == 2
    assert report['local_lookup_executed'] is False
    assert report['usage']['input_tokens'] == 10


def test_invalid_function_name_and_arguments():
    bad_name = completed(output=[{'type': 'function_call', 'call_id': 'call-1', 'name': 'pay_invoice', 'arguments': '{"items":["WidgetA"]}'}])
    bad_args = completed(output=[{'type': 'function_call', 'call_id': 'call-1', 'name': 'lookup_inventory', 'arguments': '{"items":["Other"]}'}])
    for payload, expected in ((bad_name, 'invalid_tool'), (bad_args, 'invalid_tool')):
        send, calls = scripted([models_ok(), completed(json.dumps({'probe': 'connectivity', 'item': 'WidgetA'})), payload])
        report, _ = run(send)
        assert report['error_class'] == expected
        assert report['local_lookup_executed'] is False
        assert len(calls) == 3


def test_missing_call_identifier_does_not_execute():
    payload = completed(output=[{'type': 'function_call', 'name': 'lookup_inventory', 'arguments': '{"items":["WidgetA"]}'}])
    send, calls = scripted([models_ok(), completed(json.dumps({'probe': 'connectivity', 'item': 'WidgetA'})), payload])
    report, _ = run(send)
    assert report['error_class'] == 'call_id'
    assert report['local_lookup_executed'] is False
    assert len(calls) == 3


def test_mismatched_continuation_id_is_rejected():
    with pytest.raises(probe.ProbeFailure) as caught:
        probe.continuation_input([{'role': 'user', 'content': 'x'}], [{'type': 'function_call', 'call_id': 'real'}], 'other', [])
    assert caught.value.code == 'call_id'


def test_final_response_contradicting_local_result():
    tool_output = [{'type': 'function_call', 'call_id': 'call-9', 'name': 'lookup_inventory', 'arguments': '{"items":["WidgetA"]}'}]
    send, calls = scripted([
        models_ok(),
        completed(json.dumps({'probe': 'connectivity', 'item': 'WidgetA'})),
        completed(output=tool_output),
        completed(json.dumps({'item': 'WidgetA', 'stock': 0})),
    ])
    report, _ = run(send)
    assert report['error_class'] == 'result_contradiction'
    assert report['final_corroborated'] is False
    assert report['local_lookup'][0]['stock'] == 15
    assert len(calls) == 4


def test_missing_authorization_flag_does_not_read_key_or_call_transport():
    class Guard(dict):
        def get(self, *args, **kwargs):
            raise AssertionError('key read')
    calls = []
    report = probe.run_probe(False, env=Guard(), transport=lambda *a, **k: calls.append(1))
    assert report['status'] == 'blocked'
    assert report['error_class'] == 'live_not_authorized'
    assert calls == []
    assert probe.main([]) == 2


def test_missing_api_key():
    send, calls = scripted([models_ok()])
    report, _ = run(send, env={})
    assert report['error_class'] == 'api_key_missing'
    assert calls == []


@pytest.mark.parametrize('status,code', [(401, 'authentication'), (402, 'billing'), (403, 'authorization'), (429, 'rate_limit')])
def test_auth_billing_and_rate_limit_stop_without_retry(status, code):
    send, calls = scripted([
        models_ok(),
        completed(json.dumps({'probe': 'connectivity', 'item': 'WidgetA'}), usage={'input_tokens': 8, 'output_tokens': 2, 'total_tokens': 10}),
        {'http_status': status, 'headers': {}, 'json': {'error': SECRET}},
    ])
    report, _ = run(send)
    assert report['error_class'] == code
    assert len(calls) == 3
    assert report['usage']['input_tokens'] == 8
    assert SECRET not in json.dumps(report)


def test_transport_failure_and_secret_redaction():
    send, calls = scripted([models_ok(), URLError(SECRET)])
    report, _ = run(send)
    assert report['error_class'] == 'transport'
    assert len(calls) == 2
    assert SECRET not in json.dumps(report)


def test_live_http_error_does_not_keep_body(monkeypatch):
    body = json.dumps({'error': 'body-secret', 'id': 'resp-e', 'usage': {'input_tokens': 1, 'output_tokens': 1, 'total_tokens': 2}}).encode()
    def explode(self, request, timeout):
        raise HTTPError(probe.MODELS_URL, 401, 'denied', hdrs=None, fp=io.BytesIO(body))
    monkeypatch.setattr(probe, 'build_opener', lambda *a, **k: type('O', (), {'open': explode})())
    report = probe.run_probe(True, env={'XAI_API_KEY': SECRET}, sleep=lambda _seconds: None, clock=lambda: 0.0)
    assert report['error_class'] == 'authentication'
    rendered = json.dumps(report)
    assert 'body-secret' not in rendered
    assert SECRET not in rendered


def test_request_count_limits():
    report = probe.blank_report()
    probe.reserve(report, 'models')
    probe.reserve(report, 'inference')
    probe.reserve(report, 'inference')
    probe.reserve(report, 'inference')
    with pytest.raises(probe.ProbeFailure) as caught:
        probe.reserve(report, 'inference')
    assert caught.value.code == 'request_limit'
    assert report['http_request_count'] == probe.MAX_HTTP_REQUESTS
    assert report['inference_request_count'] == probe.MAX_INFERENCE_REQUESTS


def test_redirect_handler_does_not_follow():
    handler = probe.NoRedirect()
    assert handler.redirect_request(None, None, 302, 'go', {}, 'https://evil.example') is None


def test_main_rejects_secret_argument():
    with pytest.raises(SystemExit):
        probe.main(['--allow-live', '--api-key', SECRET])


def test_rejected_secret_argument_is_not_echoed(capsys):
    with pytest.raises(SystemExit):
        probe.main(['--api-key', SECRET])
    captured = capsys.readouterr()
    assert SECRET not in captured.out
    assert SECRET not in captured.err
    with pytest.raises(SystemExit):
        probe.main(['--allow-live', SECRET])
    captured = capsys.readouterr()
    assert SECRET not in captured.out
    assert SECRET not in captured.err


def test_report_records_matching_call_ids_and_provider_model():
    tool_output = [
        {'type': 'function_call', 'call_id': 'call-7', 'name': 'lookup_inventory', 'arguments': '{"items":["WidgetA"]}'},
    ]
    responses = [
        models_ok(),
        completed(json.dumps({'probe': 'connectivity', 'item': 'WidgetA'}), response_id='resp-a'),
        completed(output=tool_output, response_id='resp-b'),
        completed(json.dumps({'item': 'WidgetA', 'stock': 15}), response_id='resp-c'),
    ]
    for item in responses[1:]:
        item['json']['model'] = 'grok-4.7-2026'
    send, _calls = scripted(responses)
    report, _clock = run(send)
    assert report['status'] == 'passed'
    assert report['requested_model'] == 'grok-4.7'
    assert report['function_call_id'] == 'call-7'
    assert report['continuation_call_id'] == 'call-7'
    assert report['call_ids_match'] is True
    assert [row['provider_model'] for row in report['inference_responses']] == ['grok-4.7-2026'] * 3
    assert all(row['provider_model_verified'] is True for row in report['inference_responses'])
    assert report['usage_accounting'] == 'complete'
    assert report['cost_label'] == 'complete_estimate'


def test_incomplete_inference_keeps_metadata_before_rejection():
    send, calls = scripted([
        models_ok(),
        {
            'http_status': 200,
            'headers': {},
            'json': {
                'id': 'resp-partial',
                'model': 'grok-4.7-returned',
                'status': 'incomplete',
                'usage': {'input_tokens': 12, 'output_tokens': 3, 'total_tokens': 15, 'cost_in_usd_ticks': 99},
                'error': SECRET,
            },
        },
    ])
    report, _clock = run(send)
    assert report['error_class'] == 'schema'
    assert report['response_ids'] == ['resp-partial']
    assert report['usage']['input_tokens'] == 12
    assert report['provider_cost'] == [{'cost_in_usd_ticks': 99}]
    assert report['provider_cost_in_usd_ticks'] == 99
    assert report['inference_responses'][0]['provider_model'] == 'grok-4.7-returned'
    assert report['inference_responses'][0]['status'] == 'incomplete'
    assert report['requested_model'] == 'grok-4.7'
    assert SECRET not in json.dumps(report)
    assert len(calls) == 2


def test_missing_usage_does_not_become_zero_dollar_estimate():
    send, _calls = scripted([
        models_ok(),
        {'http_status': 200, 'headers': {}, 'json': {'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': 'not-json'}]}]}},
    ])
    report, _clock = run(send)
    assert report['usage_accounting'] == 'unavailable'
    assert report['estimated_cost_usd'] is None
    assert report['cost_label'] == 'unavailable'
    assert report['inference_responses'][0]['response_id_verified'] is False
    assert report['inference_responses'][0]['provider_model_verified'] is False


def test_partial_usage_is_labeled_and_raw_cost_is_kept():
    send, _calls = scripted([
        models_ok(),
        completed(json.dumps({'probe': 'connectivity', 'item': 'WidgetA'}), usage={'input_tokens': 5, 'output_tokens': 1, 'total_tokens': 6, 'cost_in_usd_ticks': 40}),
        {'http_status': 200, 'headers': {}, 'json': {'id': 'resp-gap', 'status': 'incomplete', 'usage': {'cost_in_usd_ticks': 7}}},
    ])
    report, _clock = run(send)
    assert report['usage_accounting'] == 'partial'
    assert report['cost_label'] == 'partial_estimate'
    assert report['estimated_cost_usd'] is not None
    assert report['provider_cost'] == [{'cost_in_usd_ticks': 40}, {'cost_in_usd_ticks': 7}]
    assert report['provider_cost_in_usd_ticks'] == 47
    assert report['inference_responses'][1]['usage_verified'] is False
    assert report['inference_responses'][1]['response_id'] == 'resp-gap'
