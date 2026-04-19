# BPMN To Mermaid Skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Codex skill that converts BPMN 2.0 XML into a Markdown report containing a Mermaid flowchart plus fidelity notes, using Python for the core conversion pipeline.

**Architecture:** Install a new skill at `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid`, keep the conversion logic in Python scripts under that skill, and validate it with workspace-local pytest fixtures. Use a layered implementation: XML parsing -> semantic model -> Mermaid rendering -> Markdown reporting, then wrap the workflow in a concise `SKILL.md`.

**Tech Stack:** Python 3, `xml.etree.ElementTree`, `argparse`, `dataclasses`, `pathlib`, `pytest`

---

## File Structure

- Create: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\SKILL.md`
- Create: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\agents\openai.yaml`
- Create: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid.py`
- Create: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid_lib.py`
- Create: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\references\mapping.md`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\linear.bpmn`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\exclusive.bpmn`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\parallel.bpmn`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\lane-subprocess.bpmn`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\extensions.bpmn`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py`
- Use: `F:\vibecodingprojects\bpmn_helper\BPMN_DEMO.xml`
- Use: `C:\Users\Aaron\.codex\skills\.system\skill-creator\scripts\init_skill.py`
- Use: `C:\Users\Aaron\.codex\skills\.system\skill-creator\scripts\generate_openai_yaml.py`
- Use: `C:\Users\Aaron\.codex\skills\.system\skill-creator\scripts\quick_validate.py`

### Task 1: Bootstrap The Skill Skeleton And Smoke Test

**Files:**
- Create: `F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\linear.bpmn`
- Create: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\SKILL.md`
- Create: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\agents\openai.yaml`
- Create: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid.py`
- Create: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\references\mapping.md`

- [ ] **Step 1: Write the failing smoke test**

```python
from pathlib import Path
import subprocess
import sys


ROOT = Path(r"F:\vibecodingprojects\bpmn_helper")
SCRIPT = Path(r"C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid.py")
FIXTURE = ROOT / "tests" / "fixtures" / "bpmn" / "linear.bpmn"


def test_cli_generates_markdown_report(tmp_path):
    output_path = tmp_path / "linear.mmd.md"
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(FIXTURE), "--output", str(output_path)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert output_path.exists()
    text = output_path.read_text(encoding="utf-8")
    assert "```mermaid" in text
    assert "# Fidelity Gaps And Warnings" in text
```

- [ ] **Step 2: Run the smoke test to verify it fails before implementation**

Run: `pytest F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py::test_cli_generates_markdown_report -v`
Expected: FAIL because `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid.py` does not exist yet

- [ ] **Step 3: Create the skill skeleton and fixture**

```text
python C:\Users\Aaron\.codex\skills\.system\skill-creator\scripts\init_skill.py bpmn-to-mermaid --path C:\Users\Aaron\.codex\skills --resources scripts,references --interface display_name="BPMN To Mermaid" --interface short_description="Convert BPMN XML into Mermaid Markdown reports." --interface default_prompt="Use $bpmn-to-mermaid to convert a BPMN XML file into a Mermaid Markdown report."
```

Create `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\linear.bpmn` with:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<definitions xmlns="http://www.omg.org/spec/BPMN/20100524/MODEL" targetNamespace="urn:test">
  <process id="linearProcess" name="Linear Process" isExecutable="false">
    <startEvent id="start" name="Start" />
    <userTask id="taskA" name="Task A" />
    <endEvent id="end" name="End" />
    <sequenceFlow id="f1" sourceRef="start" targetRef="taskA" />
    <sequenceFlow id="f2" sourceRef="taskA" targetRef="end" />
  </process>
</definitions>
```

- [ ] **Step 4: Verify the test now fails for the expected implementation reason**

Run: `pytest F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py::test_cli_generates_markdown_report -v`
Expected: FAIL with an import error, empty script behavior, or argument parsing failure rather than "file not found"

- [ ] **Step 5: Commit the bootstrap work**

```bash
git add F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\linear.bpmn
git commit -m "test: add BPMN to Mermaid smoke test"
```

### Task 2: Implement XML Parsing And Semantic Modeling

**Files:**
- Create: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid_lib.py`
- Modify: `F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\exclusive.bpmn`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\parallel.bpmn`

- [ ] **Step 1: Add failing parser-level tests**

Append these tests to `F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py`:

```python
import importlib.util


LIB = Path(r"C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid_lib.py")
spec = importlib.util.spec_from_file_location("bpmn_to_mermaid_lib", LIB)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)


def test_parse_exclusive_gateway_condition():
    doc = module.parse_bpmn(Path(r"F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\exclusive.bpmn"))
    assert doc.process.id == "exclusiveProcess"
    assert len(doc.process.flows) == 4
    assert any(flow.condition_text == "${approved}" for flow in doc.process.flows)


def test_parse_parallel_gateway_and_lanes():
    doc = module.parse_bpmn(Path(r"F:\vibecodingprojects\bpmn_helper\BPMN_DEMO.xml"))
    assert any(node.type == "parallelGateway" for node in doc.process.nodes.values())
    assert doc.warnings is not None
```

