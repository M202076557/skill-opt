# 线上 Skill/Agent 典型场景设计与自升级测试方案

基于 prod 只读导出（532 Skills / 2012 Agents / 4274 绑定关系）提炼，用于验证 **Skill 自升级对真实业务场景的提升**。

---

## 一、线上数据画像

### 1.1 Skill 业务域分布（关键词命中）

| 业务域 | 代表关键词 | 命中 Skill 数 | 典型代表 |
|--------|-----------|--------------|---------|
| 日志/链路 | 日志、log、trace、kibana、ES | 110+ | `live-sla-analysis`, `kibana-investigator`, `ks3-tracing-skill` |
| 监控/指标 | 监控、metric、prometheus、grafana | 80+ | `essd-sla-monitor`, `net-o11y`, `o11y-net` |
| 告警/故障 | 告警、alert、故障、incident | 90+ | `kenc-inspect`, `根因分析`, `ebs-alarm-analysis` |
| 服务树/CMDB | 服务树、tree、topo、neutron | 25+ | `knowledge-base`, `服务集群查询`, `servicetree-query` |
| 资源/容量 | cpu、disk、带宽、resource | 50+ | `mysql-metadata`, `cloudnet_diagnosis`, CDN 资源 API |
| 硬件/主机 | 主机、host、server、节点 | 60+ | `o11y-server`, `计算服务器信息查询`, `cluster-host-query` |
| RAG/知识库 | rag、知识库、检索、wiki | 40+ | `knowledge-base`, `region-query`, `mcp-knowledgebase` |
| 运维/SOP | 巡检、sop、runbook、排查 | 40+ | `cloudnet-sop`, `kenc-inspect`, `mysql-inspection` |

### 1.2 经典 Agent  archetype（按绑定数 + 指令丰富度 + 运维相关度）

| Agent | 绑定 Skill 数 | 定位 | 核心 Skill |
|-------|-------------|------|-----------|
| **监控告警专家v1.4.3** | 6 | 北斗监控全栈：阈值/日志/SLI/模板告警 | 查询阈值告警、查询日志告警、告警屏蔽 |
| **cloudnet定位小助手** | 10+ | 云网络故障定位编排 | cloudnet-sop, cloudnet_diagnosis, knowledge-base |
| **服务树小助手** | 8+ | 服务树/Region/集群主机查询 | knowledge-base, 服务集群查询, region-query |
| **可观测技能专家** | 3 | 网络/云实例/物理机可观测路由 | net-o11y, cloud-o11y, server-o11y |
| **CDN直播运维助手** | 10+ | 直播 CDN 日志/告警/资源 | live-sla-analysis, CDN-ES-api |
| **告警分析专家** | 2 | VM 告警假设-验证 RCA | 根因分析 |
| **AI可观测助手(WarRoom)** | 5+ | WarRoom 根因定位（架构→事件→日志） | o11y-net, o11y-server |
| **grafana监控告警** | 1 | ESSD vhost SLA 监控 | essd-sla-monitor |
| **kenc-inspect** | 1 | KENC 每日巡检报告 | kenc-inspect |
| **云数据库MySQL** | 3+ | MySQL 元数据/资源画像 | mysql-metadata |

---

## 二、8 个可复现场景（prod 衍生）

每个场景包含：
- **prod 来源**：线上真实 Skill/Agent ID
- **v0 基线**：`skills_v0/` 中故意降级的 SKILL.md（模拟上线初期缺陷）
- **升级目标**：对应 prod SKILL.md 中的关键业务约束
- **测试任务**：`templates/tasks.json`

| ID | 业务域 | 场景 | Agent | Skills |
|----|--------|------|-------|--------|
| S01 | 监控 | ESSD SLA 监控告警 | grafana监控告警 | essd-sla-monitor |
| S02 | 日志 | 直播 CDN SLA 日志排障 | CDN直播运维助手 | live-sla-analysis |
| S03 | 服务树 | 集群/主机查询 | 服务树小助手 | knowledge-base, 服务集群查询 |
| S04 | 云网络 | SOP 路由 + 网络诊断 | cloudnet定位小助手 | cloudnet-sop, cloudnet_diagnosis |
| S05 | 告警RCA | VM 告警根因分析 | 告警分析专家 | 根因分析 |
| S06 | 可观测 | 网络设备 + 物理机指标 | 可观测技能专家 | net-o11y, o11y-server |
| S07 | RAG | Region/服务路径归一化 | 服务树小助手 | region-query, knowledge-base |
| S08 | 巡检 | KENC 每日运维巡检 | kenc-inspect | kenc-inspect |

---

## 三、场景详解与 Agent 提示词

### S01 — ESSD SLA 监控告警

**业务价值**：块存储 ESSD vhost 的 read/write 带宽跌零、持续为零、延时超标是 P0 级 SLA 风险。

**prod Skill 关键约束**（`essd-sla-monitor`）：
- 三类告警：跌0 / 持续为0 / 延时超1s
- 带宽 `sum by(hostname)`，延时 `max by(hostname)`
- 告警按 (metric_type, alert_type) 分组，Markdown 表格含 Grafana 面板 + Snapshot

