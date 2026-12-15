# AQRE HQ 1.2.5 — director stages and local AI runtime telemetry

Add optional fields to the existing operation record (kind=operation, key=latest) sent by the existing unattended controller to aqre-research-sync. Endpoint revision 5 accepts these fields. Existing records, DPAPI authentication and the other endpoint are unchanged. Do not add a task, process, API provider, remote commands or live trading.

- director_stage: one of collection, ai_review, proposal_validation, quantitative_research, results_review, awaiting_direction, waiting_data, resource_limited, idle, paused, stopped, legacy_limit. Report the actually observed activity; never advance through a predetermined sequence or claim a stage from a plan. HQ otherwise maps existing director statuses. Collection and research can overlap; report primary director activity. Omit unknown stage.
- ai_runtime: exact object with all fields below (null where specified):
```json
{
  "schema_version": 1,
  "provider": "ollama_local",
  "model": "qwen3:14b",
  "observed_at": "<ISO-8601 timestamp>",
  "ollama_status": "reachable",
  "model_status": "loaded",
  "inference_status": "idle",
  "usage_since": null,
  "prompt_tokens_total": null,
  "generated_tokens_total": null
}
```
Example values only, not live data. model is a short Qwen model tag or null. ollama_status is reachable|unreachable|unknown, derived from a bounded local API health check. model_status is loaded|not_loaded|unknown, based on the configured model in Ollama /api/ps. Loaded is not active inference. inference_status is running|idle|error|unknown, based on the actual AQRE inference lifecycle, not model residency or director inference intent. observed_at is the actual observation time, not re-stamped on every upload. HQ treats samples older than 3 minutes as stale.

Track cumulative prompt_eval_count and eval_count from completed local Ollama responses (for streaming, final response), persist atomically across restarts and deduplicate completed calls. Include all measurable calls, including retries and rejected proposals; do not count the same completed response twice. If historical logs do not contain verified counts, start tracking prospectively, set usage_since to actual start, and never extrapolate a lifetime total. Use integer totals 0–1e12, or null when unavailable; usage_since null requires both counters null. Preserve tracked values even while idle. Track AQRE calls only, not unrelated Ollama clients. HQ computes total only when both counts and tracking start are known. Local model provider token charges are $0; electricity/hardware and other expenses are separate. Do not upload prompts, model responses, wallet addresses, raw executions, private paths or secrets.

Use existing synchronization cadence, timeout and silent process constraints. Do not copy new fields into nested summary/daily operation objects; they are accepted only on the top-level operation record. Continue original data streams; do not enable the old scheduled task. Report a sanitized sample and verify actual timestamps/counters on HQ after installing. Reference: https://docs.ollama.com/api/ps and https://docs.ollama.com/api/chat.
