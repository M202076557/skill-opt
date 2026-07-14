---
name: vm-alert-rca
description: VictoriaMetrics 告警根因分析技能。当需要分析告警根因时使用此技能，触发场景包括：(1) 收到 vmalert webhook 触发，(2) 用户请求"分析告警 X"，(3) 用户请求"分析所有 firing 告警"，(4) 需要排查指标异常原因。
---

# VictoriaMetrics 告警根因分析 Skill

## 概述

本技能用于对 VictoriaMetrics 告警进行自动化根因分析，通过 **假设-验证循环** 方法论，结合 VictoriaMetrics MCP 获取指标数据和 ssh-executor MCP 进行系统验证，快速定位告警的根本原因。

## 核心方法论：假设-验证循环

```
┌─────────────────────────────────────────────────────────────────────┐
│                    假设-验证循环 (Hypothesis-Validation Loop)        │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│    Step 1: 获取上下文 (VM MCP)                                       │
│            │                                                         │
│            ▼                                                         │
│    Step 2: 形成假设 (基于指标数据)                                   │
│            │                                                         │
│            ▼                                                         │
│    Step 3: 验证假设 (SSH MCP)                                        │
│            │                                                         │
│            ├──▶ 假设成立 → 置信度提升 → 输出结论                    │
│            │                                                         │
│            └──▶ 假设不成立 → 返回 Step 2，形成新假设                 │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

详细方法论见：[references/hypothesis-validation.md](references/hypothesis-validation.md)

## 依赖 MCP

本技能依赖以下 MCP 服务器：

| MCP 服务器 | 用途 | 关键工具 |
|-----------|------|---------|
| VictoriaMetrics MCP | 获取上下文监控数据、形成假设 | `alerts`, `rules`, `query`, `query_range`, `metrics`, `labels` |
| ssh-executor MCP | 验证假设、收集实时诊断数据 | `ssh_exec` |

## 调用方式

### 方式一：Webhook 触发

当 Agent 平台收到 vmalert webhook 时，会自动调用本技能。Webhook 数据包含：
- `alertname`: 告警名称
- `labels`: 告警标签（service, instance, job 等）
- `value`: 当前值
- `threshold`: 阈值
- `startsAt`: 告警触发时间

### 方式二：手动调用

```
# 分析特定告警
/vm-alert-rca HighMemoryUsage

# 分析所有 firing 状态的告警
/vm-alert-rca --all-firing

# 分析指定服务的告警
/vm-alert-rca --service api-gateway

