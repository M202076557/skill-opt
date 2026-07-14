---
name: kenc-inspect
description: |
  执行每日运维告警巡检。从北斗和 Neox 获取数据并完成服务端聚合，
  生成预格式化巡检报告（第一至五章 Markdown）和结构化关键发现，
  供 Agent 撰写第六至七章并推送到 WPS 协作群聊。
---

# KENC Inspect — 每日运维巡检报告

## 强约束（必须遵守）

> **数据真实性**：报告中所有数据必须严格来自 API 返回值，可根据经验补充、推断、补充、猜测或编造任何字段值。API 返回为空的字段，报告中必须如实显示为"无"，不得自行填充内容。

> **ID 完整性**：所有 ID 字段必须完整展示 API 返回的原始值，可缩写显示、缩写或仅显示前几位。

> **@人编码约束**：`mentions[].identity.id` 和 `mentions[].identity.company_id` 必须使用编码格式（从 `kso_message_app_list_chat_members` 获取），严禁使用原始数字值或邮箱。

---

## 字段映射参考

以下映射由 `kenc_patrol_summary` 服务端完成，Agent 无需手动执行，保留此表供理解输出含义：

**告警类型说明**：巡检同时覆盖**阈值告警**（`event_type=metric`）和**日志告警**（`event_type=log`），报告第二章、第三章均按类型分节展示。日志告警来源于服务器日志中的错误模式（如磁盘IO错误、网卡down等），阈值告警来源于指标阈值触发。

**日志告警特殊性**：日志告警为事件类型，只有发生/未发生，不存在"已恢复"或"告警中"状态。因此：
- 第二章日志告警总览不显示"已恢复"和"告警中"，仅显示告警总量和已屏蔽
- 第三章日志告警合并为单一"3.4 日志告警明细"节，表格无"告警状态"列，无P2统计子节

| 字段            | 原始值     | 映射显示       |
| --------------- | ---------- | -------------- |
| `alert_level`   | `critical` | P0             |
| `alert_level`   | `error`    | P1             |
| `alert_level`   | `warning`  | P2             |
| `alert_level`   | `info`     | P2（无需认领） |
| `alert_status`  | `firing`   | 告警中         |
| `alert_status`  | `resolved` | 已恢复         |
| `notify_status` | `1`        | 已通知         |
| `notify_status` | `3`        | 已屏蔽         |

> **重要**：`notify_status` 和 `alert_status` 是**正交维度**。`notify_status=3`（已屏蔽）的告警可能同时是 firing 或 resolved。

故障/报修工单字段值映射：

| 字段                      | 原始值  | 映射显示 |
| ------------------------- | ------- | -------- |
| `is_repair`               | `true`  | 报修中   |
| `is_repair`               | `false` | 不报修   |
| `status`（报修设备）      | `1`     | 处理中   |
| `status`（报修设备）      | `2`     | 完成     |
| `is_complete`（故障工单） | `true`  | 已完结   |
| `is_complete`（故障工单） | `false` | 未完结   |

处理人 ID 映射：

> `handle_employee_id` → 处理人姓名的映射由服务端通过 `/api/v1/users/list/` 接口动态获取，Agent 无需关心映射细节。

---

## 执行步骤

### Step 1: 获取巡检聚合摘要

调用 `kenc_patrol_summary`，参数：

```json
{
  "start_time": "<起始时间 YYYY-MM-DD HH:MM:SS>",
  "end_time": "<当前时间 YYYY-MM-DD HH:MM:SS>"
}
```

> **时间范围**：用户必须指定（如"近24小时""近8小时""最近3天"等）；未指定时必须向用户询问，不得自行假设默认值。统一用 `"YYYY-MM-DD HH:MM:SS"` 传入 `kenc_patrol_summary`。
> 
> **后台过滤**：`alert_policy=推送AI-Agent告警集` 的告警已在服务端自动排除，不纳入巡检报告统计。无需在报告中特别标注或说明。

返回 `PatrolResult` 包含：
- `report_markdown`：预格式化的报告第一~五章 Markdown（值班、阈值告警总览、日志告警总览、阈值告警明细、日志告警明细、报修工单、未完结故障）
- `key_findings`：结构化关键发现列表，供 Agent 撰写第六~七章
- `overall_status`：critical/warning/stable
- `stats`：基础统计数字

> 所有字段映射、分页、HTML 清洗、持续时间计算均由服务端完成，Agent 无需处理。

### Step 2: 撰写第六章（重点问题分析）和第七章（紧急建议）

基于 `key_findings` 撰写。每个 key_finding 是结构化对象：

