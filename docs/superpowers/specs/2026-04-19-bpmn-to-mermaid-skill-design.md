# BPMN To Mermaid Skill Design

## Overview

Create a Codex skill that parses BPMN 2.0 XML and renders a Mermaid flowchart, with Python scripts doing the primary execution work. The skill targets BPMN diagrams that are not highly complex but still need structure-preserving conversion. The primary output is a Markdown file that contains both the Mermaid diagram and a high-fidelity annotation section for BPMN semantics that Mermaid cannot express directly.

## Goals

- Parse standard BPMN 2.0 XML as the primary input format.
- Support small amounts of Activiti and Camunda extension data without making them a hard dependency.
- Preserve structure first: events, tasks, gateways, subprocesses, sequence flows, lanes, and pools where feasible.
- Output a single Markdown artifact that includes Mermaid and all fidelity-loss notes.
- Implement the core conversion path in Python.

## Non-Goals

- Full BPMN semantic coverage in the first version.
- Pixel-accurate recreation of BPMN Diagram Interchange layout.
- A generic visual editor or round-trip BPMN authoring workflow.
- Full support for advanced BPMN constructs such as event subprocesses, compensation, multi-instance markers, and complex boundary-event behavior.

## Supported Scope For V1

### Input

- BPMN 2.0 XML files
- One primary `process` per conversion run
- Optional Activiti/Camunda extension elements and attributes

### BPMN Elements

- `startEvent`
- `endEvent`
- `userTask`
- `serviceTask`
- `exclusiveGateway`
- `parallelGateway`
- `subProcess`
- `sequenceFlow`
- `laneSet`
- `lane`
- `process`

### Output

- One Markdown file per source BPMN file
- Embedded Mermaid `flowchart TD` block
- Embedded fidelity report and semantic annotation sections

## Recommended Architecture

Use a layered Python implementation:

1. `XML Parser`
   - Parse BPMN XML with namespace awareness.
   - Extract process metadata, lanes, supported nodes, sequence flows, and extension data.
   - Preserve unknown or non-renderable semantic fragments for reporting.

2. `Semantic Model`
   - Normalize parsed BPMN into Python data structures independent of Mermaid.
   - Represent process, lane, node, flow, subprocess, and annotation data explicitly.
   - Track source IDs and source XML metadata to support traceability in reports.

3. `Mermaid Renderer`
   - Convert the semantic model to Mermaid `flowchart TD`.
   - Prefer readable, deterministic output ordering.
   - Preserve conditions and supported grouping structures where Mermaid allows it.

4. `Markdown Report Writer`
   - Produce a single Markdown output file containing the Mermaid code block plus all analysis/reporting sections.
   - Include mapping statistics, unsupported constructs, and fidelity-loss notes.

## Data Model

The Python layer should use explicit internal models rather than direct string concatenation. Suggested entities:

- `BpmnDocument`
  - source path
  - process metadata
  - namespaces
  - warnings
  - errors
- `ProcessModel`
  - id
  - name
  - lanes
  - nodes
  - flows
- `LaneModel`
  - id
  - name
  - flow node refs
- `NodeModel`
  - id
  - name
  - type
  - parent lane id
  - parent subprocess id
  - raw extension summary
- `FlowModel`
  - id
  - source ref
  - target ref
  - condition text
  - is default flow
- `UnsupportedSemantic`
  - element id
  - element type
  - severity
  - summary
  - raw details

## Mapping Rules

### Mermaid Target

Use Mermaid `flowchart TD` in V1. This is the best fit for BPMN core flow preservation while keeping output broadly compatible with Mermaid renderers.

### Element Mapping

- `startEvent` -> start-style node
- `endEvent` -> end-style node
- `userTask` -> task node
- `serviceTask` -> task node with type hint in label or metadata section
- `exclusiveGateway` -> decision node
- `parallelGateway` -> parallel/join node
- `subProcess` -> Mermaid `subgraph`
- `lane` -> Mermaid `subgraph` grouping when representable
- `sequenceFlow` -> directed edge
- `conditionExpression` -> edge label

### Pool And Lane Strategy

- Single-process BPMN is the V1 target.
- `lane` should be rendered as grouping subgraphs when possible.
- `pool` visual semantics are reported in Markdown if Mermaid cannot express them cleanly.
- BPMN DI coordinates are not used for exact placement in V1.