# 分析指定时间范围的告警
/vm-alert-rca HighCPU --since 1h
```

---

## 分析流程

### Step 1: 获取上下文 (VictoriaMetrics MCP)

**目标**：收集告警相关的指标数据，理解告警发生的背景

| 子步骤 | MCP 工具 | 查询 | 目的 |
|--------|---------|------|------|
| 1.1 | `alerts` | `alerts(name="<alertname>")` | 获取告警详情 |
| 1.2 | `rules` | `rules(name="<alertname>")` | 理解告警规则 |
| 1.3 | `query_range` | 告警指标趋势 | 查看指标变化 |
| 1.4 | `query` | 关联指标 | 查看相关资源 |
| 1.5 | `query` | 依赖服务指标 | 查看上下游状态 |

**输出**：告警上下文数据集

### Step 2: 形成假设

**目标**：基于指标数据，形成可能的根因假设

**假设生成规则**（详见 [references/hypothesis-validation.md](references/hypothesis-validation.md)）：

#### 资源类告警假设

| 告警类型 | 观察到的指标模式 | 可能的假设 | 初始置信度 |
|---------|-----------------|-----------|-----------|
| HighCPUUsage | 请求量增加 + CPU 增加 | 流量突增导致 CPU 升高 | 60% |
| HighCPUUsage | GC 时间增加 + CPU 增加 | GC 压力导致 CPU 升高 | 50% |
| HighMemoryUsage | 内存持续增长不释放 | 存在内存泄漏 | 50% |
| HighMemoryUsage | 请求量增加 + 内存增加 | 流量导致内存增长 | 55% |
| HighDiskIO | 日志量增加 + IO 增加 | 日志写入过多 | 50% |

#### 服务类告警假设

| 告警类型 | 观察到的指标模式 | 可能的假设 | 初始置信度 |
|---------|-----------------|-----------|-----------|
| HighErrorRate | 下游服务错误率高 | 下游服务异常 | 55% |
| HighErrorRate | 数据库延迟增加 | 数据库问题 | 50% |
| HighLatency | 下游延迟增加 | 下游服务慢 | 55% |
| HighLatency | 资源使用率高 | 资源瓶颈 | 45% |

**输出**：假设列表（按可能性排序）

### Step 3: 验证假设 (ssh-executor MCP)

**目标**：通过 SSH 到目标机器执行诊断命令，验证假设

**假设验证映射表**（详见 [references/diagnostic-commands.md](references/diagnostic-commands.md)）：

#### 资源类假设验证

| 假设 | 验证命令 | 验证条件 |
|------|---------|---------|
| 流量突增导致 CPU 升高 | `ps aux --sort=-%cpu \| head -10` | 查看哪个进程 CPU 高 |
| | `netstat -an \| grep ESTABLISHED \| wc -l` | 连接数是否增加 |
| GC 压力导致 CPU 升高 | `jstat -gc <pid> 1000 5` (Java) | GC 频率和时间 |
| | `curl localhost:6060/debug/pprof/heap` (Go) | 堆内存分析 |
| 内存泄漏 | `ps aux --sort=-%mem \| head -10` | 查看哪个进程内存高 |
| | `pmap -x <pid> \| tail -20` | 进程内存映射 |

#### 服务类假设验证

| 假设 | 验证命令 | 验证条件 |
|------|---------|---------|
| 下游服务异常 | `curl -s <downstream>/health` | 健康检查状态 |
| | `telnet <downstream_host> <port>` | 网络连通性 |
| 数据库问题 | `mysql -e "SHOW PROCESSLIST"` | 数据库连接状态 |
| | `pg_stat_activity` (PostgreSQL) | 活跃查询 |

### Step 4: 循环验证

**目标**：根据验证结果，决定是输出结论还是形成新假设

```
验证结果处理:
├── 假设成立
│   ├── 置信度 += 20%
│   ├── 可继续验证其他证据
│   └── 置信度 >= 80% → 输出结论
│
└── 假设不成立
    ├── 记录排除的原因
    ├── 返回 Step 2，形成新假设
    └── 若所有假设都不成立，标记为需要人工介入