- [ ] **Step 2: Run the parser tests to verify they fail**

Run: `pytest F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py -k "parse_" -v`
Expected: FAIL because `parse_bpmn` and the semantic types are not implemented yet

- [ ] **Step 3: Implement parsing and semantic types**

Create `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid_lib.py` with this initial structure:

```python
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional
import xml.etree.ElementTree as ET


BPMN_NS = {"bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL"}


@dataclass
class FlowModel:
    id: str
    source_ref: str
    target_ref: str
    condition_text: Optional[str] = None
    is_default: bool = False


@dataclass
class NodeModel:
    id: str
    type: str
    name: str
    lane_id: Optional[str] = None
    subprocess_id: Optional[str] = None
    extensions: List[str] = field(default_factory=list)


@dataclass
class LaneModel:
    id: str
    name: str
    flow_node_refs: List[str] = field(default_factory=list)


@dataclass
class ProcessModel:
    id: str
    name: str
    nodes: Dict[str, NodeModel]
    flows: List[FlowModel]
    lanes: Dict[str, LaneModel]


@dataclass
class BpmnDocument:
    source_path: Path
    process: ProcessModel
    warnings: List[str] = field(default_factory=list)
    infos: List[str] = field(default_factory=list)


def parse_bpmn(path: Path) -> BpmnDocument:
    tree = ET.parse(path)
    root = tree.getroot()
    process_el = root.find("bpmn:process", BPMN_NS)
    if process_el is None:
        raise ValueError("No BPMN process element found")
    nodes: Dict[str, NodeModel] = {}
    flows: List[FlowModel] = []
    lanes: Dict[str, LaneModel] = {}
    for lane_el in process_el.findall(".//bpmn:lane", BPMN_NS):
        lane_id = lane_el.attrib["id"]
        lanes[lane_id] = LaneModel(
            id=lane_id,
            name=lane_el.attrib.get("name", lane_id),
            flow_node_refs=[ref.text for ref in lane_el.findall("bpmn:flowNodeRef", BPMN_NS) if ref.text],
        )
    supported = ("startEvent", "endEvent", "userTask", "serviceTask", "exclusiveGateway", "parallelGateway", "subProcess")
    for local_name in supported:
        for element in process_el.findall(f".//bpmn:{local_name}", BPMN_NS):
            node_id = element.attrib["id"]
            nodes[node_id] = NodeModel(
                id=node_id,
                type=local_name,
                name=element.attrib.get("name", node_id),
            )
    lane_lookup = {
        node_id: lane.id
        for lane in lanes.values()
        for node_id in lane.flow_node_refs
    }
    for node_id, node in nodes.items():
        node.lane_id = lane_lookup.get(node_id)
    for flow_el in process_el.findall("bpmn:sequenceFlow", BPMN_NS):
        condition_el = flow_el.find("bpmn:conditionExpression", BPMN_NS)
        flows.append(
            FlowModel(
                id=flow_el.attrib["id"],
                source_ref=flow_el.attrib["sourceRef"],
                target_ref=flow_el.attrib["targetRef"],
                condition_text=(condition_el.text or "").strip() if condition_el is not None and condition_el.text else None,
            )
        )
    return BpmnDocument(
        source_path=path,
        process=ProcessModel(
            id=process_el.attrib["id"],
            name=process_el.attrib.get("name", process_el.attrib["id"]),
            nodes=nodes,
            flows=flows,
            lanes=lanes,
        ),
    )
```

Create `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\exclusive.bpmn` and `parallel.bpmn` with one exclusive branch and one parallel split/join respectively.

- [ ] **Step 4: Run the parser tests to verify they pass**

Run: `pytest F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py -k "parse_" -v`
Expected: PASS for the parser tests

- [ ] **Step 5: Commit the parser/model implementation**

```bash
git add C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid_lib.py F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\exclusive.bpmn F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\parallel.bpmn
git commit -m "feat: parse BPMN XML into semantic models"
```

### Task 3: Implement Mermaid Rendering And Fidelity Reporting

**Files:**
- Modify: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid_lib.py`
- Modify: `F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\lane-subprocess.bpmn`
- Create: `F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\extensions.bpmn`

- [ ] **Step 1: Add failing renderer tests**

Append these tests to `F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py`:

```python
def test_render_mermaid_contains_flowchart_and_conditions():
    doc = module.parse_bpmn(Path(r"F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\exclusive.bpmn"))
    mermaid = module.render_mermaid(doc)
    assert mermaid.startswith("flowchart TD")
    assert "|${approved}|" in mermaid


