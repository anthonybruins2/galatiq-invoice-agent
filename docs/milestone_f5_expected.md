# Milestone F.5 expected outcomes

These rows were written before the diagnostic change. They do not change a payable decision or replace a live failure with offline mode.

| Check | Expected result |
|---|---|
| HTTP status | A mocked HTTP error keeps its status code, a normalized category, the attempt number, and a sanitized request id when the error actually carries one. |
| Unknown HTTP failure | When no status is available, the category stays unknown. The explanation does not claim a rate limit, a billing block, or an authentication failure. |
| Hold | The invoice stays `held` with `model_failure`. No simulated payment is created. The mode stays `grok_live`. |
| Retry boundary | A permanent or unknown HTTP failure does not start a second provider call. A generic model failure that is not an HTTP transport error still uses the existing single extraction repeat. A confirmed transient HTTP status may use that same one repeat. Review correction and payment are not retried by this path. |
| Stages | A recommendation event is completed. A later failed call is failed, not completed and not described as not reached. An extraction repeat is not labeled as a review correction. |
| Partial usage | Recorded tokens and cost are labeled partial when any model call has no usage. Missing usage is not shown as zero. |
