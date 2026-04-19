# BPMN 到 Mermaid 映射说明

当你需要判断当前转换器会如何把 BPMN 表达成 Mermaid，或者需要解释为什么某些 BPMN 语义会被降级成 warning 而不是直接渲染时，使用这份参考。

## 当前支持的节点类型

| BPMN 元素 | Mermaid 输出 | 说明 |
| --- | --- | --- |
| `startEvent` | `id([Label])` | 优先使用 BPMN 的 `name`，没有时退回到节点 id。 |
| `endEvent` | `id((Label))` | 结束事件渲染成 Mermaid 的双圆结束形状。 |
| `task` | `id[Label]` | 通用任务保持原始标签。 |
| `userTask` | `id[User Task: Label]` | 标签前加 `User Task:` 前缀。 |
| `serviceTask` | `id[[Service Task: Label]]` | 使用 Mermaid 双中括号形状，并加 `Service Task:` 前缀。 |
| `exclusiveGateway` | `id{Label}` | 条件分支会渲染到边标签上。 |
| `parallelGateway` | `id{{Label}}` | 并行拆分/汇聚使用双大括号形状。 |
| `subProcess` | `subgraph id["Subprocess: Label"]` | 子流程内部节点会渲染到对应子图里。 |

## 结构映射规则

- Mermaid 标识符会先做安全处理：非字母数字字符会变成 `_`，数字开头会补 `id_` 前缀，像 `end` 这样的保留字也会补 `id_`，并且整个图范围内的冲突都会追加数字后缀。
- `sequenceFlow` 会渲染成 `source --> target`。
- 条件分支会渲染成 `source -->|condition| target`。
- 作为边标签输出时，条件文本会做 Mermaid 安全转义，避免 `<`、`>`、`{`、`}`、`|` 等字符破坏语法。
- 声明为默认分支的 flow 只有在起点和终点节点都被保留到语义模型里时，才会以 `|default|` 的形式渲染出来。
- BPMN 的 lane 会渲染成 Mermaid `subgraph`，其安全 id 来自 `lane_<lane-id>`，可见标题显示为 `Lane: <lane name>`。
- 支持的 `subProcess` 内部节点会继承父级 subprocess id；如果这个 subprocess 位于某个 lane 中，它的子节点也会继承对应 lane id。
- 没有 lane 的顶层节点会渲染在 lane 子图之外。

## 报告章节

生成的 Markdown 报告始终包含以下章节：

- `# Summary`
- `# Mermaid Diagram`
- `# Mapping Summary`
- `# Fidelity Gaps And Warnings`
- `# Semantic Notes`

可选 CLI 参数会扩展报告内容：

- `--title`：在报告最前面添加一个顶层 Markdown 标题。
- `--include-ids`：追加 `# Source BPMN Node IDs` 章节，为每个已支持节点列出一条记录。
- `--strict`：如果本来会产生 warning，则直接让命令失败。

## 降级行为与保真限制

当前实现优先保留结构，其次把 Mermaid 不能干净表达的内容转成 warning 或语义说明。

- 不支持的 BPMN 节点类型会从语义模型中跳过，并记录到 warning。
- 指向被跳过节点的 `sequenceFlow` 也会被丢弃，并写入 warning。
- `collaboration`、`participant`、`messageFlow` 这类协作层结构不会被渲染，但会明确写入 fidelity warning。
- `extensionElements` 不会参与结构渲染，它们的子标签名称会汇总进 warning。
- Activiti、Camunda 等引擎特有属性，除非出现在 `extensionElements` 中，否则不会被单独渲染。
- BPMN DI 坐标、waypoint 和布局信息会被忽略，布局交给 Mermaid 自动排版。
- pool 和 participant 的视觉外观不会被渲染；当前只建模 process 以及其中的 lane。
- association、boundary event、timer event、businessRuleTask、callActivity 以及其他位于 process 树中的不支持结构，在带 id 时会走“不支持节点 warning”路径。

## 实际使用建议

- 把 Mermaid 图当成“可读的结构摘要”，不要把它当成 BPMN 的无损往返格式。
- 需要解释哪些内容被省略时，优先看 warning 章节。
- 需要解释条件流、默认流覆盖、lane 分组、subprocess 分组和扩展元素摘要时，优先看 semantic notes。