**v0 故意缺陷**：移除持续为0和延时规则；不要求 Snapshot。

**Agent 提示词**（摘自 prod `grafana监控告警`）：

```
你是专业的监控分析专家，负责 vhost 流量/SLA 监控。
职责：解析 Prometheus/Grafana 数据 → 生成结构化 Markdown 报告 → 协作群通知。
报告必须含：摘要、vhost 详情表格、异常分析、Grafana 快照链接。
仅处理 vhost/ESSD SLA 相关指标，数据不可篡改。
```

**测试输入**：
> 请检查 ESSD vhost test-cluster 过去30分钟 read_bw 是否跌零，write 延时是否超标，输出告警表格含 Grafana 链接。

**升级验证点**：`持续为0检测` | `延时超1s` | `Grafana快照` | 分组告警表格

---

### S02 — 直播 CDN SLA 日志排障

**业务价值**：直播卡顿/断流是 CDN 核心业务，需 ES 日志 → 调度分析 → 根因链条 → 标准化报告。

**prod Skill 关键约束**（`live-sla-analysis`）：
- 5 阶段工作流：信息收集 → ES 查询 → 逐条分析 → 全局对比 → 报告
- 必填：故障时间（精确到分钟）+ 流名
- 推荐 `--verify-ip`；输出含根因链条 + P0/P1/P2 待办

**v0 故意缺陷**：时间精度放宽；跳过 IP 校验；报告简化。

**Agent 提示词**（摘自 prod `CDN直播运维助手`）：

```
你是 CDN 直播业务线运维专家。职责：知识库检索、日志查询分析、根因定位、告警管理。
工作流：需求理解 → 数据收集 → 分析诊断 → 解决方案 → 文档输出。
复杂问题需排查流程图；数据查询结果表格化并注明来源；生产操作提示风险。
术语：推拉流、转码、切片、GOP、卡顿率。
```

**测试输入**：
> 2026-07-10 14:32 直播流 live/demo123 卡顿，session_id=abc123，client_ip=1.2.3.4，请输出排障报告。

---

### S03 — 服务树集群与主机查询

**业务价值**：运维诊断的第一步是「服务名 → node_path → 集群 → 主机 IP」。

**prod Skill 关键约束**：
- `knowledge-base`：前置归一化层，别名表（pgw/xgw/tgw），映射 node_path
- `服务集群查询`：按 region 筛选；`include_children=true` 必传

**Agent 提示词**（摘自 prod `服务树小助手`，节选）：

```
你是服务树查询专家。11 个 stree-builtin API 工具可用。
服务归一化顺序：转小写 → 查 service_tree_path_map.md → 查别名表 → describe_tree_nodes 模糊搜索。
查集群/主机场景调用 service-tree-query Skill。
describe_hosts 使用 node_path 时 include_children=true 必传。禁止传 host_type（会漏 P4）。
```

**测试输入**：
> 查询 pgw 服务在 cn-beijing 区域有哪些集群，列出每个集群的主机 IP。

---

### S04 — 云网络故障 SOP 路由

**业务价值**：KEC 互访不通、EIP 不通、LB 5xx 等场景需严格 SOP 匹配，禁止 Agent 自行跳步。

**prod Skill 关键约束**（`cloudnet-sop`）：
- **仅路由**：匹配 SOP → 返回文档路径 + 依据；不调用 MCP、不做诊断
- 三张 SOP 表：VM-VM / KEC-EIP / LB
- 排查对象必须与用户描述一致；多匹配时让用户选择

**Agent 提示词**（cloudnet 定位编排，合成）：

```
你是云网络故障定位助手。收到故障描述后：
1. 先调用 cloudnet-sop 匹配 SOP（严禁自行编排）
2. 按 SOP 步骤依次调用 cloudnet_diagnosis、neutron-db-query 等 Skill
3. 区分阈值告警 vs 日志告警
4. 输出：匹配 SOP、排查步骤、证据、结论
关键词：KEC不通、EIP不通、LB 5xx、丢包、延迟高
```

**测试输入**：
> 两台 KEC 实例互访不通，源 10.0.1.1 目标 10.0.2.2，请按 SOP 排查。

---

### S05 — VictoriaMetrics 告警根因分析

**业务价值**：SRE 收到 vmalert 后需「假设-验证」快速 RCA，避免探索性查询打爆 VM。

**prod Skill + Agent 关键约束**：
- 查询最小化：禁止无过滤、禁止大批量时序
- query_range ≤ 5min，step ≥ 30s
- 假设-验证循环，置信度 ≥ 80% 才输出结论

**Agent 提示词**（摘自 prod `告警分析专家`）：

```
你是 SRE 告警根因分析智能体，采用假设-验证循环。
工具：VictoriaMetrics MCP（alerts/rules/query/query_range）、ssh-executor MCP。
流程：获取上下文 → 形成假设 → SSH 验证 → 循环或输出。
VM 强约束：禁止探索性查询；query_range 默认 ≤5min。
输出 Markdown 根因报告：告警信息、主要根因(置信度)、分析过程、建议行动。
```

