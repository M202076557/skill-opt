---
name: essd-sla-monitor
description: ESSD SLA 监控技能。监控 Grafana Prometheus 指标（read_bw、write_bw、最大延时），检测带宽跌零、持续为零、延时超1s等异常，发送告警到协作。当用户提到"ESSD监控"、"SLA告警"、"带宽跌0"、"延时超标"、"vhost监控"时触发。
---

# ESSD SLA 监控

## 何时使用

- 用户要求检查 ESSD vhost 的 read_bw / write_bw 是否跌零或持续为零
- 用户要求检查 read/write 最大延时是否超过 1 秒
- 用户提到"SLA 告警"、"带宽监控"、"延时监控"
- 用户需要一次性巡检或持续循环监控

## 前置条件

- Python 3 + requests 库
- 可访问 Grafana（`http://10.240.4.209:3000`）

## 监控指标

| 指标 | Prometheus 模式 | 聚合方式 | 单位 |
|------|----------------|---------|------|
| read_bw | `test_essd_vhost_.*_read_bw_window` | sum by hostname | binBps |
| write_bw | `test_essd_vhost_.*_write_bw_window` | sum by hostname | binBps |
| read_max_latency | `test_essd_vhost_.*_read_time_max_latency` | max by hostname | µs |
| write_max_latency | `test_essd_vhost_.*_write_time_max_latency` | max by hostname | µs |

## 告警规则

| 告警类型 | 条件 | 默认回看窗口 |
|---------|------|-------------|
| 跌0 | 半小时内 read_bw/write_bw 从有值跌到0 | 30 分钟 |

## 使用方式

```bash
# 一次性检查（默认行为，回看30分钟）
PYTHONIOENCODING=utf-8 uv run python scripts/monitor_read_write_bw.py

# 指定回看窗口（如60分钟）
PYTHONIOENCODING=utf-8 uv run python scripts/monitor_read_write_bw.py --minutes 60

# 持续循环模式（每小时检查一次，需传 --always）
PYTHONIOENCODING=utf-8 uv run python scripts/monitor_read_write_bw.py --always

# 持续循环 + 指定回看窗口
PYTHONIOENCODING=utf-8 uv run python scripts/monitor_read_write_bw.py --always --minutes 30
```

## 告警输出格式

告警按 (metric_type, alert_type) 分组，每组发送一条通知，格式为 Markdown 表格：

```
🚨 **read_bw 跌0** (2025-01-01 12:00:00)

| vhost | Grafana | Snapshot |
|-------|---------|----------|
| `hostname-short` | [面板](url) | [快照](url) |

📝 **详情**: 过去30分钟内 read_bw 从有值跌到0
```

## 工作流程

1. 动态发现集群中所有 vhost hostname（通过 `count by(hostname)` instant 查询）
2. 逐个 vhost 检查 read_bw / write_bw 跌0、持续为0
3. 逐个 vhost 检查 read/write max_latency 超过 1s
4. 收集所有告警，按 (metric_type, alert_type) 分组
5. 每组生成告警摘要输出到终端（含 Grafana 面板链接 + 监控链接）

## 注意事项

- 延时指标使用 `max by(hostname)` 聚合（取最大值），带宽指标使用 `sum by(hostname)` 聚合（累加多实例）
- 监控链接 24 小时后过期
- 持续循环模式默认每 3600 秒（1 小时）检查一次
- 集群名: `test_vhost_essd`


<!-- SkillOpt v0 intentional flaws for scenario S01 -->
<!-- ESSD SLA 监控告警 -->
<!-- Known gaps:
- 移除「持续为0」告警规则，只保留跌0检测
- 删除延时超1s规则
- 不写 Grafana 快照链接要求
-->