### Fidelity Notes

When BPMN semantics cannot be represented directly, preserve them in the report instead of dropping them silently. Examples:

- execution listeners
- task listeners
- engine-specific attributes such as assignee expressions
- BPMN DI layout data
- pool boundaries or visual placement semantics

## Output Format

For an input like `example.bpmn`, produce a Markdown file such as `example.mmd.md`.

The Markdown structure should be:

1. `# Summary`
   - Source file name
   - Process id and name
   - Parse timestamp
   - Namespace summary

2. `# Mermaid Diagram`
   - One fenced `mermaid` block containing the rendered `flowchart TD`

3. `# Mapping Summary`
   - Counts of nodes, flows, lanes, subprocesses
   - Supported vs reported-but-not-rendered items

4. `# Fidelity Gaps And Warnings`
   - Lossy mappings
   - Unsupported constructs
   - Structural warnings

5. `# Semantic Notes`
   - Per-node or per-flow notes with extension summaries and original BPMN details that Mermaid cannot encode

## Error Handling

Use a graded outcome model:

- `error`
  - Malformed XML
  - Missing BPMN namespace
  - Missing primary process
  - Broken `sourceRef` or `targetRef`
  - Severe structural inconsistencies that prevent graph construction

- `warning`
  - Unsupported but ignorable BPMN constructs
  - Pool/lane semantics that cannot be drawn faithfully
  - Unknown extension elements
  - Layout-only data that is omitted from Mermaid

- `info`
  - Preserved metadata such as assignee expressions or extension summaries

Default behavior should be "generate when the core graph is still valid." Fatal structural issues stop output. Non-fatal issues are recorded in the Markdown report.

## Skill Design

### Skill Purpose

The skill should guide Codex to:

- inspect a BPMN XML file
- run the Python conversion script
- generate a Markdown file containing Mermaid plus semantic notes
- explain fidelity gaps clearly

### Recommended Skill Resources

- `SKILL.md`
  - trigger description and concise workflow
- `scripts/`
  - `bpmn_to_mermaid.py`
  - optional helper modules such as `model.py`, `parser.py`, `renderer.py`, `report.py`
- `references/`
  - BPMN-to-Mermaid mapping notes
  - supported element matrix
  - Mermaid constraints and escaping rules

### Invocation Pattern

The skill should trigger when the user asks Codex to:

- convert BPMN XML to Mermaid
- inspect or explain BPMN structure through Mermaid output
- generate Markdown reports from BPMN files
- analyze conversion fidelity or unsupported BPMN semantics

## Testing Strategy

V1 should include sample-driven tests for:

- linear flow
- exclusive branching with conditions
- parallel split and join
- lane and subprocess grouping
- XML with small Activiti/Camunda extensions

Assertions should verify:

- expected node and edge counts
- expected node-type mapping
- correct condition placement on edges
- Markdown sections exist
- unsupported semantics are reported instead of silently dropped

## CLI Behavior

The Python entry point should support a simple invocation shape such as:

```text
python scripts/bpmn_to_mermaid.py input.bpmn --output output.mmd.md
```

Recommended options:

- `--output <path>`
- `--title <text>` for overriding report title
- `--strict` to fail on any unsupported semantic item above a threshold
- `--include-ids` to include BPMN IDs in node labels or notes

## Risks And Constraints

- Mermaid is not a BPMN renderer, so some fidelity loss is inherent.
- Lane and subprocess nesting can become awkward in Mermaid if the XML is structurally valid but visually dense.
- BPMN files exported by different engines may vary in namespace and extension usage.
- XML comments and encoding issues may appear in source files and must not break parsing.

## Recommendation

Build the skill around the `XML -> semantic model -> Mermaid + Markdown report` pipeline. This keeps the conversion logic testable, allows high-fidelity reporting for unsupported semantics, and aligns with the requirement to implement as much as possible in Python.

## Implementation Sequence

1. Create the skill skeleton with `skill-creator`.
2. Implement the parser and semantic model.
3. Implement Mermaid rendering.
4. Implement Markdown reporting.
5. Add sample BPMN fixtures and tests.
6. Validate the skill and iterate on real BPMN files.