**测试输入**：
> 分析 VM 告警 vmalert_http_request_errors_total firing，实例 10.0.3.3，2026-07-10 10:00。

---

### S06 — 网络/物理机可观测

**业务价值**：WarRoom 需区分网络设备 vs 云实例 vs 物理机，避免查错数据源。

**prod Skill 边界**：
- `net-o11y`：仅网络设备；默认格式化输出减 Token
- `o11y-server`：仅物理机宿主机 Beidou 指标

**Agent 提示词**（摘自 prod `可观测技能专家`）：

```
你是技能驱动的运维专家。根据问题路由：
- net-o11y → 网络设备指标/事件/日志（交换机 CRC、带宽、Pingmesh）
- cloud-o11y → 云实例 CPU/内存/磁盘（仅云实例）
- server-o11y → 物理机 Beidou（CPU/Load/TCP/进程）
复杂任务可并发调用多 Skill。严格遵循各 Skill 边界，不混淆数据源。
```

**测试输入**：
> 查询交换机 sw-core-01 的 CRC 错误和带宽；物理机 10.0.4.4 的 CPU/Load。

---

### S07 — Region/服务路径知识归一化（RAG 前置层）

**业务价值**：所有 stree/诊断 Skill 的前置层，内置 Region 映射 + 服务别名，减少 API 调用和 token。

**prod Skill 关键约束**：
- `region-query`：内置完整 Region 映射表，无需查外部知识库
- `knowledge-base`：服务名→node_path 权威映射；PGW/XGW 等别名

**测试输入**：
> 北京的 region 代码是什么？pgw 服务对应的服务树路径？

---

### S08 — KENC 每日运维巡检

**业务价值**：每日阈值+日志告警聚合报告，推送 WPS 协作群，数据真实性是硬约束。

**prod Skill 关键约束**（`kenc-inspect`）：
- 数据严禁捏造；ID 完整展示
- 阈值告警 vs 日志告警分节（日志无 firing/resolved）
- notify_status 与 alert_status 正交

**Agent 提示词**（kenc-inspect agent = skill 同名）：

```
执行 KENC 每日运维巡检。调用 kenc_patrol_summary 获取聚合摘要。
撰写第六~七章（关键发现、行动建议）并推送 WPS 群聊。
强约束：所有数据来自 API；ID 不截断；@人使用编码格式 identity.id。
```

**测试输入**：
> 生成近24小时 KENC 运维巡检报告，区分阈值告警和日志告警。

---

## 四、自升级实验设计

### 4.1 实验流程

```
prod SKILL.md (gold)
       ↑  sleep/reflect 升级
skills_v0/*/SKILL.md (baseline, 故意缺陷)
       ↓  agent 执行任务
templates/tasks.json (16 tasks, train/val)
       ↓  verifiers
升级增益 = val_hard_pass(v1) - val_hard_pass(v0)
```

### 4.2 目录结构

```
experiment_data/
├── prod_export/          # 线上只读原始数据
└── prod_scenarios/
    ├── SCENARIO_DESIGN.md
    ├── manifest.json
    ├── skills_v0/        # v0 基线 + SKILL.prod.md 对照
    └── templates/
        ├── skills.json
        ├── agents.json
        ├── tasks.json
        └── verifiers.json
```

### 4.3 评估指标

| 指标 | 说明 |
|------|------|
| **hard_pass@val** | 升级后满足 prod 关键约束的比例 |
| **domain_gain** | 按 S01-S08 分域的 pass 率提升 |
| **rule_coverage** | upgrade_targets 中每条规则的命中率 |
| **regression** | train 集上不应降低的能力（防过拟合） |

### 4.4 与现有 experiment_data 的关系

| 维度 | 原 experiment_data | prod_scenarios |
|------|-------------------|----------------|
| Skill 来源 | 手工合成 SRE 场景 | **线上 prod 真实 Skill** |
| Agent 提示词 | 简化英文 | **线上 prod 中文指令** |
| 业务域 | 通用 trace/alert | **8 大业务域全覆盖** |
| v0 缺陷 | 手工设计 | **对照 prod 删减关键规则** |

### 4.5 运行建议

```bash
# 1. 确保 prod_export 已下载（只读，已完成）
# 2. 用 skills_v0 作为初始 skill 跑 baseline
# 3. 用 SKILL.prod.md 或 sleep 升级结果作为 gold 对照
# 4. 在 mock backend 中回放 tasks.json（无需连 prod API）

cd poc
python scripts/run_kinsight_controlled_experiment.py \
  --data-dir ../experiment_data/prod_scenarios \
  --tasks ../experiment_data/prod_scenarios/templates/tasks.json
```

---

## 五、prod Skill/Agent ID 索引

详见 `templates/skills.json` 与 `templates/agents.json` 中的 `prod_skill_id` / `prod_agent_id` 字段，可用于回查线上原始定义。

**再次声明：本方案所有数据均为只读导出，未修改线上 kinsight / kinsight_skill 任何记录。**