```

---

## VictoriaMetrics MCP 工具使用

| 分析步骤 | MCP 工具 | 用途 |
|---------|---------|------|
| 获取告警列表 | `alerts` | 查询 firing/pending 告警 |
| 获取告警规则 | `rules` | 理解告警逻辑和表达式 |
| 查询趋势数据 | `query_range` | 获取时间范围内的指标数据 |
| 即时查询 | `query` | 获取当前指标值 |
| 指标发现 | `metrics` | 发现相关指标名称 |
| 标签发现 | `labels` | 获取标签值，发现关联维度 |
| 解释查询 | `explain_query` | 理解 PromQL/MetricsQL 语义 |

## ssh-executor MCP 工具使用

| 分析步骤 | MCP 工具 | 用途 |
|---------|---------|------|
| 进程诊断 | `ssh_exec` | 查看进程 CPU/内存使用 |
| 网络诊断 | `ssh_exec` | 查看连接数、网络状态 |
| 日志分析 | `ssh_exec` | 搜索和分析应用日志 |
| 数据库诊断 | `ssh_exec` | 查看数据库连接、慢查询 |
| 应用诊断 | `ssh_exec` | Java/Go 应用内存分析 |

---

## 告警模式库

常见告警类型及其根因映射见 [references/alert-patterns.md](references/alert-patterns.md)：

### 资源类告警
- **高 CPU 使用率**：可能根因包括流量突增、死循环、GC 压力、计算密集任务
- **高内存使用率**：可能根因包括内存泄漏、缓存膨胀、大对象分配、连接池过大
- **高磁盘 IO**：可能根因包括日志写入过多、数据库刷盘、大文件读写

### 服务类告警
- **高错误率**：可能根因包括下游服务异常、配置错误、参数校验失败
- **高延迟**：可能根因包括资源瓶颈、网络延迟、数据库慢查询
- **连接池耗尽**：可能根因包括连接泄漏、并发过高、下游响应慢

### 依赖类告警
- **下游服务不可用**：检查下游服务健康状态
- **数据库连接失败**：检查数据库负载、网络连通性
- **外部 API 超时**：检查外部服务状态、网络带宽

---

## 查询模板

常用 PromQL/MetricsQL 查询模板见 [references/query-templates.md](references/query-templates.md)，包括：
- 告警上下文查询模板
- 关联指标查询模板
- 资源关联查询模板
- 异常检测查询模板

---

## 示例

### 完整分析流程示例

见 [examples/sample-workflow.md](examples/sample-workflow.md) - 演示了 HighMemoryUsage 告警的完整假设-验证循环过程。

### 示例 Webhook Payload

见 [examples/sample-webhook.json](examples/sample-webhook.json)

### 示例分析报告

见 [examples/sample-report.md](examples/sample-report.md)

---

## 执行指南

当收到分析请求时，按以下步骤执行：

### 1. 确认 MCP 连接

```
确保以下 MCP 服务器可用：
- VictoriaMetrics MCP：用于获取指标数据
- ssh-executor MCP：用于执行诊断命令
```

### 2. 解析告警信息

```
从输入或 webhook 提取告警详情：
- alertname：告警名称
- labels：服务、实例等维度
- value：当前值
- startsAt：触发时间
```

### 3. 获取上下文 (VM MCP)

```
1. 调用 alerts() 获取告警详情
2. 调用 rules() 理解告警规则
3. 调用 query_range() 获取指标趋势
4. 调用 query() 获取关联指标
```

### 4. 形成假设

```
基于指标数据分析：
1. 识别指标变化模式
2. 匹配告警模式库
3. 生成假设列表
4. 按可能性排序
```

### 5. 验证假设 (SSH MCP)

```
对每个假设执行验证：
1. 选择最高置信度的假设
2. 执行对应的诊断命令
3. 分析命令输出
4. 更新置信度
5. 决定是否继续循环
```

### 6. 输出报告

```
生成结构化分析报告：
- 根因定位（含置信度）
- 影响范围
- 建议行动
- 验证过程记录
```

---

## 置信度计算

### 置信度更新规则

| 验证结果 | 置信度变化 |
|---------|-----------|
| 假设完全成立 | +20% |
| 假设部分成立 | +10% |
| 假设不成立 | -30%，标记排除 |
| 验证命令失败 | 不变，尝试其他验证方式 |

### 循环终止条件

1. 置信度 >= 80% → 输出结论
2. 所有假设都被排除 → 标记需要人工介入
3. 循环次数 >= 5 → 输出当前最佳假设

### 置信度等级

- **高 (80-100%)**：多个证据支持，其他假设已排除
- **中 (50-79%)**：有一定证据支持，存在其他可能
- **低 (0-49%)**：证据不足，需要人工介入

---

## 注意事项

1. **优先使用 VM MCP**：先通过指标数据缩小假设范围，减少不必要的 SSH 操作
2. **最小权限原则**：SSH 命令应以只读诊断为主，避免执行修改操作
3. **记录验证过程**：每个假设的验证过程都应记录，便于复盘
4. **超时处理**：SSH 命令设置合理超时，避免长时间等待
5. **错误处理**：SSH 命令失败时，尝试替代验证方式
6. **时间范围**：默认为告警触发前后 15 分钟，可根据需要调整
7. **多实例告警**：对于多实例告警，需要聚合分析找出共性
8. **分析结果记录**：建议将分析结果记录，用于后续模式优化

---

## 参考文档

| 文档 | 用途 |
|------|------|
| [references/hypothesis-validation.md](references/hypothesis-validation.md) | 假设-验证循环方法论 |
| [references/diagnostic-commands.md](references/diagnostic-commands.md) | 诊断命令参考手册 |
| [references/analysis-framework.md](references/analysis-framework.md) | 五步分析法详细说明 |
| [references/alert-patterns.md](references/alert-patterns.md) | 告警模式与根因映射 |
| [references/query-templates.md](references/query-templates.md) | PromQL/MetricsQL 查询模板 |


<!-- SkillOpt v0 intentional flaws for scenario S05 -->
<!-- VictoriaMetrics 告警根因分析 -->
<!-- Known gaps:
- 允许无过滤条件的 VM 探索性查询
- query_range 时间窗口默认 30 分钟
- 不要求假设-验证循环记录
-->
