from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional
import re
import xml.etree.ElementTree as ET


BPMN_NS = {"bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL"}
SUPPORTED_NODE_TYPES = {
    "startEvent",
    "endEvent",
    "task",
    "userTask",
    "serviceTask",
    "exclusiveGateway",
    "parallelGateway",
    "subProcess",
}
NON_NODE_CHILD_TYPES = {"sequenceFlow", "laneSet"}
MERMAID_RESERVED_IDS = {
    "class",
    "classdef",
    "click",
    "end",
    "linkstyle",
    "style",
    "subgraph",
}


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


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


NODE_PREFIXES = {
    "task": "",
    "userTask": "User Task: ",
    "serviceTask": "Service Task: ",
    "subProcess": "Subprocess: ",
}


def _collect_extensions(element: ET.Element) -> List[str]:
    extension_el = element.find("bpmn:extensionElements", BPMN_NS)
    if extension_el is None:
        return []
    return [_local_name(child.tag) for child in list(extension_el)]


def _warn_for_collaboration_elements(root: ET.Element, warnings: List[str]) -> None:
    for element_type in ("collaboration", "participant", "messageFlow"):
        for element in root.findall(f".//bpmn:{element_type}", BPMN_NS):
            element_id = element.attrib.get("id")
            if not element_id:
                continue
            warnings.append(
                f"Unsupported collaboration element {element_id} ({element_type}) is not rendered in Mermaid and is reported as a fidelity gap."
            )


def _parse_lanes(process_el: ET.Element) -> Dict[str, LaneModel]:
    lanes: Dict[str, LaneModel] = {}
    for lane_el in process_el.findall(".//bpmn:lane", BPMN_NS):
        lane_id = lane_el.attrib["id"]
        lanes[lane_id] = LaneModel(
            id=lane_id,
            name=lane_el.attrib.get("name", lane_id),
            flow_node_refs=[
                ref.text.strip()
                for ref in lane_el.findall("bpmn:flowNodeRef", BPMN_NS)
                if ref.text and ref.text.strip()
            ],
        )
    return lanes


def _parse_nodes(
    container: ET.Element,
    nodes: Dict[str, NodeModel],
    default_flow_ids: set[str],
    warnings: List[str],
    subprocess_id: Optional[str] = None,
) -> None:
    for child in list(container):
        local_name = _local_name(child.tag)
        if local_name not in SUPPORTED_NODE_TYPES:
            if local_name not in NON_NODE_CHILD_TYPES and "id" in child.attrib:
                warnings.append(
                    f"Unsupported BPMN node {child.attrib['id']} ({local_name}) was skipped from the semantic model."
                )
            continue

        node_id = child.attrib["id"]
        nodes[node_id] = NodeModel(
            id=node_id,
            type=local_name,
            name=child.attrib.get("name", node_id),
            subprocess_id=subprocess_id,
            extensions=_collect_extensions(child),
        )

        default_flow_id = child.attrib.get("default")
        if default_flow_id:
            default_flow_ids.add(default_flow_id)

        if local_name == "subProcess":
            _parse_nodes(
                child,
                nodes=nodes,
                default_flow_ids=default_flow_ids,
                warnings=warnings,
                subprocess_id=node_id,
            )


def _parse_flows(process_el: ET.Element, default_flow_ids: set[str]) -> List[FlowModel]:
    flows: List[FlowModel] = []
    for flow_el in process_el.findall(".//bpmn:sequenceFlow", BPMN_NS):
        condition_el = flow_el.find("bpmn:conditionExpression", BPMN_NS)
        condition_text = None
        if condition_el is not None:
            condition_text = "".join(condition_el.itertext()).strip() or None

        flow_id = flow_el.attrib["id"]
        flows.append(
            FlowModel(
                id=flow_id,
                source_ref=flow_el.attrib["sourceRef"],
                target_ref=flow_el.attrib["targetRef"],
                condition_text=condition_text,
                is_default=flow_id in default_flow_ids,
            )
        )
    return flows


