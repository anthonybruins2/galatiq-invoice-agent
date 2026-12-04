# Grok connectivity probe

This probe checks whether the configured xAI account can run the API operations the invoice agent needs. It is not the invoice workflow, and a mocked test result is not a live Grok result.

Checked against xAI docs on 4 December 2026:

- `GET https://api.x.ai/v1/models`
- `POST https://api.x.ai/v1/responses`
- Model `grok-4.7`
- Published rates below 200k prompt tokens: $2 per 1M input tokens and $6 per 1M output tokens. At or above 200k those rates double for the whole request.
- `store: false` with `include: ["reasoning.encrypted_content"]` for stateless continuation. `previous_response_id` is not used, because a stored id from `store: false` returns 404.
- `store: false` does not by itself turn off the provider's default 30-day encrypted audit retention. The script records `x-zero-data-retention` only when the response header is `true` or `false`.

## What the live script sends

Nothing is sent unless the process is started with `--allow-live` and `XAI_API_KEY` is already in that process environment. The key is not accepted as a command-line argument.

The script then makes at most four HTTPS calls, with at least one second between request starts, and it does not retry:

1. `GET /v1/models` to see whether `grok-4.7` is visible to the key. This is the one model-availability request.
2. `POST /v1/responses` with a tiny synthetic prompt and a strict JSON schema. The prompt does not contain a stock quantity.
3. `POST /v1/responses` forcing one `lookup_inventory` call for `WidgetA`.
4. `POST /v1/responses` continuing that same response output, unchanged, plus `function_call_output` using the model's call id. The Python process fills that output only after it validates the call and runs the local synthetic lookup.

The local lookup returns a fixed synthetic row, WidgetA with 15 units. It does not open the invoice database or any invoice file. The final JSON is accepted only when its item and stock equal that local row. A failed call stops the sequence. Usage already collected is still reported.

Each inference body uses `store: false`, `reasoning.effort: low`, and `max_output_tokens: 200`. Encrypted reasoning is forwarded on the tool continuation and is not written into the printed report.

## Cost assumption

The models list is not a token-billed inference call. Three inference calls, if each used about 800 input tokens and 150 output tokens, would be about $0.0075 at the published short-context rates:

- Input: 2,400 / 1,000,000 x $2 = $0.0048
- Output: 450 / 1,000,000 x $6 = $0.0027

Reasoning tokens can add to the billed output. This figure is an illustration, not a spending cap, and it is not the measured run below. The script prints an estimate only from token counts the provider actually returned. That estimate is labeled `complete_estimate` or `partial_estimate`. If no token counts were returned, the estimate is omitted rather than shown as zero dollars. Raw provider cost fields are copied through when they are numeric. The script does not convert those ticks into dollars. When ticks are present, prefer the provider-reported cost and keep the token estimate as a separately labeled metric.

The account limits supplied for this key are 1 request per second, 20 requests per minute, and 100,000 tokens per minute. Four paced requests stay inside those limits unless the provider spends far more tokens than this probe asks for.

## Manual live run

Use a separate PowerShell window. Do not paste the key into chat.

```powershell
Set-Location <project-directory>
$secret = Read-Host 'xAI API key' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try { $env:XAI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
.\.venv\Scripts\python.exe scripts\check_grok_connectivity.py --allow-live
Remove-Item Env:XAI_API_KEY
```

Exit 0 means the provider responses passed every check. Exit 2 means the run was blocked or a check failed. The printed JSON is the evidence. A pytest run does not produce that evidence.

## Offline check

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_grok_connectivity.py
```

Those tests inject responses and do not open a socket. They are not the live evidence below.

## Operator live execution, 4 December 2026

The operator ran the reviewed script from a separate PowerShell session. No original assessment documents were sent. The publication record is `docs/evidence/milestone_a1_live_summary.json`. That file summarizes the operator-supplied result. It is not a raw API response, and it omits credentials, account identifiers, personal filesystem paths, and provider response identifiers.

| Check | Result |
|---|---|
| Mode | `grok_live` |
| Evidence | `provider_response` |
| Live provider verified | true |
| Status | passed |
| Exit code | 0 |
| Requested model | `grok-4.7` |
| Provider-returned model | `grok-4.7` on all three inference responses |
| Model availability | confirmed |
| HTTP requests | 4 of 4 |
| Inference requests | 3 of 3, each HTTP 200 and completed |
| Structured output | passed |
| Local function execution | passed |
| Continuation call identifiers | matched |
| Synthetic inventory | WidgetA, 15 units, from the local lookup |
| Final corroboration | true |
| Usage accounting | complete |
| `x-zero-data-retention` | false |

A false retention header means this run did not have zero data retention. `store: false` still does not turn off the provider's default encrypted audit retention.

HTTP latency for this run:

| Request | Latency |
|---|---|
| Model availability | 245.16 ms |
| Structured output | 1271.02 ms |
| Function request | 935.80 ms |
| Function continuation | 1094.87 ms |
| Combined HTTP | 3546.85 ms |

Combined HTTP latency adds those four request times. It excludes request pacing and other local processing, so it is not measured end-to-end execution time.

Token usage was complete: 4246 input tokens, 154 output tokens, and 4400 total tokens. The token-based estimate from those counts is $0.009416 and is labeled `complete_estimate`. The provider reported 42320000 cost ticks. Official conversion, documented at https://docs.grok.com/developers/cost-tracking, is one USD per 10,000,000,000 ticks, so those ticks are $0.004232. That provider-reported cost is approximately 55.06 percent below the token-based estimate. Prefer the provider-reported cost when ticks are available. Neither number is a verified hard spending cap.

## Remaining limitations

- This checkpoint does not run invoice ingestion, approval, the verifier, or mock payment. Passing it does not live-verify the invoice workflow. Milestone E remains outstanding.
- Zero data retention was not in effect. No retention setting was changed.
- No hard monetary spending cap was verified.
- A transport failure can still leave usage unknown for an attempted request. That accounting gap stays in the accepted script and is deferred to later runtime integration.
- A mocked pytest result remains separate from this provider evidence.