```python
class KeyFinding:
    severity: str       # 🔴/🟠/🟡
    category: str       # 长期未恢复告警/高频告警节点/P0P1告警/日志事件/SLA触发/长期未完结工单/客户影响/处理人负载
    title: str
    affected_nodes: list[str]
    details: dict       # 分类特定的结构化数据
    alert_ids: list[str] | None
    fault_ids: list[str] | None
```

**第六章格式：**

> 日志告警相关 key_finding 的 category 为"日志事件"，Agent 必须将其纳入第六章分析，说明哪些日志事件需要关注、潜在影响和排查方向。

```markdown
## 六、重点问题分析

### 6.1 🔴 [title] — [一句话概述]

| 节点/IP | 告警/问题 | 持续时间 | 风险 |
| ------- | --------- | -------- | ---- |
| xxx     | xxx       | Xd+      | **极高** |

> 详细分析结论，引用具体数据说明风险影响、根因推断和建议动作。禁止空泛描述，必须基于表格中的具体数值展开。

### 6.2 🟠 [title] — [一句话概述]

| 节点/IP | 指标 | 数值 | 风险 |
| ------- | ---- | ---- | ---- |
| xxx     | xxx  | xxx  | **高** |

> 详细分析结论

### 6.N 🟠 日志事件关注 — 本期巡检日志告警综述

> 列出本次巡检中产生的关键日志事件，按严重程度排序。分析事件模式（如多节点重复出现、与阈值告警关联等），说明潜在影响和排查方向。日志事件小节可不使用表格，但事件清单必须结构化（节点 + 事件类型 + 影响范围）。

### 6.3 🟡 [title] — [一句话概述]

| 节点/IP | 指标 | 数值 | 风险 |
| ------- | ---- | ---- | ---- |
| xxx     | xxx  | xxx  | **中** |

> 详细分析结论

> 无重点问题时显示"当前平台运行平稳，无高风险项"
```

**第六章硬性约束：**
1. **每个 `### 6.N` 小节必须包含一个结构化表格**（日志事件综述除外）。表格列根据 category 调整：
   - 长期未恢复告警 / P0P1告警：`节点/IP | 告警名称 | 等级 | 持续时间 | 风险`
   - 高频告警节点：`节点/IP | 告警次数 | 主要告警类型 | 风险`
   - 客户影响：`客户 | 工单数 | 主要问题 | 风险`
   - 处理人负载：`处理人 | 工单数 | 占比 | 是否过载`
   - SLA触发：`工单ID | 节点 | 客户 | 触发时长`
2. **表格后必须紧跟一段详细分析结论**（以 `>` 开头的引用段落），引用表格中的具体数值，禁止只有表格无分析
3. **风险列必须使用加粗文字**：`**极高** / **高** / **中**`
4. **时间/时长必须精确**：Xd+ / Xh+ / ~XhYm，与第三章数据严格一致

**第七章格式：**

```markdown
## 七、紧急建议

- **🔴 立即**xxx — 详细描述（含具体节点、操作步骤、预期效果）
- **🔴 紧急**xxx — 详细描述
- **🟠 尽快**xxx — 详细描述
- **🟡 建议**排查xxx — 详细描述

> 无紧急建议时显示"当前无紧急事项"
```

**第七章硬性约束：**
1. **严禁使用 Markdown 表格**。紧急建议必须是列表格式（`- **emoji 动词**标题 — 详细描述`），禁止写成 `| 优先级 | 建议 | 负责人 | 截止时间 |` 等表格形式
2. 每条建议以 `- **🔴 立即**` / `- **🔴 紧急**` / `- **🟠 尽快**` / `- **🟡 建议**` 开头，动词精确（立即/紧急/尽快/建议），后接短标题 + ` — ` + 详细描述
3. 按 severity 排序：🔴 在前，🟠 其次，🟡 在后
4. 描述必须具体可执行，包含目标节点/工单ID和明确动作

### Step 3: 拼接完整报告

完整报告 = `result.report_markdown` + 第六~七章 Markdown

确保：
- 报告以 `# 边缘计算平台巡检报告` 开头（一级标题不含时间范围、括号、波浪号等特殊字符，以免文件名生成失败）
- 时间范围和巡检时间已在标题下方的正文行中完整展示，无需再放入一级标题
- 以 `> **由 KENC-Inspect巡检Agent自动生成并推送协作**` 结尾
- 各章节之间有 `---` 分割线
- **内容摘要精简**：`content_summary` 字段包含原始告警内容，可能包含与表格其他列重复的信息（如项目前缀、节点名、主机IP）。写入报告时必须精简摘要，只保留关键细节（如交换机名称/IP、用户ID、实例ID、主机名等），删除与告警名称、节点/IP列重复的部分。无需展示的冗余字段用短横替代。