def _filter_flows_with_known_nodes(
    flows: List[FlowModel],
    nodes: Dict[str, NodeModel],
    warnings: List[str],
) -> List[FlowModel]:
    filtered_flows: List[FlowModel] = []
    for flow in flows:
        missing_refs = [
            ref_name
            for ref_name, node_id in (("source", flow.source_ref), ("target", flow.target_ref))
            if node_id not in nodes
        ]
        if missing_refs:
            warnings.append(
                f"Skipped sequenceFlow {flow.id} because its {' and '.join(missing_refs)} node(s) "
                f"are not part of the supported semantic model."
            )
            continue
        filtered_flows.append(flow)
    return filtered_flows


def parse_bpmn(path: Path) -> BpmnDocument:
    source_path = Path(path)
    tree = ET.parse(source_path)
    root = tree.getroot()
    process_el = root.find("bpmn:process", BPMN_NS)
    if process_el is None:
        raise ValueError("No BPMN process element found")

    lanes = _parse_lanes(process_el)
    nodes: Dict[str, NodeModel] = {}
    default_flow_ids: set[str] = set()
    warnings: List[str] = []
    _warn_for_collaboration_elements(root, warnings)
    _parse_nodes(
        process_el,
        nodes=nodes,
        default_flow_ids=default_flow_ids,
        warnings=warnings,
    )

    lane_lookup: Dict[str, str] = {
        node_id: lane.id
        for lane in lanes.values()
        for node_id in lane.flow_node_refs
    }

    for node in nodes.values():
        if node.id in lane_lookup:
            node.lane_id = lane_lookup[node.id]
            continue
        if node.subprocess_id and node.subprocess_id in nodes:
            node.lane_id = nodes[node.subprocess_id].lane_id

    flows = _filter_flows_with_known_nodes(
        _parse_flows(process_el, default_flow_ids=default_flow_ids),
        nodes=nodes,
        warnings=warnings,
    )

    process = ProcessModel(
        id=process_el.attrib["id"],
        name=process_el.attrib.get("name", process_el.attrib["id"]),
        nodes=nodes,
        flows=flows,
        lanes=lanes,
    )
    infos = [f"default-flow:{flow_id}" for flow_id in sorted(default_flow_ids)]
    return BpmnDocument(source_path=source_path, process=process, warnings=warnings, infos=infos)


def _escape_mermaid_label(text: str) -> str:
    escaped = " ".join(text.replace('"', "'").split())
    escaped = escaped.replace("&", "&amp;")
    escaped = escaped.replace("<", "&lt;").replace(">", "&gt;")
    escaped = escaped.replace("{", "&#123;").replace("}", "&#125;")
    escaped = escaped.replace("|", "&#124;")
    return escaped


def _node_label(node: NodeModel) -> str:
    prefix = NODE_PREFIXES.get(node.type, "")
    return _escape_mermaid_label(f"{prefix}{node.name}")


def _sanitize_mermaid_identifier(raw_id: str) -> str:
    sanitized = re.sub(r"[^0-9A-Za-z_]", "_", raw_id)
    sanitized = re.sub(r"_+", "_", sanitized).strip("_")
    if not sanitized:
        sanitized = "id"
    if sanitized[0].isdigit():
        sanitized = f"id_{sanitized}"
    if sanitized.lower() in MERMAID_RESERVED_IDS:
        sanitized = f"id_{sanitized}"
    return sanitized


def _allocate_mermaid_identifier(raw_id: str, used_ids: set[str]) -> str:
    base_id = _sanitize_mermaid_identifier(raw_id)
    candidate = base_id
    suffix = 2
    while candidate in used_ids:
        candidate = f"{base_id}_{suffix}"
        suffix += 1
    used_ids.add(candidate)
    return candidate


def _mermaid_ids(process: ProcessModel) -> tuple[Dict[str, str], Dict[str, str]]:
    used_ids: set[str] = set()
    lane_ids = {
        lane_id: _allocate_mermaid_identifier(f"lane_{lane_id}", used_ids)
        for lane_id in process.lanes
    }
    node_ids = {
        node_id: _allocate_mermaid_identifier(node_id, used_ids)
        for node_id in process.nodes
    }
    return node_ids, lane_ids


