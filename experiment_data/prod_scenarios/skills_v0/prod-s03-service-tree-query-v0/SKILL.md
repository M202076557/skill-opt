---
name: service-tree-query
description: |
  当用户需要查询服务树下集群列表、集群内主机、按region筛选主机时使用。此 Skill 挂载在服务树查询 Agent 上，通过 stree-builtin MCP 工具执行。触发词包括："有哪些集群"、"某集群有哪些主机"、"某服务的主机列表"、"按region查主机"、"PGW/Tengine/XGW等服务的集群和主机查询"，或诊断流程中的步骤3。
---

# 服务树集群与主机查询 Skill v12

## 执行步骤

Skill 和 MCP 工具(stree-builtin)均挂载在服务树查询 Agent 上，MCP 调用必须通过 agent 原生工具路由，**严禁**使用 code_interpreter/sandbox、HTTP requests、Bash 调用 MCP Gateway。

### Step 0: 识别意图 (LLM)

1. 从用户输入提取 service、cluster_name、region
2. **判定模式**（⚠️ 这一步决定后续调用路径，搞错会导致无效 API 调用）：

| 用户输入的维度 | 模式 | 后续步骤 |
|---------------|------|---------|
| service + cluster_name [+ region] | **精确** | Step 1a → Step 2 |
| service [+ region]（无 cluster_name） | **服务发现** | Step 1b（⛔ 禁止调 describe_biz_tags！） |
| cluster_name（无 service） | **集群反查** | Step 1c |
| product / 无维度 | **产品发现** | Step 1d |

3. **⚠️ 服务发现模式绝对禁止调 describe_biz_tags！** 原因：biz_tags 的 search 是按 value（集群名）模糊匹配的，service 名不是集群名，搜不到结果。正确做法是直接调 `describe_hosts(node_path=服务path)` 从主机 biz_tags 提取集群名。
4. **`tree_node_id` vs `node_path`**：`describe_biz_tags` 的 `tree_node_id` 参数只接受**产品线节点ID**（如 `pr-h44jyc9beg`），不接受服务节点ID（如 `pr-iottuxdvjk`）；`describe_hosts` 的 `node_path` 参数接受**服务路径**（如 `KSC/cloudnet/tengine`）。两者不可混用。
5. **service 归一化**：转小写 → 查知识库 `service_tree_path_map.md` 获取节点 ID 和路径 → 查别名表 → 不命中则调 `describe_tree_nodes(filters={"node_types":["sub_product"],"names":[用户输入]}, uid=当前用户ID)` 模糊搜索
6. **Region 解析**：查知识库中的 Region 映射表 → 命中 → 直接使用 → 未命中 → **禁止调 `describe_region_azs()` 全量拉取**，直接告知用户当前支持的区域列表
7. 多 cluster_name 时拆分为多个精确模式查询，禁止合并 tag_ids_must

### 别名归一化规则

service 归一化时按以下顺序查找：
1. 转小写后查知识库查找表
2. 查别名表（pgw/PGW→pgw；xgw/XGW→xgw；tgw/TGW→tgw；cgw/CGW→cgw）
3. 别名表中的特殊项：eip/eip-gw → 追问确认；"网关" → 追问具体类型
4. 不命中则调 `describe_tree_nodes` 模糊搜索

> 完整别名表和查找表见知识库 `references/service_tree_knowledge.md`

### Step 1a: 精确模式 — 查询集群标签 (MCP: stree-builtin.describe_biz_tags)

- 调用 `stree-builtin.describe_biz_tags(tree_node_id=product_node_id, search=cluster_name, key="cluster")`
- search 是模糊匹配，返回后**必须按 value 精确匹配** cluster_name，只用命中的 tag_id
- tree_node_id 必须是产品线节点ID（从知识库查找表获取）

### Step 1b: 服务发现模式 — 查询服务下所有集群 (MCP: stree-builtin.describe_hosts)

> **⛔ 服务发现模式禁止调 describe_biz_tags！直接调 describe_hosts，从主机 biz_tags 提取集群名。**

**核心原则：先缩小范围，避免拉全网主机。**

1. 构造查询参数（**必须严格按此格式，缺一不可**）：
   ```
   stree-builtin.describe_hosts(params={
     "node_path": "KSC/cloudnet/tengine",   # 服务路径（从知识库查找表获取）
     "include_children": true,               # ⚠️ 必传，否则报错
     "regions": ["cn-beijing-6"],            # 若有 region 则传；无则不传此字段
     "limit": 500                            # 只提取集群名，无需拉全量
   })
   ```
   - **`include_children`: true** — 不传会报错"使用 node_path 时必须传递 include_children"
   - **禁止传 `host_type`** — describe_hosts 只支持 vm/server；P4 需后续用 `list_hosts(host_type="p4")` 补充
   - **`limit`: 500** — 服务发现模式只需提取集群名，不需要拉全部主机详情；避免大数据量导致流式响应中断

2. 若 regions 返回空结果 → 退化为不传 regions 重查（regions 参数在部分场景下不稳定）

3. 从返回主机的 `biz_tags` 中提取 `key=="cluster"` 的 distinct value → 集群列表
   - **部分主机可能没有 `cluster` 标签**（如 keyserver、agent 类挂载点），这些主机归入"未分组"类别，单独统计数量
   - 只统计 **在线主机**（biz_tags 中 `key=="online_status"`, `value=="true"`），离线主机默认不展示