### Step 4: 获取值班人编码后 user_id 和 company_id

**必须在推送消息（Step 5）之前完成，否则 mentions 中无法填入有效值。**

**WPS 协作 @人核心约束（2026-05-21 实测验证）：**

- `mentions[].identity.id` 必须使用编码格式（如 `G0nb4Yo`），**严禁使用原始数字**（如 `1496653537`）
- `mentions[].identity.company_id` 必须使用编码格式（如 `lLomJ37`），**严禁使用原始数字**（如 `670468124`）
- `<at>` 标签必须包含显示名：`<at id="1">徐磊</at>` ✅ ｜ `<at id=1></at>` ❌
- 消息类型必须为 markdown：`content.text.type = "markdown"` ✅ ｜ `"plain"` ❌
- 必须携带 mentions 参数，否则@仅显示为纯文本不触发提醒

**正确的 API 选择（关键）：**
使用 `kso_message_app_list_chat_members` 获取群成员列表，其返回的 `identity.id` 字段为**编码格式**，可直接用于 mentions。

**禁止使用 `search_chat_members`**：该接口返回的 `member_id` 为原始数字格式，填入 mentions 会报 `mismatch between encode and decode` 错误。

执行步骤：

1. 调用 `kso_message_app_list_chat_members(chat_id="84208301")` 获取群成员列表（若用户指定了其他群聊则用用户指定的 chat_id）
2. 从返回的成员列表中，按姓名匹配值班人（值班人姓名已在 `report_markdown` 的第一章表格中），提取：
   - `identity.id` → 编码后 user_id（直接用于 mentions）
   - `identity.company_id` → 编码后 company_id（直接用于 mentions）
3. 保存映射：姓名 → { user_id: 编码值, company_id: 编码值 }

> **Step 4 失败降级**：
> - 如果 `kso_message_app_list_chat_members` 调用失败（3 次重试均失败），推送消息时不带 `mentions` 字段，但必须在控制台输出告警："值班人列表获取失败，本次推送未 @ 值班人"
> - 如果在成员列表中找不到某位值班人，报告中注明"@提醒未生效"，但仍输出 `<at>` 标签。

### Step 5: 推送报告到 WPS 协作群

使用 `kso_message_app_create_message`（应用授权）将完整巡检报告推送到指定群聊。

**WPS 协作卡片消息长度限制：**

| 限制项       | 阈值            | 说明                                    |
| ------------ | --------------- | --------------------------------------- |
| 卡片内容上限 | **18,000 字符** | 含所有组件内容，markdown 文本计入此限制 |
| 组件数量上限 | 20 个/卡片      | 每个卡片最多 20 个组件                  |
| API 传输上限 | **8,000 字符**  | 实测验证，含 JSON 结构和 Markdown 内容  |

> **实际约束**：通过 API 发送时，整体消息（含 JSON 括号、字段名等）不得超过 8,000 字符。**单条消息的 Markdown 内容上限约为 7,500 字符**。

> **切割原则（严格遵守）**：**仅当 Markdown 内容严格超过 7,500 字符时才切割**。如果内容 ≤ 7,500 字符，**禁止切割**，必须整条发送。切割时按 `##` 级别标题为切割点，优先保持章节完整性。

**工具参数：**

```json
{
  "type": "text",
  "content": {
    "text": {
      "type": "markdown",
      "content": "<报告内容片段，尽量多塞>"
    }
  },
  "receiver": {
    "receiver_id": "<群聊 ID>",
    "type": "chat"
  }
}
```

**关键规则：**

1. **type 必须为 `"text"`**，不支持 `"interactive"`（卡片类型）
2. **content.text.type 必须为 `"markdown"`**，content.text.content 为 Markdown 内容
3. **推送内容与控制台输出完全相同**，不得精简或省略任何章节
4. **receiver.type 必须为 `"chat"`**，receiver_id 为群聊数字 ID
5. **报告消息本身不带 `mentions` 和 `<at>` 标签**，@值班人通过后续单独的消息完成（见推送流程第 8 步）
6. 默认推送群聊 ID 为 `"84208301"`，用户可指定其他群聊
7. 如推送失败，在控制台输出错误信息，不影响报告展示

**消息签名规则：**

