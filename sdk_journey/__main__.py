"""python -m sdk_journey [--plan] [--tool-loop]"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict

from .config import load_settings, make_adapter
from .journey import Runner
from .tool_agent import ToolAgent


def write(j, directory: str) -> None:
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, "journey.json"), "w", encoding="utf-8") as handle:
        json.dump({"steps": [asdict(s) for s in j.steps], "friction": j.friction, "metrics": j.metrics, "cleanup": j.cleanup}, handle, indent=2)
    with open(os.path.join(directory, "journey.md"), "w", encoding="utf-8") as handle:
        handle.write("# SDK agent journey\n\n| Step | Status | Seconds | Notes |\n|---|---|---|---|\n")
        for s in j.steps:
            handle.write(f"| {s.name} | {s.status} | {s.seconds} | {s.notes.replace('|', '/')} |\n")
        handle.write(f"\nMetrics: {j.metrics}\n\n## Friction\n")
        for f in j.friction:
            handle.write(f"- **{f['priority']}** {f['title']}: {f['detail']}\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--tool-loop", action="store_true", help="run the four-tool agent loop instead of the full journey")
    args = parser.parse_args()
    if args.plan:
        print("journey: discover, create+wait, first exec (time to first use), upload, package install, run script (result verified locally),")
        print("         stream output, download output, expose/close port, extend/stop/start, delete + confirm gone")
        print("tool loop: create_sandbox, run_code (sha256), read_file, destroy_sandbox")
        return 0
    settings = load_settings()
    adapter = make_adapter(settings.adapter)
    runner = Runner(adapter, settings)
    try:
        if args.tool_loop:
            ToolAgent(runner).plan()
        else:
            runner.run()
    finally:
        runner.cleanup()
        write(runner.j, settings.results_dir)
    return 0 if all(s.status != "FAIL" for s in runner.j.steps) else 1


if __name__ == "__main__":
    sys.exit(main())