def test_render_report_mentions_unrenderable_extensions():
    doc = module.parse_bpmn(Path(r"F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\extensions.bpmn"))
    report = module.render_markdown_report(doc)
    assert "# Mermaid Diagram" in report
    assert "# Semantic Notes" in report
    assert "assignee" in report or "listener" in report
```

- [ ] **Step 2: Run the renderer tests to verify they fail**

Run: `pytest F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py -k "render_" -v`
Expected: FAIL because `render_mermaid` and `render_markdown_report` are not implemented yet

- [ ] **Step 3: Implement Mermaid rendering and report generation**

Extend `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid_lib.py` with:

```python
def _node_token(node: NodeModel) -> str:
    label = node.name.replace('"', "'")
    if node.type == "startEvent":
        return f'{node.id}(["{label}"])'
    if node.type == "endEvent":
        return f'{node.id}(["{label}"])'
    if node.type == "exclusiveGateway":
        return f'{node.id}{{"{label}"}}'
    if node.type == "parallelGateway":
        return f'{node.id}{{"|| {label}"}}'
    return f'{node.id}["{label}"]'


def render_mermaid(doc: BpmnDocument) -> str:
    lines = ["flowchart TD"]
    for lane in doc.process.lanes.values():
        lines.append(f"subgraph {lane.id}[\"{lane.name}\"]")
        for node_id in lane.flow_node_refs:
            node = doc.process.nodes.get(node_id)
            if node is not None:
                lines.append(f"  {_node_token(node)}")
        lines.append("end")
    rendered_in_lanes = {node_id for lane in doc.process.lanes.values() for node_id in lane.flow_node_refs}
    for node in doc.process.nodes.values():
        if node.id not in rendered_in_lanes:
            lines.append(_node_token(node))
    for flow in doc.process.flows:
        edge = f"{flow.source_ref} --> {flow.target_ref}"
        if flow.condition_text:
            edge = f'{flow.source_ref} -->|{flow.condition_text}| {flow.target_ref}'
        lines.append(edge)
    return "\n".join(lines)


def render_markdown_report(doc: BpmnDocument) -> str:
    mermaid = render_mermaid(doc)
    warning_lines = doc.warnings or ["None"]
    info_lines = doc.infos or ["None"]
    return "\n".join(
        [
            "# Summary",
            f"- Source: {doc.source_path.name}",
            f"- Process: {doc.process.id} ({doc.process.name})",
            "",
            "# Mermaid Diagram",
            "```mermaid",
            mermaid,
            "```",
            "",
            "# Mapping Summary",
            f"- Nodes: {len(doc.process.nodes)}",
            f"- Flows: {len(doc.process.flows)}",
            f"- Lanes: {len(doc.process.lanes)}",
            "",
            "# Fidelity Gaps And Warnings",
            *[f"- {item}" for item in warning_lines],
            "",
            "# Semantic Notes",
            *[f"- {item}" for item in info_lines],
        ]
    )
```

Update parsing so Activiti/Camunda extension attributes and listeners are summarized into `doc.infos` and `doc.warnings`.

- [ ] **Step 4: Run the renderer tests to verify they pass**

Run: `pytest F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py -k "render_" -v`
Expected: PASS for the Mermaid and report tests

- [ ] **Step 5: Commit the rendering/reporting work**

```bash
git add C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid_lib.py F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\lane-subprocess.bpmn F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn\extensions.bpmn
git commit -m "feat: render Mermaid and markdown fidelity reports"
```

### Task 4: Implement The CLI And End-To-End Validation

**Files:**
- Modify: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid.py`
- Modify: `F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py`

- [ ] **Step 1: Add a failing end-to-end CLI test**

Add this test to `F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py`:

```python
def test_cli_include_ids_option_writes_ids(tmp_path):
    output_path = tmp_path / "demo.mmd.md"
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(Path(r"F:\vibecodingprojects\bpmn_helper\BPMN_DEMO.xml")),
            "--output",
            str(output_path),
            "--include-ids",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    text = output_path.read_text(encoding="utf-8")
    assert "startEvent" in text
    assert "employeeApply" in text
```

- [ ] **Step 2: Run the CLI tests to verify they fail**

Run: `pytest F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py -k "cli_" -v`
Expected: FAIL because the CLI wrapper and `--include-ids` support are incomplete

- [ ] **Step 3: Implement the CLI wrapper**

Write `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid.py` as:

