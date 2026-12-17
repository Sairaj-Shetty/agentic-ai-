# Tool contracts and security boundaries

| Tool / implementation | Input | Output | Limits and failure behavior |
|---|---|---|---|
| `structured_plan` | question + bounded prior-report context | Pydantic `Plan` | OpenAI timeout 45s, 4,000 output tokens, 2 application attempts |
| `web_search` / `LiveTools.search` | `SearchInput` (3–500 char query; limit 1–8) | `list[SearchHit]` with validated URLs | Fixed Tavily endpoint, 20s HTTP timeout, no redirects, 2 attempts |
| `web_search` / `CorpusTools.search` | same | lexical results from pinned manifest | No network; no fabricated search results |
| `retrieve_document` | `SearchHit` | Pydantic `Source` | Public HTTPS only; 2MB body; 60k extracted chars; 2 attempts |
| HTML/plain parser | fetched bytes, permitted media type | text, title, optional published date | Script/style/navigation/form removal; no execution |
| PDF parser | fetched PDF bytes | extracted text | Fixed subprocess, 15s wall timeout; first 12 pages; Unix 384MB/10s CPU caps |
| `structured_analysis` | question + retrieved source payload | `Analysis` with proposed quotes/gaps/observations | At most 14k chars/source sent to LLM, no tools granted, 2 attempts |
| `deduplicate` | canonical URL/content SHA-256 | retain/skip | Strips fragments/tracking params; identical text skipped |
| `evidence_check` | claims and source registry | accepted/rejected with reasons | Exact quote presence, ID existence, topical overlap; not truth verification |
| `render_report` | verified state | Markdown | Deterministic, escaped untrusted text; only checked quotations as evidence |
| PDF export | rendered Markdown | PDF bytes | HTML escaped, no external report resources loaded |

Tools log names, attempt/status/error class—not keys, provider request payloads,
or secret-bearing exception messages. Source URLs and queries are not emitted
into application logs, although they are necessarily sent to the selected
provider/publisher. Source text and questions persist in local storage.

## Network safety

Only HTTPS on port 443, no userinfo. Resolve DNS, reject any non-global or mixed
public/private address set, then connect to a validated IP with original-host TLS
verification/SNI. This prevents DNS rebinding between validation and connection.
Redirects are manual and revalidated (at most 3 followed redirects). No cookies,
proxy environment variables, authentication, JS, embedded-resource fetching, or
browser sessions are used for document retrieval. Responses must be HTML/plain/
Markdown/PDF. Robots/access denials are not bypassed; no paywall circumvention.

Network timeouts are socket/request bounds, not a formal hard whole-task deadline.
A malicious slow publisher remains a residual risk. Run behind outbound network
policy in production. DNS resolver behavior, parser vulnerabilities and custom
network configurations are not exhaustively proven safe by unit tests.

## Prompt injection and document handling

Retrieved material is explicitly untrusted in the model system instruction and
JSON data payloads. More importantly, the LLM has **no direct execution tools**:
its only output is bounded structured data. The graph dispatches a fixed read-only
tool set, and independently checks quote provenance. Instruction-like source
content is flagged heuristically, not "sanitized into safety." No prompt-only
solution is claimed to eliminate prompt injection or malicious false evidence.

The PDF subprocess runs a fixed Python module without a shell; an agent cannot
choose its command. It is resource isolation, not an OS security sandbox. Unix
memory/CPU caps are unavailable on Windows, which retains the parent timeout and
input/page/output limits. Keep parser dependencies updated and run unprivileged.

Untrusted source text is displayed with `st.text`; report Markdown is escaped
and `unsafe_allow_html=False`. No external image/link markup from document text
is automatically embedded. Reference URLs are taken only from stored sources.
Built-in PDF fonts have limited multilingual support.

## Application controls

- `.env`/DB/checkpoint files are ignored by Git; Settings never returns secrets.
- Shared API key uses constant-time comparison; protect **all** non-health paths.
- Pydantic request bounds, a 16KiB request-body limit, process-local rate limiting,
  bounded queue, graph iteration/source/query/retry limits.
- No shell/code tool, email, purchases, write-capable browsing or external actions.
- No chain-of-thought requested, persisted or shown; only concise progress/evidence.
- No deployment performed. Before any shared deployment: real user authentication,
  authorization, TLS, persistent backups, egress restrictions, retention policy,
  distributed scheduling/locking, readiness checks and stricter infrastructure
  timeouts are required. The current project must not be presented as production-ready.
