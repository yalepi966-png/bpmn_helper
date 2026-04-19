import shutil
import subprocess
import sys
import unittest
import importlib.util
import uuid
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "bpmn-to-mermaid-skill" / "scripts" / "bpmn_to_mermaid.py"
LIB = ROOT / "bpmn-to-mermaid-skill" / "scripts" / "bpmn_to_mermaid_lib.py"
FIXTURE = ROOT / "tests" / "fixtures" / "bpmn" / "linear.bpmn"
EXCLUSIVE_FIXTURE = ROOT / "tests" / "fixtures" / "bpmn" / "exclusive.bpmn"
PARALLEL_FIXTURE = ROOT / "tests" / "fixtures" / "bpmn" / "parallel.bpmn"
LANE_SUBPROCESS_FIXTURE = ROOT / "tests" / "fixtures" / "bpmn" / "lane-subprocess.bpmn"
EXTENSIONS_FIXTURE = ROOT / "tests" / "fixtures" / "bpmn" / "extensions.bpmn"
DEMO_FIXTURE = ROOT / "BPMN_DEMO.xml"


class BpmnToMermaidCliSmokeTest(unittest.TestCase):
    def make_temp_dir(self) -> Path:
        scratch_root = ROOT / ".tmp_cli_tests"
        scratch_root.mkdir(exist_ok=True)
        temp_dir = scratch_root / uuid.uuid4().hex
        temp_dir.mkdir()
        return temp_dir

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )

    def test_cli_generates_markdown_report(self) -> None:
        temp_dir = self.make_temp_dir()
        try:
            output_path = Path(temp_dir) / "nested" / "linear.mmd.md"
            result = self.run_cli(
                str(FIXTURE),
                "--output",
                str(output_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(output_path.exists())
            text = output_path.read_text(encoding="utf-8")
            self.assertIn("# 概要", text)
            self.assertIn("```mermaid", text)
            self.assertIn("# 映射摘要", text)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_cli_title_and_include_ids_extend_output(self) -> None:
        temp_dir = self.make_temp_dir()
        try:
            output_path = Path(temp_dir) / "linear.title.ids.mmd.md"
            result = self.run_cli(
                str(FIXTURE),
                "--output",
                str(output_path),
                "--title",
                "Linear Example",
                "--include-ids",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            text = output_path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("# Linear Example\n"))
            self.assertIn("# 源 BPMN 节点 ID", text)
            self.assertIn("`EndEvent_1`", text)
            self.assertIn("`Task_1`", text)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_cli_strict_exits_nonzero_when_warnings_exist(self) -> None:
        temp_dir = self.make_temp_dir()
        try:
            output_path = Path(temp_dir) / "extensions.mmd.md"
            result = self.run_cli(
                str(EXTENSIONS_FIXTURE),
                "--output",
                str(output_path),
                "--strict",
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output_path.exists())
            self.assertIn("Strict mode failed", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_cli_reports_missing_input_without_traceback(self) -> None:
        temp_dir = self.make_temp_dir()
        try:
            output_path = Path(temp_dir) / "missing.mmd.md"
            missing_input = Path(temp_dir) / "missing.bpmn"
            result = self.run_cli(
                str(missing_input),
                "--output",
                str(output_path),
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output_path.exists())
            self.assertIn("CLI error", result.stderr)
            self.assertIn("missing.bpmn", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


class BpmnParsingSemanticModelTest(unittest.TestCase):
    def load_module(self):
        self.assertTrue(LIB.exists(), f"Task 2 library missing: {LIB}")
        spec = importlib.util.spec_from_file_location("bpmn_to_mermaid_lib", LIB)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    def test_parse_exclusive_gateway_condition(self) -> None:
        module = self.load_module()

        doc = module.parse_bpmn(EXCLUSIVE_FIXTURE)

        self.assertEqual(doc.process.id, "exclusiveProcess")
        self.assertEqual(doc.process.name, "Exclusive Approval")
        self.assertEqual(set(doc.process.nodes), {"start", "reviewTask", "decision", "approvedTask", "end"})
        self.assertEqual(doc.process.nodes["decision"].type, "exclusiveGateway")
        self.assertEqual(doc.process.nodes["reviewTask"].type, "userTask")
        self.assertEqual(len(doc.process.flows), 5)
        self.assertEqual(
            {flow.condition_text for flow in doc.process.flows if flow.source_ref == "decision"},
            {"${approved}", "${rejected}"},
        )
        self.assertEqual(
            {flow.id for flow in doc.process.flows},
            {
                "flow_start_review",
                "flow_review_decision",
                "flow_approved",
                "flow_approved_end",
                "flow_rejected",
            },
        )
        self.assertEqual(
            {flow.id for flow in doc.process.flows if flow.is_default},
            {"flow_rejected"},
        )
        self.assertIn("flow_archive", "\n".join(doc.warnings))
        self.assertIn("flow_archive_end", "\n".join(doc.warnings))

    def test_parse_parallel_gateway_lanes_and_subprocess(self) -> None:
        module = self.load_module()

        doc = module.parse_bpmn(PARALLEL_FIXTURE)

        self.assertEqual(doc.process.id, "parallelProcess")
        self.assertEqual(doc.process.name, "Parallel Fulfillment")
        self.assertEqual(set(doc.process.lanes), {"Lane_Request", "Lane_Fulfillment"})
        self.assertEqual(doc.process.lanes["Lane_Request"].flow_node_refs, ["start", "captureRequest", "fork"])
        self.assertEqual(doc.process.nodes["captureRequest"].lane_id, "Lane_Request")
        self.assertEqual(doc.process.nodes["reserveInventory"].lane_id, "Lane_Fulfillment")
        self.assertEqual(doc.process.nodes["fork"].type, "parallelGateway")
        self.assertEqual(doc.process.nodes["packItems"].type, "subProcess")
        self.assertEqual(doc.process.nodes["reserveInventory"].type, "serviceTask")
        self.assertEqual(doc.process.nodes["packStart"].type, "startEvent")
        self.assertEqual(doc.process.nodes["packEnd"].type, "endEvent")
        self.assertEqual(doc.process.nodes["pickItems"].subprocess_id, "packItems")
        self.assertEqual(doc.process.nodes["labelShipment"].subprocess_id, "packItems")
        self.assertEqual(doc.process.nodes["packStart"].subprocess_id, "packItems")
        self.assertEqual(doc.process.nodes["packEnd"].subprocess_id, "packItems")
        self.assertEqual(doc.process.nodes["pickItems"].lane_id, "Lane_Fulfillment")
        self.assertEqual(doc.process.nodes["labelShipment"].lane_id, "Lane_Fulfillment")
        self.assertEqual(doc.process.nodes["packStart"].lane_id, "Lane_Fulfillment")
        self.assertEqual(doc.process.nodes["packEnd"].lane_id, "Lane_Fulfillment")
        self.assertEqual(
            {(flow.source_ref, flow.target_ref) for flow in doc.process.flows},
            {
                ("start", "captureRequest"),
                ("captureRequest", "fork"),
                ("fork", "reserveInventory"),
                ("fork", "packItems"),
                ("reserveInventory", "join"),
                ("packItems", "join"),
                ("join", "end"),
                ("packStart", "pickItems"),
                ("pickItems", "labelShipment"),
                ("labelShipment", "packEnd"),
            },
        )
        self.assertIn("auditTask", "\n".join(doc.warnings))


class BpmnRenderingAndReportTest(unittest.TestCase):
    def load_module(self):
        self.assertTrue(LIB.exists(), f"Task 2 library missing: {LIB}")
        spec = importlib.util.spec_from_file_location("bpmn_to_mermaid_lib", LIB)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    def make_temp_bpmn(self, xml_text: str) -> Path:
        scratch_root = ROOT / ".tmp_bpmn_tests"
        scratch_root.mkdir(exist_ok=True)
        temp_dir = scratch_root / uuid.uuid4().hex
        temp_dir.mkdir()
        temp_path = temp_dir / "inline.bpmn"
        temp_path.write_text(xml_text, encoding="utf-8")
        self.addCleanup(shutil.rmtree, temp_dir, ignore_errors=True)
        return temp_path

    def test_render_mermaid_uses_coherent_subprocess_grouping(self) -> None:
        module = self.load_module()

        exclusive_doc = module.parse_bpmn(EXCLUSIVE_FIXTURE)
        exclusive_text = module.render_mermaid(exclusive_doc)
        exclusive_lines = set(exclusive_text.splitlines())

        self.assertEqual(exclusive_text.splitlines()[0], "flowchart TD")
        self.assertIn("    start([Start])", exclusive_lines)
        self.assertIn("    reviewTask[User Task: Review Request]", exclusive_lines)
        self.assertIn("    decision{Approved?}", exclusive_lines)
        self.assertIn("    approvedTask[[Service Task: Notify Requester]]", exclusive_lines)
        self.assertIn("    id_end((End))", exclusive_lines)
        self.assertIn("    decision -->|$&#123;approved&#125;| approvedTask", exclusive_lines)
        self.assertIn("    decision -->|$&#123;rejected&#125;| id_end", exclusive_lines)
        demo_doc = module.parse_bpmn(DEMO_FIXTURE)
        demo_text = module.render_mermaid(demo_doc)
        demo_lines = set(demo_text.splitlines())
        self.assertIn(
            "    exclusiveGateway1 -->|$&#123;days &lt;= 3&#125;| managerApprove",
            demo_lines,
        )
        self.assertIn(
            "    exclusiveGateway1 -->|$&#123;days &gt; 3&#125;| parallelGateway1",
            demo_lines,
        )

        lane_doc = module.parse_bpmn(LANE_SUBPROCESS_FIXTURE)
        lane_text = module.render_mermaid(lane_doc)
        lane_lines = lane_text.splitlines()

        self.assertEqual(lane_lines[0], "flowchart TD")
        self.assertIn('    subgraph lane_Lane_Request["Lane: Request Intake"]', lane_lines)
        self.assertIn('    subgraph lane_Lane_Fulfillment["Lane: Fulfillment"]', lane_lines)
        self.assertIn("        fork{{Split Work}}", lane_lines)
        self.assertIn("        join{{Join Work}}", lane_lines)
        self.assertIn('        subgraph packItems["Subprocess: Pack Items"]', lane_lines)
        self.assertNotIn("        packItems[[Subprocess: Pack Items]]", lane_lines)
        self.assertIn("            pickItems[User Task: Pick Items]", lane_lines)
        self.assertIn("            labelShipment[[Service Task: Label Shipment]]", lane_lines)
        self.assertIn("    fork --> packItems", lane_lines)
        self.assertIn("    packItems --> join", lane_lines)
        self.assertEqual(sum(1 for line in lane_lines if "subgraph packItems" in line), 1)

    def test_render_markdown_report_distinguishes_rendered_and_unrendered_defaults(self) -> None:
        module = self.load_module()

        rendered_default_doc = module.parse_bpmn(EXCLUSIVE_FIXTURE)
        rendered_default_report = module.render_markdown_report(rendered_default_doc)
        rendered_default_lines = set(rendered_default_report.splitlines())

        self.assertIn("# 概要", rendered_default_report)
        self.assertIn("# Mermaid 图", rendered_default_report)
        self.assertIn("```mermaid", rendered_default_report)
        self.assertIn("# 映射摘要", rendered_default_report)
        self.assertIn("# 保真缺口与警告", rendered_default_report)
        self.assertIn("# 语义说明", rendered_default_report)
        self.assertIn("- 条件流数量: 2", rendered_default_lines)
        self.assertIn("- 已渲染默认流数量: 1", rendered_default_lines)
        self.assertIn("- 声明但未渲染的默认流数量: 0", rendered_default_lines)

        unrendered_default_doc = module.parse_bpmn(EXTENSIONS_FIXTURE)
        unrendered_default_report = module.render_markdown_report(unrendered_default_doc)
        unrendered_default_lines = set(unrendered_default_report.splitlines())

        self.assertIn("formData", unrendered_default_report)
        self.assertIn("taskDefinition", unrendered_default_report)
        self.assertIn("businessRuleTask", unrendered_default_report)
        self.assertIn("flow_manual", unrendered_default_report)
        self.assertNotIn("decision -->|default| manualReview", unrendered_default_report)
        self.assertIn("- 条件流数量: 1", unrendered_default_lines)
        self.assertIn("- 已渲染默认流数量: 0", unrendered_default_lines)
        self.assertIn("- 声明但未渲染的默认流数量: 1", unrendered_default_lines)

    def test_render_mermaid_sanitizes_reserved_and_symbolic_ids(self) -> None:
        module = self.load_module()
        fixture = self.make_temp_bpmn(
            """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
                  id="Definitions_Reserved"
                  targetNamespace="https://example.com/bpmn">
  <bpmn:process id="reservedProcess" name="Reserved Id Process" isExecutable="false">
    <bpmn:startEvent id="start">
      <bpmn:outgoing>flow_start_task</bpmn:outgoing>
    </bpmn:startEvent>
    <bpmn:task id="review-task" name="Review Task">
      <bpmn:incoming>flow_start_task</bpmn:incoming>
      <bpmn:outgoing>flow_task_end</bpmn:outgoing>
    </bpmn:task>
    <bpmn:endEvent id="end" name="Complete">
      <bpmn:incoming>flow_task_end</bpmn:incoming>
    </bpmn:endEvent>
    <bpmn:sequenceFlow id="flow_start_task" sourceRef="start" targetRef="review-task" />
    <bpmn:sequenceFlow id="flow_task_end" sourceRef="review-task" targetRef="end" />
  </bpmn:process>
</bpmn:definitions>
"""
        )

        doc = module.parse_bpmn(fixture)
        mermaid = module.render_mermaid(doc)
        mermaid_lines = set(mermaid.splitlines())

        self.assertIn("    start([start])", mermaid_lines)
        self.assertIn("    review_task[Review Task]", mermaid_lines)
        self.assertIn("    id_end((Complete))", mermaid_lines)
        self.assertIn("    start --> review_task", mermaid_lines)
        self.assertIn("    review_task --> id_end", mermaid_lines)
        self.assertNotIn("    end((Complete))", mermaid_lines)
        self.assertNotIn("    review-task[Review Task]", mermaid_lines)

    def test_render_markdown_report_warns_for_collaboration_constructs(self) -> None:
        module = self.load_module()
        fixture = self.make_temp_bpmn(
            """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
                  id="Definitions_Collaboration"
                  targetNamespace="https://example.com/bpmn">
  <bpmn:collaboration id="Collaboration_1">
    <bpmn:participant id="Participant_Requester" name="Requester" processRef="Process_1" />
    <bpmn:participant id="Participant_Fulfillment" name="Fulfillment" />
    <bpmn:messageFlow id="MessageFlow_Request" name="Request" sourceRef="Participant_Requester" targetRef="Participant_Fulfillment" />
  </bpmn:collaboration>
  <bpmn:process id="Process_1" name="Collaboration Process" isExecutable="false">
    <bpmn:startEvent id="start" name="Start">
      <bpmn:outgoing>flow_start_end</bpmn:outgoing>
    </bpmn:startEvent>
    <bpmn:endEvent id="finish" name="Finish">
      <bpmn:incoming>flow_start_end</bpmn:incoming>
    </bpmn:endEvent>
    <bpmn:sequenceFlow id="flow_start_end" sourceRef="start" targetRef="finish" />
  </bpmn:process>
</bpmn:definitions>
"""
        )

        doc = module.parse_bpmn(fixture)
        report = module.render_markdown_report(doc)

        self.assertIn("Collaboration_1", "\n".join(doc.warnings))
        self.assertIn("Participant_Requester", "\n".join(doc.warnings))
        self.assertIn("Participant_Fulfillment", "\n".join(doc.warnings))
        self.assertIn("MessageFlow_Request", "\n".join(doc.warnings))
        self.assertIn("Collaboration_1", report)
        self.assertIn("Participant_Requester", report)
        self.assertIn("Participant_Fulfillment", report)
        self.assertIn("MessageFlow_Request", report)

    def test_render_mermaid_deduplicates_lane_and_node_ids_in_one_namespace(self) -> None:
        module = self.load_module()
        fixture = self.make_temp_bpmn(
            """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
                  id="Definitions_Collision"
                  targetNamespace="https://example.com/bpmn">
  <bpmn:process id="collisionProcess" name="Collision Process" isExecutable="false">
    <bpmn:laneSet id="LaneSet_1">
      <bpmn:lane id="Review-Team" name="Review Team">
        <bpmn:flowNodeRef>lane_Review-Team</bpmn:flowNodeRef>
      </bpmn:lane>
    </bpmn:laneSet>
    <bpmn:task id="lane_Review-Team" name="Colliding Node">
      <bpmn:outgoing>flow_to_finish</bpmn:outgoing>
    </bpmn:task>
    <bpmn:endEvent id="finish" name="Finish">
      <bpmn:incoming>flow_to_finish</bpmn:incoming>
    </bpmn:endEvent>
    <bpmn:sequenceFlow id="flow_to_finish" sourceRef="lane_Review-Team" targetRef="finish" />
  </bpmn:process>
</bpmn:definitions>
"""
        )

        doc = module.parse_bpmn(fixture)
        mermaid_lines = doc and module.render_mermaid(doc).splitlines()

        self.assertIn('    subgraph lane_Review_Team["Lane: Review Team"]', mermaid_lines)
        self.assertIn("        lane_Review_Team_2[Colliding Node]", mermaid_lines)
        self.assertIn("    lane_Review_Team_2 --> finish", mermaid_lines)
        self.assertEqual(
            sum(1 for line in mermaid_lines if "subgraph lane_Review_Team[" in line),
            1,
        )
        self.assertEqual(
            sum(1 for line in mermaid_lines if "lane_Review_Team_2[Colliding Node]" in line),
            1,
        )


if __name__ == "__main__":
    unittest.main()
