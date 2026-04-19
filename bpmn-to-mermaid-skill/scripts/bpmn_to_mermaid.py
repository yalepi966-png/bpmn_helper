#!/usr/bin/env python
"""CLI scaffold for BPMN-to-Mermaid conversion."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from bpmn_to_mermaid_lib import BpmnDocument, parse_bpmn, render_markdown_report


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert a BPMN file into a Mermaid markdown report."
    )
    parser.add_argument("input_path", help="Path to the BPMN XML file.")
    parser.add_argument(
        "--output",
        required=True,
        help="Path to write the generated Mermaid markdown report.",
    )
    parser.add_argument(
        "--title",
        help="Optional title to prepend to the generated Markdown report.",
    )
    parser.add_argument(
        "--include-ids",
        action="store_true",
        help="Include a section listing BPMN source node IDs.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with a nonzero status if parser or report warnings are present.",
    )
    return parser.parse_args(argv)


def _report_warnings(doc: BpmnDocument) -> list[str]:
    warnings = list(doc.warnings)
    for node in doc.process.nodes.values():
        if not node.extensions:
            continue
        warnings.append(
            f"Extension data on node {node.id} is summarized only: {', '.join(node.extensions)}."
        )
    return warnings


def _ids_section(doc: BpmnDocument) -> str:
    lines = ["# 源 BPMN 节点 ID"]
    for node in sorted(doc.process.nodes.values(), key=lambda item: item.id):
        lines.append(f"- `{node.id}` (`{node.type}`): {node.name}")
    return "\n".join(lines)


def _build_report(doc: BpmnDocument, title: str | None, include_ids: bool) -> str:
    sections: list[str] = []
    if title:
        sections.extend([f"# {title}", ""])
    sections.append(render_markdown_report(doc))
    if include_ids:
        sections.extend(["", _ids_section(doc)])
    return "\n".join(sections)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    input_path = Path(args.input_path)
    output_path = Path(args.output)
    try:
        doc = parse_bpmn(input_path)
        warnings = _report_warnings(doc)

        if args.strict and warnings:
            print("Strict mode failed because warnings were found:", file=sys.stderr)
            for warning in warnings:
                print(f"- {warning}", file=sys.stderr)
            return 1

        report = _build_report(doc, title=args.title, include_ids=args.include_ids)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")
        return 0
    except Exception as exc:
        print(f"CLI error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