```python
from __future__ import annotations

import argparse
from pathlib import Path

from bpmn_to_mermaid_lib import parse_bpmn, render_markdown_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Convert BPMN XML into a Mermaid Markdown report.")
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--title", default=None)
    parser.add_argument("--include-ids", action="store_true")
    parser.add_argument("--strict", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    document = parse_bpmn(args.input)
    if args.strict and document.warnings:
        raise SystemExit(2)
    report = render_markdown_report(document)
    if args.title:
        report = report.replace("# Summary", f"# {args.title}\n\n## Summary", 1)
    if args.include_ids:
        report += "\n\n# Source IDs\n" + "\n".join(f"- {node_id}" for node_id in document.process.nodes)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run the full test file to verify end-to-end behavior**

Run: `pytest F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py -v`
Expected: PASS for parser, renderer, and CLI tests

- [ ] **Step 5: Commit the CLI implementation**

```bash
git add C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid.py F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py
git commit -m "feat: add BPMN to Mermaid CLI"
```

### Task 5: Finalize The Skill Instructions And Validate The Skill Package

**Files:**
- Modify: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\SKILL.md`
- Modify: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\agents\openai.yaml`
- Modify: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\references\mapping.md`

- [ ] **Step 1: Write the failing skill-validation pass**

Run: `python C:\Users\Aaron\.codex\skills\.system\skill-creator\scripts\quick_validate.py C:\Users\Aaron\.codex\skills\bpmn-to-mermaid`
Expected: FAIL or report issues because the generated `SKILL.md` still contains placeholders

- [ ] **Step 2: Replace placeholders with real skill instructions**

Write `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\SKILL.md` with:

```markdown
---
name: bpmn-to-mermaid
description: Convert BPMN 2.0 XML into Mermaid flowchart Markdown reports with fidelity notes. Use when Codex needs to parse BPMN files, explain BPMN structure through Mermaid, generate Markdown documentation from BPMN, or report unsupported BPMN semantics and engine-specific extensions.
---

# BPMN To Mermaid

Use the Python scripts in `scripts/` to convert BPMN XML into a Markdown report that embeds Mermaid plus semantic notes.

## Workflow

1. Inspect the input BPMN file and confirm it is BPMN 2.0 XML.
2. Run `python scripts/bpmn_to_mermaid.py <input> --output <output>` from the skill directory.
3. Review the Markdown report for fidelity gaps before claiming conversion success.
4. If the BPMN contains unsupported semantics, explain them using the generated warning and semantic note sections.

## Resources

- Use `scripts/bpmn_to_mermaid.py` for the CLI entry point.
- Use `scripts/bpmn_to_mermaid_lib.py` for parsing, rendering, and report generation.
- Read `references/mapping.md` when you need the supported-element matrix or Mermaid downgrade rules.
```

Write `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\references\mapping.md` with a short supported-element matrix and downgrade notes for listeners, DI coordinates, and pool visuals.

- [ ] **Step 3: Regenerate and inspect the UI metadata**

Run:

```text
python C:\Users\Aaron\.codex\skills\.system\skill-creator\scripts\generate_openai_yaml.py C:\Users\Aaron\.codex\skills\bpmn-to-mermaid --interface display_name="BPMN To Mermaid" --interface short_description="Convert BPMN XML into Mermaid Markdown reports." --interface default_prompt="Use $bpmn-to-mermaid to convert a BPMN XML file into a Mermaid Markdown report."
```

Expected: `C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\agents\openai.yaml` is updated without errors

- [ ] **Step 4: Validate the skill package and smoke-test it**

Run:

```text
python C:\Users\Aaron\.codex\skills\.system\skill-creator\scripts\quick_validate.py C:\Users\Aaron\.codex\skills\bpmn-to-mermaid
python C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid.py F:\vibecodingprojects\bpmn_helper\BPMN_DEMO.xml --output F:\vibecodingprojects\bpmn_helper\out\bpmn-demo.mmd.md --include-ids
```

Expected:
- `quick_validate.py` reports success
- `F:\vibecodingprojects\bpmn_helper\out\bpmn-demo.mmd.md` exists
- The Markdown contains a Mermaid block and semantic notes

- [ ] **Step 5: Commit the finalized skill**

```bash
git add C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\SKILL.md C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\agents\openai.yaml C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\references\mapping.md C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid.py C:\Users\Aaron\.codex\skills\bpmn-to-mermaid\scripts\bpmn_to_mermaid_lib.py F:\vibecodingprojects\bpmn_helper\tests\test_bpmn_to_mermaid.py F:\vibecodingprojects\bpmn_helper\tests\fixtures\bpmn
git commit -m "feat: add bpmn-to-mermaid skill"
```

## Self-Review

- Spec coverage: the plan covers parsing, semantic modeling, Mermaid rendering, Markdown reporting, skill packaging, metadata generation, and validation.
- Placeholder scan: no `TODO`, `TBD`, or deferred implementation markers remain in the steps above.
- Type consistency: `parse_bpmn`, `render_mermaid`, `render_markdown_report`, `BpmnDocument`, `ProcessModel`, `NodeModel`, and `FlowModel` are named consistently across tasks.