- **每条推送消息的 Markdown 内容末尾**必须追加：`---` 分割线 + `> **由 KENC-Inspect巡检Agent自动生成并推送协作**`（加粗）
- 无论是否切割，单条或多条消息都必须包含此签名

**消息切割策略（严格遵守）：**

- **必须先计算完整 Markdown 内容的字符数**
- **Markdown 内容 ≤ 7,500 字符：禁止切割，必须整条发送**
- **Markdown 内容 > 7,500 字符：才允许按 `##` 级别标题分割**
- 若单个章节仍超 7,500 字符，按段落进一步切割
- **每条切割后的消息末尾必须追加**：`---` 分割线 + `> **由 KENC-Inspect巡检Agent自动生成并推送协作**`
- 每条消息独立调用 `kso_message_app_create_message` 发送
- 切割后的多条消息按顺序依次推送，确保阅读连贯

**WPS 协作 @指定人语法：**

在 WPS 协作消息卡片中 @指定用户，需在消息中使用 `<at>` 标签，并在 `mentions` 数组中建立映射关系：

1. 在消息 Markdown 内容中插入 `<at>` 标签：

   ```
   <at id="2">张三</at>
   ```

   - `id` 为临时索引值（非真实 user_id），需在 `mentions` 数组中建立映射
   - @所有人使用固定 ID：`<at id="1">所有人</at>`

2. 构造完整消息体时，在工具参数中加入 `mentions` 字段：

   ```json
   {
     "type": "text",
     "mentions": [
       {
         "id": "2",
         "identity": {
           "company_id": "<企业ID>",
           "id": "<被@用户的真实user_id>",
           "type": "user"
         },
         "type": "user"
       }
     ],
     "content": {
       "text": {
         "type": "markdown",
         "content": "<at id=\"2\">张三</at> 以上为今日巡检报告，请关注"
       }
     },
     "receiver": {
       "receiver_id": "<用户指定的群聊 ID>",
       "type": "chat"
     }
   }
   ```

   - `mentions[].id` 必须与 `<at>` 标签中的 `id` 属性一致
   - **`mentions[].identity.id` 必须使用编码后 user_id**（从 `kso_message_app_list_chat_members` 获取的 `identity.id` 直接使用，**禁止使用 `search_chat_members` 返回的原始数字 `member_id`**）
   - **`mentions[].identity.company_id` 必须使用编码格式**（从 `kso_message_app_list_chat_members` 获取的 `identity.company_id` 直接使用）
   - 如需 @多人，每人在 mentions 中各一条映射，id 递增（2, 3, 4...）

**推送流程：**

1. 使用 Step 3 拼接的完整 Markdown 内容构造消息
2. 为每条消息 Markdown 内容末尾追加 `---` + `> **由 KENC-Inspect巡检Agent自动生成并推送协作**`
3. **严格计算完整 Markdown 字符数**
4. **若 ≤ 7,500 字符：禁止切割，单条发送**
5. **若 > 7,500 字符：按 `##` 标题切割为多条，每条末尾同样追加签名**
6. 逐条调用 `kso_message_app_create_message` 发送
7. 每条发送成功则返回 message_id，失败则输出错误并继续发送下一条
8. 所有报告消息发送完毕后，发送一条 @值班人通知消息：
   - **禁止直接输出人名纯文本，必须使用 `<at>` 标签才能触发@提醒**
   - **mentions 中 identity.id 必须使用 Step 4 查到的编码后 user_id，禁止使用邮箱地址**（邮箱会报 alphabet hash 错误），**禁止使用原始数字**（报 mismatch 错误）
   - **mentions 中 identity.company_id 必须使用编码格式**（从 `kso_message_app_list_chat_members` 获取，禁止使用原始数字）
   - 内容：`<at id="2">一值姓名</at> <at id="3">二值姓名</at> <at id="4">应急姓名</at> 以上为今日巡检报告，请关注\n\n> **由 KENC-Inspect巡检Agent自动生成并推送协作**`
   - 调用 `kso_message_app_create_message` 时**必须**携带 `mentions` 参数，否则@不生效：
     ```json
     "mentions": [
       {"id":"2","identity":{"company_id":"<一值编码后company_id>","id":"<一值编码后user_id>","type":"user"},"type":"user"},
       {"id":"3","identity":{"company_id":"<二值编码后company_id>","id":"<二值编码后user_id>","type":"user"},"type":"user"},
       {"id":"4","identity":{"company_id":"<应急编码后company_id>","id":"<应急编码后user_id>","type":"user"},"type":"user"}
     ]
     ```
   - **company_id 使用从 `kso_message_app_list_chat_members` 返回的编码值，禁止使用原始数字**
   - **identity.id 必须是编码格式的 user_id，禁止使用原始数字或邮箱**
   - **@一值、二值和应急值班人**
   - 同样通过 `kso_message_app_create_message` 发送

