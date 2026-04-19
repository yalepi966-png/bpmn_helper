---
name: bpmn-to-mermaid
description: 解析 BPMN 2.0 XML 并生成 Mermaid flowchart Markdown 报告，包含映射摘要、保真警告和语义说明。Use when Codex needs to convert BPMN to Mermaid, explain BPMN structure, generate Markdown documentation from BPMN, or report unsupported BPMN semantics and engine-specific extensions.
---

# BPMN To Mermaid

使用这个项目内 skill（位于 `bpmn-to-mermaid-skill/`）把 BPMN XML 转成包含 Mermaid 图和保真说明的 Markdown 报告。

## 工作流程

1. 先检查输入文件，确认它是 BPMN 2.0 XML，并选择一个位于工作区内的输出路径。
2. 在本 skill 目录下运行 `python scripts/bpmn_to_mermaid.py <input> --output <output>`。
3. 需要自定义文档标题时加 `--title`，需要附带源节点 ID 清单时加 `--include-ids`，需要在存在 warning 时直接失败时加 `--strict`。
4. 在宣布转换完成前，先检查 `# Fidelity Gaps And Warnings` 和 `# Semantic Notes` 两个章节。
5. 需要查看当前支持的 BPMN 元素、Mermaid 降级规则或 warning 行为时，读取 `references/mapping.md`。

## 资源

- `scripts/bpmn_to_mermaid.py`：转换用的 CLI 入口。
- `scripts/bpmn_to_mermaid_lib.py`：BPMN 解析、Mermaid 渲染和 Markdown 报告构建逻辑。
- `references/mapping.md`：支持元素说明和当前保真限制参考。
