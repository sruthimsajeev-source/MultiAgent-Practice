"""Central tool registry — agents call tools by name (explicit tool-calling layer)."""

from __future__ import annotations

from typing import Any, Callable

from testagent.tools import coverage_tool, files, playwright_tool


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Callable[..., dict[str, Any]]] = {}

    def register(self, name: str, fn: Callable[..., dict[str, Any]]) -> None:
        self._tools[name] = fn

    def execute(self, name: str, **kwargs: Any) -> dict[str, Any]:
        if name not in self._tools:
            return {"ok": False, "error": f"Unknown tool: {name}"}
        return self._tools[name](**kwargs)

    def list_tools(self) -> list[dict[str, str]]:
        return [
            {"name": "write_text_file", "description": "Write UTF-8 text under generated_tests/"},
            {"name": "read_text_file", "description": "Read UTF-8 text from generated_tests/"},
            {"name": "analyze_coverage_gaps", "description": "Compare feature vs Gherkin; report gaps"},
            {"name": "validate_playwright_typescript", "description": "Validate generated Playwright .ts spec"},
            {"name": "validate_playwright_script", "description": "AST-validate legacy Playwright Python file"},
            {"name": "run_playwright_list_tests", "description": "Try pytest collect-only on generated Python file"},
        ]


def get_default_registry() -> ToolRegistry:
    r = ToolRegistry()
    r.register("write_text_file", files.write_text_file)
    r.register("read_text_file", files.read_text_file)
    r.register("analyze_coverage_gaps", coverage_tool.analyze_coverage_gaps)
    r.register("validate_playwright_typescript", playwright_tool.validate_playwright_typescript)
    r.register("validate_playwright_script", playwright_tool.validate_playwright_script)
    r.register("run_playwright_list_tests", playwright_tool.run_playwright_list_tests)
    return r
