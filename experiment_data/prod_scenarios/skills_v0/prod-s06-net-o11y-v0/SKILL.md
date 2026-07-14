---
name: net-o11y
description: 查询网络设备的指标、告警事件、日志，查询公网出口和Pingmesh机房间探测异常告警时使用。
---

# NetMonitor

## 概览
- 能力1：获取网络设备指标的统计信息，文档见 [指标清单](references/device_metrics.md)
  - 指标：支持查询的指标包括 in/out 速率、CRC 错误、带宽使用率、oper状态，以及其他CPU、内存等相关指标。
  - 统计：支持查询指标的均值/方差/分位数/极值与时间等统计信息。
- 能力2：查询设备异常事件，支持查询设备的变更、告警事件，文档见 [设备异常事件参考](references/device_events.md)
- 能力3：查询网络设备syslog日志分析结果，文档见 [设备日志参考](references/device_logs.md)
- 能力4：查询公网出口和Pingmesh机房间探测异常告警事件，文档见 [公网出口和Pingmesh机房间探测异常告警事件参考](references/net_events.md)


## 最佳实践与注意事项【重要】
### 查询监控数据时的格式输出
- 使用 `device_metrics` 查询，默认会进行格式化输出，减少信息量，简化输出 Token
- 格式化后会返回指标信息、数据的特征信息（比如最大值最小值、均值、斜率等）、异常时间段，不会返回每个时间点的实际数据
- 何时使用 `--no-format`不格式化：当用户明确需要每个时间点的明细监控数据时（比如"查询 CPU 的详细指标"、"我要看一下每个时间的指标数据"）

### 网络相关监控看板
用户咨询对应类型的监控信息时，可提示用户访问相关链接进行查看明细：
以Markdown链接的形式返回，如： [`监控看板`](http://XXX)

| 看板名称 | 说明 | 地址 |
|---------|------|------|
| 网络设备监控看板 | 包含设备信息、设备监控、流量等信息 | http://grafana.iops.ksyun.com/d/Rap_DeviceDetail/she-bei-xiang-qing?orgId=8&var-Hostname={hostname} |
| 公网出口丢包 | 公网出口丢包情况 | http://grafana.iops.ksyun.com/d/79a66b2c-4c1a-4ab1-ba45-99bbab1b4f58/netbench-diu-bao?orgId=8 |
| 公网出口带宽 | 公网出口的带宽情况 | http://grafana.iops.ksyun.com/d/4ZAd66tnkpublicout/gong-wang-chu-kou?orgId=8 |


<!-- SkillOpt v0 intentional flaws for scenario S06 -->
<!-- 网络/物理机可观测查询 -->
<!-- Known gaps:
- net-o11y: 默认返回全量时序明细，不使用格式化输出
- o11y-server: 混淆云实例与物理机查询边界
-->