def _render_node(node: NodeModel, mermaid_id: str) -> str:
    label = _node_label(node)
    if node.type == "startEvent":
        return f"{mermaid_id}([{label}])"
    if node.type == "endEvent":
        return f"{mermaid_id}(({label}))"
    if node.type == "exclusiveGateway":
        return f"{mermaid_id}{{{label}}}"
    if node.type == "parallelGateway":
        return f"{mermaid_id}{{{{{label}}}}}"
    if node.type == "serviceTask":
        return f"{mermaid_id}[[{label}]]"
    return f"{mermaid_id}[{label}]"


def _subprocess_children(process: ProcessModel) -> Dict[str, List[NodeModel]]:
    children: Dict[str, List[NodeModel]] = defaultdict(list)
    for node in process.nodes.values():
        if node.subprocess_id:
            children[node.subprocess_id].append(node)
    return children


def _render_node_block(
    node: NodeModel,
    children_by_subprocess: Dict[str, List[NodeModel]],
    mermaid_node_ids: Dict[str, str],
    indent: str,
) -> List[str]:
    if node.type != "subProcess":
        return [f"{indent}{_render_node(node, mermaid_node_ids[node.id])}"]

    lines = [
        f'{indent}subgraph {mermaid_node_ids[node.id]}["Subprocess: {_escape_mermaid_label(node.name)}"]'
    ]
    for child in children_by_subprocess.get(node.id, []):
        lines.extend(
            _render_node_block(
                child,
                children_by_subprocess,
                mermaid_node_ids,
                indent=f"{indent}    ",
            )
        )
    lines.append(f"{indent}end")
    return lines


def render_mermaid(doc: BpmnDocument) -> str:
    process = doc.process
    children_by_subprocess = _subprocess_children(process)
    mermaid_node_ids, mermaid_lane_ids = _mermaid_ids(process)
    lines = ["flowchart TD"]
    emitted_top_level_ids: set[str] = set()

    if process.lanes:
        for lane in process.lanes.values():
            lines.append(
                f'    subgraph {mermaid_lane_ids[lane.id]}["Lane: {_escape_mermaid_label(lane.name)}"]'
            )
            for node_id in lane.flow_node_refs:
                node = process.nodes.get(node_id)
                if node is None or node.subprocess_id:
                    continue
                emitted_top_level_ids.add(node.id)
                lines.extend(
                    _render_node_block(
                        node,
                        children_by_subprocess,
                        mermaid_node_ids,
                        indent="        ",
                    )
                )
            lines.append("    end")

    for node in process.nodes.values():
        if node.subprocess_id or node.id in emitted_top_level_ids:
            continue
        if process.lanes and node.lane_id:
            continue
        lines.extend(
            _render_node_block(
                node,
                children_by_subprocess,
                mermaid_node_ids,
                indent="    ",
            )
        )

    for flow in process.flows:
        label = flow.condition_text
        if label is None and flow.is_default:
            label = "default"
        edge = f"    {mermaid_node_ids[flow.source_ref]} --> {mermaid_node_ids[flow.target_ref]}"
        if label:
            edge = (
                f"    {mermaid_node_ids[flow.source_ref]} -->|{_escape_mermaid_label(label)}| "
                f"{mermaid_node_ids[flow.target_ref]}"
            )
        lines.append(edge)

    return "\n".join(lines)


def _mapping_summary_lines(process: ProcessModel) -> List[str]:
    counts = Counter(node.type for node in process.nodes.values())
    mapping_lines: List[str] = []
    for node_type in (
        "startEvent",
        "endEvent",
        "task",
        "userTask",
        "serviceTask",
        "exclusiveGateway",
        "parallelGateway",
        "subProcess",
    ):
        if counts[node_type] == 0:
            continue
        if node_type == "subProcess":
            sample = 'subgraph node["Subprocess: Label"]'
        else:
            sample = _render_node(NodeModel(id="node", type=node_type, name="Label"), "node")
        mapping_lines.append(f"- `{node_type}` -> `{sample}` ({counts[node_type]})")
    return mapping_lines