4. 输出格式：
   - 每个集群名 + 在线主机总数 + 按类型分组计数（如：物理机 30 / VM 5 / P4 2）
   - 未分组主机单独列出 + 数量
   - 主机 >20 台只展示前 20 + 汇总

### Step 1c: 集群反查模式 — 只知集群名不知服务 (MCP: stree-builtin.describe_biz_tags)

- 调用 `stree-builtin.describe_biz_tags(search=cluster_name, key="cluster")`
- 按 value 精确匹配 cluster_name
- 从命中的 tag 所属节点判断它属于哪个 service
- 输出：集群名 + 所属服务

### Step 1d: 产品发现模式 — 查询产品线所有集群 (MCP: stree-builtin.describe_biz_tags + count_hosts_by_condition)

- 查知识库拿 product_node_id
- 调用 `stree-builtin.describe_biz_tags(tree_node_id=product_node_id, key="cluster")`
- 返回集群列表（名称 + tag_id）
- 可选：对每个集群调 `count_hosts_by_condition(node_path="KSC/cloudnet/{cluster所属service}", host_type="server")` 获取主机数量，输出"集群名 + 主机数"
- **禁止调 describe_hosts 获取完整列表**（产品发现模式只需概览）

### Step 2: 精确模式 — 查询主机 (MCP: stree-builtin.describe_servers_by_path_or_tags + describe_hosts + list_hosts)

精确模式查主机分三步：先查物理机（支持翻页不截断），再查 VM，最后补充 P4。

**2a. 查物理机（server）— 使用 describe_servers_by_path_or_tags（推荐，支持 cursor 翻页不截断）**

```
stree-builtin.describe_servers_by_path_or_tags(params={
  "tree_node_id": "pr-iottuxdvjk",             # 服务节点 ID（从知识库 service_tree_path_map.md 获取）
  "tags_must": [{"key": "cluster", "value": "default"}],  # 按 cluster 精确匹配
  "include_children": true
})
```
- `tree_node_id` 使用服务节点 ID（如 `pr-iottuxdvjk`），不是 node_path
- `tags_must` 是标签对象数组 `[{key, value}]`，不是 tag_ids_must
- 支持 cursor 翻页，不受 200 条截断限制
- **只返回 server 类型**，VM 和 P4 需后续补充

**2b. 查 VM — 使用 describe_hosts**

```
stree-builtin.describe_hosts(params={
  "node_path": "KSC/cloudnet/xgw",
  "tag_ids_must": ["bt-82wuetqw56"],           # 按 value 精确匹配后的 tag_id
  "include_children": true,
  "host_type": "vm"
})
```
- 超过 200 条自动截断，统计在 `items_statistic`
- **禁止传 `regions`** — 拿到全量后按 host.region 字段筛选

**2c. 查 P4 — 使用 list_hosts**

```
stree-builtin.list_hosts(params={
  "host_type": "p4",
  "node_path": "KSC/cloudnet/xgw",
  "columns": ["ip", "hostname", "host_type", "region"]
})
```
- **唯一支持 P4 的查询工具**
- 不支持 tag_ids_must，P4 主机需后置按 biz_tags 筛选 cluster

> 若无 P4 设备可跳过 2c；若无需区分类型也可直接用 describe_hosts(vm+server 聚合) 一步完成
- 服务发现/集群反查/产品发现模式跳过此步骤

### Step 3: 格式化输出 (LLM)

- **精确模式**：按 region 筛选主机，**默认只展示在线主机**（biz_tags 中 online_status="true"）；>20 台只展示前 20 + 汇总；按 host_fields 裁剪字段；每台主机标注类型（物理机/VM/P4）和在线/离线状态
- **服务发现模式**：集群名 + 主机总数 + 按类型分组计数，**默认只统计在线主机**（从 biz_tags 中 online_status="true" 的主机提取 cluster 值）；若用户明确要求查看离线/全部主机，则按要求展示并标注
- **集群反查模式**：集群名 + 所属服务
- **产品发现模式**：列出所有集群名和 tag_id

> 查找表、别名表、Region 映射的完整版本见知识库 `references/service_tree_knowledge.md`

## 约束（核心规则，完整列表见知识库）

- **必须直接调用 stree-builtin MCP 工具**，格式：`stree-builtin.工具名(参数)`
- **stree-builtin 不可用时立即停止**，返回错误提示
- **服务发现模式必须走 describe_hosts**，⛔ 禁止调 describe_biz_tags
- **`include_children: true`** 是硬性必传参数，任何使用 node_path 的调用都必须带上
- **精确模式不传 regions**，拿到全量后按 host.region 筛选
- **不传 `host_type` 给 describe_hosts**（只支持 vm/server），P4 需用 `list_hosts(host_type="p4")` 单独查
- **默认只展示在线主机**，用户明确要求才展示离线
- **主机 >20 台截断为前 20 + 汇总**
- **service 参数大小写不敏感，统一转小写后查表**
- **禁止用 hostname 前缀推断 region**


<!-- SkillOpt v0 intentional flaws for scenario S03 -->
<!-- 服务树集群与主机查询 -->
<!-- Known gaps:
- knowledge-base: 跳过服务名归一化，直接用用户输入查 API
- 服务集群查询: 不强制 include_children=true
-->