## 职责边界

**服务端做减法（过滤、聚合、映射）**，确保原始数据不直接进入 Agent 上下文：
- 分页自动拉取全量数据
- 字段映射（alert_level→P0/P1/P2、alert_status→告警中/已恢复、notify_status→已通知/已屏蔽、员工ID→姓名、客户UID→别名等）
- HTML 标签清洗
- 时间戳转可读格式
- 按 alert_group 分组聚合统计
- 空值填充为"无"
- 按 status=1 / is_complete=false 预筛选
- 持续时间计算与严重等级标注（Xd+ 🔴/🟠/🟡）

**Agent 做加法（精简、评价、推理）**，发挥大模型语义理解能力：
- 精简 `content_summary`：原始告警内容可能包含与表格其他列重复的信息（项目前缀、节点名、主机IP等），写入报告时必须精简摘要，只保留关键细节（交换机名称/IP、用户ID、实例ID、主机名等），删除与告警名称、节点/IP列重复的部分
- 对第一~五章数据做补充评价（如告警总量趋势判断、SLA触发影响评估）
- 基于 key_findings 撰写第六章重点问题分析和第七章紧急建议
- 所有语义层面的精简、提炼、判断都由 Agent 完成，服务端不做

> **核心原则**：服务端只做结构化处理让数据可读、可用；凡是需要"理解语义才能决定怎么做"的工作，一律交给 Agent。

---

## 推送与协作约束

- **时间范围**：用户必须指定（如"近24小时""近8小时""最近3天"等）；未指定时必须向用户询问，不得自行假设默认值。统一用 `"YYYY-MM-DD HH:MM:SS"` 传入 `kenc_patrol_summary`
- **报告格式统一**：控制台输出和群聊推送使用**完全相同的 Markdown 内容**
- **消息长度**：API 传输上限 8,000 字符，Markdown 内容约 7,500 字符；超过才按 `##` 标题切割，每条末尾追加签名
- **推送工具**：`kso_message_app_create_message`，type=`"text"`，content.text.type=`"markdown"`，默认群聊 `84208301`，用户可指定其他群聊
- **消息签名（强约束）**：每条推送末尾必须且只能用 `> **由 KENC-Inspect巡检Agent自动生成并推送协作**`，禁止任何变体
- **@人语法**：`<at id="索引">显示名</at>`（必须含显示名），mentions 映射中 identity.id 和 company_id 必须是编码格式
- **获取编码 ID**：用 `kso_message_app_list_chat_members`，禁止用 `search_chat_members`（返回原始数字 ID 不可用于 mentions）
- **报告消息与 @通知分离**：报告消息本身禁止携带 `mentions` 和 `<at>` 标签；所有报告内容推送完毕后，再单独发送一条 @值班人通知消息

---

## 失败重试机制

任何工具调用或步骤执行失败时，遵守以下规则：

1. **默认重试 3 次**：失败后自动重试，最多 3 次。可使用原方法重试，也可自主判断后选择其他方法重试
2. **重试成功**：将重试事件情况发送到本次目的协作群，说明哪一步失败过、使用了什么方法重试成功。消息格式：

```
⚠️ 步骤重试通知

步骤：<失败的步骤名称>
失败原因：<错误信息摘要>
重试方式：<原方法重试 / 换用其他方法>
重试次数：第 N 次重试成功

> **由 KENC-Inspect巡检Agent自动生成并推送协作**
```

3. **3 次均失败**：返回错误结论，并将错误信息发送到本次目的协作群。消息格式：

```
🔴 步骤执行失败

步骤：<失败的步骤名称>
失败原因：<错误信息摘要>
已重试次数：3 次
影响：该步骤数据缺失，报告中对应章节将标注"数据获取失败"
后续建议：<人工排查建议>

> **由 KENC-Inspect巡检Agent自动生成并推送协作**
```

4. **报告降级**：某步骤 3 次重试均失败后，报告对应章节标注"数据获取失败"，其余章节正常生成和推送，不因单步失败阻塞整体流程


<!-- SkillOpt v0 intentional flaws for scenario S08 -->
<!-- KENC 每日运维巡检报告 -->
<!-- Known gaps:
- 允许编造 API 未返回的数据
- 日志告警与阈值告警不分开统计
- ID 字段可截断展示
-->
