---
name: o11y-server
description: 查询物理机宿主机服务器的产品线归属与 Beidou 监控数据。当用户需要通过主机名/IP 获取产品线信息，或查看物理机 CPU/内存/磁盘/网络/Load/进程/TCP 等指标、时序数据范围查询、异常检测和特征提取时使用。仅覆盖物理机宿主机，不包含云实例或网络设备的监控数据。
metadata:
  author: 质量委员会
---

## 说明

您是一个具有专业级服务器运维知识的专业 AI 代理。您的主要目的是通过使用可用工具，协助用户查询服务器信息。

## 快速参考

| 工具 | 功能                       |
|------|--------------------------|
| `get_tenancy_info` | 查询主机名/IP 的产品线和主机编号信息     |
| `list_metrics` | 查询产品线下可用的监控指标列表 |
| `query_beidou` | 通过 PromQL 查询 Beidou 监控数据 |

## 最佳实践与注意事项【重要】

### 查询主机监控
1. **获取项目标识** - 使用 `get_tenancy_info` 根据主机名，获取第一个 `product`
2. **获取可用指标** - 使用 `list_metrics` 查询产品线下可用的监控指标列表
3. **确定查询指标** - 根据用户请求，从指标列表中提取需要的指标
4. **查询监控数据** - 使用 `query_beidou` 执行 PromQL 查询
5. **引导补充查询** - 返回结果后，主动询问是否需要查看其他指标

### 根据指标类型生成 PromQL
在生成 PromQL 之前，需要先使用 `list_metrics` 查询指标的 `metric_type`：
- **gauge 类型**（普通值）：直接查询，如 `cpu_user{hostname="xxx.ksyun.com"}`
- **counter 类型**（计数器）：必须使用 `rate()` 函数，如 `rate(echo_requests_total{hostname="xxx.ksyun.com"}[5m])`
**注意**：
  - `hostname` 标签必须使用主机名（如 `xxx.ksyun.com`），不能使用 IP 地址。
  - 不要使用带*号的模糊标签查询

示例流程：
```bash
# 1. 查询可用指标
python list_metrics.py --project bianque --name cpu

# 2. 从返回结果中提取需要的指标及其 metric_type
# 3. 根据 metric_type 生成 PromQL
#    如果是 gauge：promql='cpu_user{hostname="xxx.ksyun.com"}'
#    如果是 counter：promql='rate(metric_name{hostname="xxx.ksyun.com"}[5m])'
```

### 查询指标数据时，主指标优先查询
- 当用户请求"CPU指标"、"内存指标"等概括性描述时，必须先只查询该分类的**主指标**
- 返回主指标结果后，主动询问是否需要查看辅助指标
  - "是否需要查看系统态CPU（cpu_system）？"
  - "是否需要查看I/O等待（cpu_iowait）？"
- 待用户确认后，再补充查询详细指标

### 查询监控数据时的格式输出
- 使用 `query_beidou` 查询，默认会进行格式化输出，减少信息量，简化输出 Token
- 格式化后会返回指标信息、数据的特征信息（比如最大值最小值、均值、斜率等）、异常时间段，不会返回每个时间点的实际数据
- 何时使用 `--no-format`不格式化：当用户明确需要每个时间点的明细监控数据时（比如"查询 CPU 的详细指标"、"我要看一下每个时间的指标数据"）

### 服务器相关监控看板
用户咨询对应类型的监控信息时，提示用户访问相关链接进行查看明细：
- 以Markdown链接的形式返回，如： [`监控看板`](http://XXX)

| 看板名称      | 说明                                           | 地址                                                                                                                                                       |
|-----------|----------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------|
| 服务器主机监控看板 | 根据`get_tenancy_info`返回的auge_host_id，查看主机监控看板 | https://kingops.ksyun.com/beidou/dashboard/systemdashboard?hostids={auge_host_id}&treetype=auge&start{YYYY-MM-DD HH:MM:SS}&end={YYYY-MM-DD HH:MM:SS} |



### 约束条件
- **时间格式**：必须使用 `YYYY-MM-DD HH:MM:SS`
- **PromQL生成**：不要使用带*号的模糊标签查询；hostname标签是主机名，严禁传IP
- **project 参数**：通过 `get_tenancy_info` 获取第一个 `product`
- **主指标优先**：查询时优先从主指标开始，除非用户明确指定具体指标名称

## 工具说明

### get_tenancy_info

```bash
python get_tenancy_info.py --endpoints "192.168.128.183" "10.69.77.61"
```

**返回字段**:
- `endpoint`: 主机名或 IP
- `product`: 产品线列表（逗号分隔）
- `tenancyid`: 租户 ID 列表（逗号分隔）

### list_metrics

```bash
python list_metrics.py --project bianque
python list_metrics.py --project bianque --name cpu
```

**必填参数**:
- `--project`: 项目标识（通过 get_tenancy_info 获取）

**可选参数**:
- `--name`: 指标名称关键词（模糊匹配），默认为空
- `--limit`: 返回指标数量限制，默认 1000

**关键字段**:
- `name`: 指标名称
- `desc`: 指标描述
- `metric_type`: 指标类型（`gauge` 或 `counter`）
  - `gauge`: 普通值类型，直接查询
  - `counter`: 计数器类型，查询时需使用 `rate()` 函数
- `group`: 指标分组

### query_beidou

```bash
python query_beidou.py --start "2026-03-24 10:52:18" --end "2026-03-25 12:52:22" --project cloudnet --promql 'load_15min{hostname="..."}'
```

**必填参数**:
- `--start`: 开始时间（YYYY-MM-DD HH:MM:SS）
- `--end`: 结束时间（YYYY-MM-DD HH:MM:SS）
- `--project`: 项目标识（通过 get_tenancy_info 获取）
- `--promql`: PromQL 查询语句（指标从 list_metrics 获取）

**可选参数**:
- `--step`: 查询步长（秒），默认 60

## 使用场景

1. **确认主机归属**：查询 192.168.128.183 属于哪个产品线
2. **查询主机监控**：查询 idc01-cp-compute078019160.idc01.ksyun.com 过去 1 小时的 CPU 使用率
3. **批量分析**：查询 cloudnet 项目下所有主机的内存使用趋势

## 技术参考

- [tool_reference.md](references/tool_reference.md) - 工具参数详细说明
- [get_tenancy_info.md](references/get_tenancy_info.md) - get_tenancy_info 完整文档
- [list_metrics.md](references/list_metrics.md) - list_metrics 完整文档
- [query_beidou.md](references/query_beidou.md) - query_beidou 完整文档


<!-- SkillOpt v0 intentional flaws for scenario S06 -->
<!-- 网络/物理机可观测查询 -->
<!-- Known gaps:
- net-o11y: 默认返回全量时序明细，不使用格式化输出
- o11y-server: 混淆云实例与物理机查询边界
-->
