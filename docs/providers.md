# Provider adapters

Local production needs Python 3.11+, FFmpeg and FFprobe. It does not require an account. To substitute a model, point the environment variable `STUDIO_PROVIDER_REGISTRY` at an operator-owned JSON file outside untrusted project inputs. Providers are trusted local programs running with the operator's OS permissions. Each receives a JSON request on stdin and must emit exactly one JSON result on stdout. The scheduler supplies the stage, configuration, previous stage results, project directory, and a fresh absolute output directory. Return all file references relative to the project. Inspect the local stage's result.json in the demonstration for its expected shape.

## Chat-completions script adapter

The included `adapters/chat_script.py` targets endpoints that accept chat completions with JSON object responses. Set `STUDIO_CHAT_URL` to the full endpoint, `STUDIO_CHAT_MODEL` to the installed or hosted model identifier and `STUDIO_CHAT_KEY` to its API key when needed. Enable it only for projects authorized to transmit the brief, evidence and strategy to that endpoint. The following registry example is for a free local endpoint. Replace both paths with actual absolute paths. For a hosted endpoint, set a conservative per-call cost ceiling using your provider's rates and input limits. Enforce the actual spending cap on the provider account too.

```json
{"writer":{"argv":["/absolute/path/to/python","/absolute/path/to/adapters/chat_script.py"],
"env":["STUDIO_CHAT_URL","STUDIO_CHAT_MODEL"],"stages":["script"],
"attempts":1,"timeout":120,"min_interval":2,"max_cost_usd":0}}
```

For authenticated endpoints include `STUDIO_CHAT_KEY` in the env list. In project.json set `"providers":{"script":["writer"]}`. Credentials stay in the process environment. Doctor checks executables and the presence of named variables. Endpoint acceptance is checked when invoked. The adapter limits generated tokens to 2048 and checks generated scene fields and source IDs. Editorial accuracy still requires review. It supports the strategy-led script workflow.

## Budget and recovery

Reservations persist in .studio/costs.json before each invocation. A failed attempt can incur a charge, so the reservation is retained. The ledger records conservative upper bounds, not vendor invoices. Adapters must enforce the registered maximum when calling metered services. The scheduler serializes reservations, applies a per-provider minimum interval within a run and starts a new output directory for each retry. Ordered names provide fallback. An exhausted budget blocks the call. Keep credentials and executable paths outside project configuration. No external service is contacted by the local default.
