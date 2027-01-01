# Architecture

> **How this was built:** outcome-directed agentic engineering. Aparna Narayana wrote the specs, test harnesses, acceptance gates and verification loops; AI coding agents wrote much of the code; she reviewed, tested and decided what shipped.

## Components and data flow

```mermaid
flowchart LR
  ENV[".env / environment"] --> CFG["config.load_settings()"]
  CFG --> MK["make_adapter()"]
  MK --> AD{{"SandboxAdapter interface"}}
  AD --> REST["RestAdapter (HTTP)"]
  AD --> VND["Vendor SDK adapter (template)"]
  AD --> LOC["Local self-test adapter"]
  RUN["Runner (journey.py)"] -->|steps| AD
  TOOL["ToolAgent (4-tool loop)"] --> RUN
  AD --> PLAT[("Target platform (staging)")]
  RUN --> ORC["Local oracle: recompute sha256"]
  RUN --> REG["Created-ids registry"]
  REG -->|"cleanup (finally)"| AD
  RED["Redactor"] --> RUN
  RUN --> OUT["results/journey.json + journey.md (steps, TTFU, friction)"]
```

## Journey sequence

```mermaid
sequenceDiagram
  participant J as Journey
  participant A as Adapter
  participant P as Platform
  J->>A: discover()
  A->>P: list sizes and templates
  J->>A: create() then status() until active
  J->>A: exec("echo ready")  (time to first use)
  J->>A: upload(guest.py) and exec(pip install)
  J->>A: exec(python3 guest.py)
  A-->>J: sha256
  J->>J: compare with local sha256
  J->>A: exec_stream / download / expose_port
  J->>A: extend_ttl / stop / start
  J->>A: delete() then exists()?
  J->>A: cleanup() deletes only created ids
```

## Step statuses

PASS, FAIL (the step broke) or SKIP (platform does not offer the capability; recorded with a P2 friction entry). A FAIL does not stop the
journey, so one run reports every broken step; cleanup always runs.

## Test categories covered

Catalog discovery, lifecycle, command execution, file transfer, package installation, streaming, networking (ports), state
transitions (stop/start/extend), deletion semantics, and agent tool-contract validity.

## Extending

Add a step method on `Runner` and call it from `run()`; add an optional capability by adding a method to `SandboxAdapter` that raises `Unsupported` by default.
