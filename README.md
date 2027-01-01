# SDK agent-journey tester

[![CI](https://github.com/aparnabn/sdk-agent-journey-tester/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/aparnabn/sdk-agent-journey-tester/actions/workflows/ci.yml)

A journey test that uses a sandbox platform **the way an AI coding agent does through a client SDK**: discover sizes and templates, create a sandbox, run a first command, upload a script, install a package, run it, stream output, download results, expose a port, extend/stop/start, delete. It measures time-to-first-use and logs *friction*. The client is behind a small adapter interface, so it works with any vendor SDK or a plain REST API.

> **How this was built:** outcome-directed agentic engineering. Aparna Narayana wrote the specs, test harnesses, acceptance gates and verification loops; AI coding agents wrote much of the code; she reviewed, tested and decided what shipped.

> **Disclaimer:** this is a generic re-implementation of testing methods and harness patterns. It contains no proprietary data, no real endpoints, credentials, account identifiers or customer information, and it is not affiliated with any vendor. Point it only at systems you own or are explicitly authorised to test.

## The problem

SDK demos show the happy path for a human. An agent uses the SDK in a long chain where each step depends on the last, copies documentation examples literally, and cannot guess a missing capability. If streaming, file transfer, port exposure or stop/start is absent or behaves differently from the docs, the agent silently fails. This project turns that chain into a repeatable test with an oracle that does not trust the system under test: the guest program's result is verified against a local computation.

## What a run does

| Step | What it checks |
|---|---|
| discover | sizes and templates are listable, so an agent can choose without guessing |
| create and wait | creation reaches an active state; timing recorded |
| first exec (TTFU) | **time to first use**: from start of the journey to the first successful command |
| upload / install / run | file upload, in-sandbox package install, script execution; the result hash is **verified locally** |
| stream | incremental output arrives line by line |
| download | output files round-trip |
| ports | expose and close a port |
| lifecycle | extend TTL, stop, start |
| delete | resource is really gone afterwards |

A second mode, `--tool-loop`, replays what an agent framework would expose as four tools (`create_sandbox`, `run_code`, `read_file`,
`destroy_sandbox`) with a deterministic plan, so the tool contract can be validated without a model.

Optional capabilities are not failures: an adapter that does not offer a feature raises `Unsupported`, the step is recorded as SKIP and a P2 friction entry names the gap.

## Components

| Path | What it is |
|---|---|
| `sdk_journey/adapter.py` | The pluggable client interface (`SandboxAdapter`) and result types |
| `sdk_journey/adapters/rest_adapter.py` | Generic JSON-over-HTTP adapter, endpoints configurable by environment |
| `sdk_journey/adapters/vendor_sdk_template.py` | Template for wrapping a vendor SDK |
| `sdk_journey/adapters/local_selftest.py` | Self-test adapter using temp directories (runs commands on your machine; opt-in) |
| `sdk_journey/journey.py` | Timed steps, friction log, created-id registry and cleanup |
| `sdk_journey/tool_agent.py` | Four-tool agent loop |
| `sdk_journey/guest_tasks.py` | Programs uploaded into the sandbox |
| `tests/` | Full journey and tool loop against the self-test adapter |

See [ARCHITECTURE.md](ARCHITECTURE.md).

## Quick start

```bash
cp .env.example .env
python -m sdk_journey --plan
# try it with no platform at all (runs the journey's own fixed commands in temp directories on this machine):
QA_ADAPTER=local QA_ALLOW_LOCAL_EXEC=true python -m sdk_journey
QA_ADAPTER=local QA_ALLOW_LOCAL_EXEC=true python -m sdk_journey --tool-loop
python -m unittest discover -s tests
# against your own staging target:
QA_ADAPTER=rest python -m sdk_journey
```

## Configure the target

`QA_ADAPTER=rest` uses the generic HTTP adapter: set `TARGET_BASE_URL`, `TARGET_API_KEY` (a throwaway credential) and optionally `TARGET_API_PREFIX`,
`TARGET_ENDPOINTS_JSON`, `TARGET_ID_PATH` and `TARGET_STATE_PATH` if your response shapes differ. For an SDK, copy
`sdk_journey/adapters/vendor_sdk_template.py`, fill in the calls, and set `QA_ADAPTER=vendor`. Optional capabilities you do not implement are reported as gaps.

All configuration comes from environment variables or a local `.env` file (ignored by git). Keys are never read from
files that are committed and never written to logs, reports or evidence.

## Safety design

- **Redaction.** Credentials and the target host are registered with the redactor; every note and friction entry is scrubbed before it is printed or stored.
- **Self-created-resource-only cleanup.** Every id the journey creates is recorded; cleanup (in a `finally` block) deletes only those.
- **Own-account, bounded actions.** Fixed commands, short timeouts, a single package install, no destructive or cross-tenant operations.
- **Oracle independence.** The guest program's hash is recomputed locally, so a wrong or cached response from the sandbox is caught.
- **Self-test is opt-in.** The local adapter refuses to run without `QA_ALLOW_LOCAL_EXEC=true` and never installs packages on your machine.

## Engineering notes

- [What broke and how I fixed it](WHAT_BROKE.md): real failures, root causes, fixes and the tests that keep them fixed.

## License

MIT, see [LICENSE](LICENSE).
