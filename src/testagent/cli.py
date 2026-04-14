"""CLI entry: run the full agentic pipeline."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_src = _ROOT / "src"
if str(_src) not in sys.path:
    sys.path.insert(0, str(_src))


def main() -> None:
    from testagent.agents.orchestrator import run_pipeline
    from testagent.config import settings
    from testagent.ingest.documents import parse_requirement_document
    from testagent.ingest.jira_client import fetch_jira_issue_as_feature_text_sync, jira_configured

    p = argparse.ArgumentParser(description="AI Test Automation Assistant — agentic pipeline")
    sub = p.add_subparsers(dest="cmd", required=True)

    run_p = sub.add_parser("run", help="Run feature → Gherkin → Playwright TS → coverage")
    run_p.add_argument("--feature", "-f", help="Feature description text")
    run_p.add_argument("--feature-file", help="Path to UTF-8 text/markdown file")
    run_p.add_argument(
        "--document",
        help="Requirement document: .txt, .md, .pdf, or .docx",
    )
    run_p.add_argument("--jira", help="Jira issue key (e.g. PROJ-123); requires Jira env vars")
    run_p.add_argument("--json", action="store_true", help="Print machine-readable JSON summary")

    srv = sub.add_parser("serve", help="Start web UI (FastAPI)")
    srv.add_argument("--host", default="127.0.0.1")
    srv.add_argument("--port", type=int, default=8765)

    args = p.parse_args()

    if args.cmd == "serve":
        import uvicorn

        uvicorn.run("testagent.app:app", host=args.host, port=args.port, factory=False, reload=False)
        return

    if args.cmd == "run":
        sources = [bool(args.feature), bool(args.feature_file), bool(args.document), bool(args.jira)]
        if sum(int(x) for x in sources) != 1:
            print(
                "Provide exactly one of: --feature, --feature-file, --document, or --jira",
                file=sys.stderr,
            )
            sys.exit(2)

        if args.jira:
            if not jira_configured():
                print("Jira is not configured. Set JIRA_HOST, JIRA_EMAIL, JIRA_API_TOKEN.", file=sys.stderr)
                sys.exit(2)
            text = fetch_jira_issue_as_feature_text_sync(args.jira.strip())
            source_type = "jira"
            extra = {"jira_issue_key": args.jira.strip().upper()}
        elif args.document:
            path = Path(args.document)
            if not path.is_file():
                print(f"Not a file: {path}", file=sys.stderr)
                sys.exit(2)
            data = path.read_bytes()
            text = parse_requirement_document(path.name, data)
            source_type = "upload"
            extra = {"upload_filename": path.name}
        elif args.feature_file:
            text = Path(args.feature_file).read_text(encoding="utf-8")
            source_type = "text"
            extra = {}
        else:
            text = args.feature
            source_type = "text"
            extra = {}

        settings.data_dir.mkdir(parents=True, exist_ok=True)
        settings.output_dir.mkdir(parents=True, exist_ok=True)

        rec = asyncio.run(run_pipeline(text, source_type=source_type, **extra))
        if args.json:
            out = {
                "session_id": rec.session_id,
                "source_type": rec.source_type,
                "jira_issue_key": rec.jira_issue_key,
                "upload_filename": rec.upload_filename,
                "gherkin_path": rec.gherkin_path,
                "playwright_path": rec.playwright_path,
                "coverage_json_path": rec.coverage_json_path,
                "coverage_markdown_path": rec.coverage_markdown_path,
                "coverage": rec.coverage_report,
                "trace": rec.agent_trace,
                "tools": rec.tool_calls,
            }
            print(json.dumps(out, indent=2, ensure_ascii=False))
        else:
            print("=== Session ===", rec.session_id)
            print("Source:", rec.source_type, rec.jira_issue_key or rec.upload_filename or "")
            print("\n--- Gherkin (excerpt) ---\n")
            print(rec.gherkin[:4000])
            if len(rec.gherkin) > 4000:
                print("\n... [truncated]")
            print("\n--- Playwright TypeScript (excerpt) ---\n")
            print(rec.playwright_script[:4000])
            if len(rec.playwright_script) > 4000:
                print("\n... [truncated]")
            print("\n--- Coverage ---\n")
            cr = rec.coverage_report
            print("coverage_ratio:", cr.get("coverage_ratio"))
            print("summary:", cr.get("summary"))
            if cr.get("narrative"):
                print("\nnarrative:\n", cr["narrative"])
            print("\n--- Paths ---")
            print(rec.gherkin_path)
            print(rec.playwright_path)
            print(rec.coverage_json_path)
            print(rec.coverage_markdown_path)
            print("\nMemory:", settings.data_dir / f"{rec.session_id}.json")


if __name__ == "__main__":
    main()