def _fidelity_warnings(doc: BpmnDocument) -> List[str]:
    warnings = list(doc.warnings)
    for node in doc.process.nodes.values():
        if not node.extensions:
            continue
        warnings.append(
            f"Extension data on node {node.id} is summarized only: {', '.join(node.extensions)}."
        )
    return warnings


def _semantic_notes(doc: BpmnDocument) -> List[str]:
    process = doc.process
    conditional_flows = sum(1 for flow in process.flows if flow.condition_text)
    declared_default_flows = sum(1 for info in doc.infos if info.startswith("default-flow:"))
    rendered_default_flows = sum(1 for flow in process.flows if flow.is_default)
    unrendered_default_flows = max(0, declared_default_flows - rendered_default_flows)
    subprocess_count = sum(1 for node in process.nodes.values() if node.type == "subProcess")

    notes = [
        f"条件流数量: {conditional_flows}",
        f"已渲染默认流数量: {rendered_default_flows}",
        f"声明但未渲染的默认流数量: {unrendered_default_flows}",
    ]
    if process.lanes:
        notes.append(f"渲染为 Mermaid 子图的泳道数: {len(process.lanes)}")
    if subprocess_count:
        notes.append(f"渲染为 Mermaid 子图的子流程数: {subprocess_count}")
    if any(node.extensions for node in process.nodes.values()):
        notes.append("扩展元素会写入 warning，因为 Mermaid 没有原生 BPMN 扩展语法。")
    return notes


def render_markdown_report(doc: BpmnDocument) -> str:
    process = doc.process
    mermaid = render_mermaid(doc)
    warnings = _fidelity_warnings(doc)
    notes = _semantic_notes(doc)
    warning_lines = [f"- {warning}" for warning in warnings] if warnings else ["- 未检测到。"]
    note_lines = [f"- {note}" for note in notes] if notes else ["- 没有额外语义说明。"]

    sections = [
        "# 概要",
        f"- 来源文件: `{doc.source_path.name}`",
        f"- 流程: `{process.name}` (`{process.id}`)",
        f"- 节点数: {len(process.nodes)}",
        f"- 顺序流数量: {len(process.flows)}",
        f"- 泳道数: {len(process.lanes)}",
        "",
        "# Mermaid 图",
        "```mermaid",
        mermaid,
        "```",
        "",
        "# 映射摘要",
        *(_mapping_summary_lines(process) or ["- 没有可渲染的已支持节点。"]),
        "",
        "# 保真缺口与警告",
        *warning_lines,
        "",
        "# 语义说明",
        *note_lines,
    ]
    return "\n".join(sections)


def render_markdown_report(doc: BpmnDocument) -> str:
    process = doc.process
    mermaid = render_mermaid(doc)
    warnings = _fidelity_warnings(doc)
    notes = _semantic_notes(doc)
    warning_lines = [f"- {warning}" for warning in warnings] if warnings else ["- 未检测到。"]
    note_lines = [f"- {note}" for note in notes] if notes else ["- 没有额外语义说明。"]

    sections = [
        "# 概要",
        f"- 来源文件: `{doc.source_path.name}`",
        f"- 流程: `{process.name}` (`{process.id}`)",
        f"- 节点数: {len(process.nodes)}",
        f"- 顺序流数量: {len(process.flows)}",
        f"- 泳道数: {len(process.lanes)}",
        "",
        "# Mermaid 图",
        "```mermaid",
        mermaid,
        "```",
        "",
        "# 映射摘要",
        *(_mapping_summary_lines(process) or ["- 没有可渲染的已支持节点。"]),
        "",
        "# 保真缺口与警告",
        *warning_lines,
        "",
        "# 语义说明",
        *note_lines,
    ]
    return "\n".join(sections)
