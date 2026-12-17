# REST API

Base: `http://localhost:8000`. JSON requests, optional `X-API-Key` header.
OpenAPI: `/openapi.json`, interactive docs: `/docs`. If a key is configured,
access those using a browser header extension or fetch the schema with the
header; simply opening `/docs` without the header will return 401.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Public liveness and mode (not DB readiness) |
| GET | `/settings` | Sanitized runtime limits and credential-presence booleans |
| POST | `/research` | Queue research; 202 with `task_id` |
| GET | `/research?limit=20&offset=0` | History, total count; limit 1–100 |
| GET | `/research/{id}` | Status, current node, iterations, source count, errors |
| GET | `/research/{id}/results` | Completed report, plan, metrics, accepted findings, gaps |
| GET | `/research/{id}/sources` | Retrieved text and source metadata |
| GET | `/research/{id}/traces` | Persisted execution events |
| GET | `/research/{id}/export?format=markdown` | Download Markdown |
| GET | `/research/{id}/export?format=pdf` | Download PDF |
| POST | `/research/{id}/continue` | New child research, same session, prior-report context |
| POST | `/research/{id}/resume` | Resume failed execution from last checkpoint |
| GET | `/compare?left={id}&right={id}` | Side-by-side findings/metrics and source overlap |

Start/continue body:
```json
{"question":"Compare SSRF and prompt injection defenses for research assistants"}
```
Questions: trimmed 10–2,000 characters. Maximum request body: 16 KiB.
Status: `queued`, `running`, `completed`, `failed`. Results/exports require
completion, otherwise 409. A completed report can explicitly say evidence is
insufficient: inspect `metrics.outcome`, not just task status.

Other responses: 401 missing/incorrect key; 404 task missing; 422 invalid body,
UUID, query or export format; 429 per-IP rate/queue limit; 413 large body.
Rate limit is process-local and ignores untrusted forwarded-IP headers.
Task ownership is not enforced: a shared key grants access to all tasks.

No streaming endpoint is required: the UI polls status and traces every 5 seconds.
Use history pagination for more than 100 tasks. Queue processing is asynchronous
relative to request handling but durable through task records and checkpoints.

## PowerShell example

```powershell
$headers = @{} # or @{ 'X-API-Key' = 'YOUR_LOCAL_KEY' }
$body = @{question='Compare SSRF and prompt injection defenses for research assistants'} | ConvertTo-Json
$task = Invoke-RestMethod http://localhost:8000/research -Method Post -Headers $headers -ContentType application/json -Body $body
Invoke-RestMethod "http://localhost:8000/research/$($task.task_id)" -Headers $headers
# After completed:
Invoke-RestMethod "http://localhost:8000/research/$($task.task_id)/results" -Headers $headers
Invoke-WebRequest "http://localhost:8000/research/$($task.task_id)/export?format=pdf" -Headers $headers -OutFile research.pdf
```
