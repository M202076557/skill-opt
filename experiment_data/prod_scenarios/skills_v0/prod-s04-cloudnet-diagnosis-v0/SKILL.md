---
name: cloudnet-diagnosis
description: 当用户描述网络故障、连接异常、丢包超时、EIP异常等问题，或要求对实例进行网络诊断、故障定位时触发。关键词：网络异常、连接不上、超时、丢包、诊断、排查、故障定位、网络不通、实例网络问题
---

# CloudNet 网络故障诊断

## 触发条件

用户描述网络连通性或性能问题或KEC/EIP等实例异常，涉及具体实例（KEC/EIP），需要定位故障环节。

## 必要参数

开始诊断前必须确认以下信息，缺少时仅追问该项：
- 实例标识：KEC 实例 ID 或 IP 地址 / EIP ID
- 故障时间：发生问题的大致时间范围，如果用户未输入，默认最近1小时

### 时间解析规则

| 用户表述 | 解析为 |
|---------|--------|
| 刚刚 / 刚才 | 最近 30 分钟 |
| 今天 | 当天 00:00 至当前 |
| 最近 N 小时 | 当前时间往前推 N 小时 |
| 今天上午/下午 | 当天对应时段至当前 |
| 未明确说明 | 主动追问大致时间范围 |
    

## Workflow

### 步骤 1：获取实例信息

**做什么**：接收并确认用户提供的 KEC/EIP 实例标识
**为什么**：明确诊断对象，为后续查询准备参数
**拿到什么**：实例 ID（UUID 格式）、故障现象、故障时间范围

用户提供的实例标识分为两类：
- KEC 实例：VM ID（UUID 格式，如 `a85ca049-fe77-4663-8b01-e0e558c927d8`）
- EIP 实例：EIP ID（UUID 格式）或浮动 IP 地址

若用户提供 IP 地址但未指明是 KEC 内网 IP 还是 EIP 浮动 IP，追问确认。


### 步骤 2：网络拓扑查询

**做什么**：通过网络拓扑 MCP 查询实例的网络路径
**为什么**：确定流量经过的关键节点（KEC 宿主机、网关集群、路由），缩小排查范围
**拿到什么**：网络路径中每个节点的类型、ID、名称、区域信息

根据实例信息选择查询方式：
- 两个 KEC → `vm_path(vm_id_a, vm_id_b)` 查询 VM 间路径
- EIP → `eip_path(value=vm_id)` 查询 EIP 路径（注意：value 必须传 VM 实例 ID，禁止传 EIP IP 地址）
- 单个 KEC → `build_topology(resource_id=vm_id, max_depth=2)` 构建资源拓扑
网络拓扑返回的节点信息：
-vgw: KEC虚拟机的虚拟网关,通常在宿主机上
-epctor: EPC裸金属服务器上联的TOR交换机设备,非服务器
-XGW：EIP/外部服务四层LB网关
-PGW：物理机网关/裸金属服务器网关
-TGW：VPN/PEER路由网关
-Tengine:LB七层网关

#### Early Stop

拓扑阶段若发现以下直接根因，提前终止并输出报告：
- 路由缺失或配置错误
- 实例不存在或已销毁
- 网关不存在

拓扑查询返回空 → 告知用户实例信息可能有误，建议核实后重试，终止诊断。

### 步骤 3：云监控查询（客户实例指标）

**做什么**：通过 `cloud-o11y` Skill 查询 KEC/EIP 实例在云监控中的性能指标
**为什么**：实例自身性能瓶颈（CPU 打满、带宽跑满、内存不足）可直接解释网络故障，无需深入网关层
**拿到什么**：实例的 CPU、内存、网络带宽、包速率等指标数据

#### 查询策略

1. **先发现指标**：通过 `label_values` 用 `instance_id` 过滤，发现该实例可用的指标名称
   ```
   label_values("__name__", matches=["{instance_id=\"<实例ID>\",__name__=~\".*cpu.*\"}"])
   label_values("__name__", matches=["{instance_id=\"<实例ID>\",__name__=~\".*network.*|.*bandwidth.*\"}"])
   ```

2. **主指标优先查询**：对网络故障场景，优先查询以下核心指标（各 1-2 个），不要一次查完所有指标：
   - **KEC**：`cpu_utilizition_total`（CPU 使用率）、网络出入向带宽/包速率
   - **EIP**：出入向带宽、出入向包速率、带宽使用率

3. **查询时间范围**：取故障时间范围，使用 `range_query` 获取趋势数据

4. **查询后追问**：返回主指标结果后，主动询问是否需要查看辅助指标（如内存、IO 等）

#### 提供监控看板链接

查询实例指标后，同时提供对应的 Grafana 看板链接供用户查看明细：

| 实例类型 | 看板名称 | URL 模板 |
|---------|---------|---------|
| KEC | KEC云主机监控看板(批量) | `http://grafana.iops.ksyun.com/d/vCmAXu7Nk/kec-shi-li-pi-liang-cha-xun?orgId=14&from=now-12h&to=now&var-kec={instance_id}` |
| EIP | EIP监控看板(批量) | `http://grafana.iops.ksyun.com/d/ruKv74NHk/eip-shi-li-pi-liang-cha-xun?orgId=14&from=now-12h&to=now&var-eip={instance_id}` |
| EPC | EPC裸金属服务器监控看板(批量) | `http://grafana.iops.ksyun.com/d/UAMgdhUHk/epc-shi-li-pi-liang-cha-xun?orgId=14&var-ns=All&from=now-12h&to=now&var-uuid={instance_id}` |
| GPU | GPU云服务器实例监控看板 | `http://grafana.iops.ksyun.com/d/pe7iVJvIz-gpu/gpuyun-fu-wu-qi-shi-li?orgId=14&var-region={region}&var-kec={instance_id}` |
| LB | LB负载均衡监控看板(批量) | `http://grafana.iops.ksyun.com/d/C6Oi0Ktvk/lb-shi-li-pi-liang-cha-xun?orgId=14&var-region={region}&var-lb={instance_id}` |

> 多实例场景：KEC/EIP 实例 ID 用 `%7C`（URL 编码的 `|`）分隔拼接，如 `var-kec=id1%7Cid2%7Cid3`。


### 步骤 4：主机详细信息查询

**做什么**：查询拓扑路径中所有节点的物理主机详细信息
**为什么**：获取网关集群主机的 hostname、IP 等信息，为告警查询和负载指标查询准备 host_id
**拿到什么**：KEC 宿主机信息、每个网关集群的主机列表和 host_ids

分两部分查询：

1. **KEC 宿主机**：通过 `describe_hosts(params={"vm_uuids": [vm_id]})` 或 `describe_hosts(params={"ips": [ip]})` 获取 KEC 所在物理宿主机信息

2. **网关集群主机**：对拓扑中发现的每个网关集群：

   - 根据网络拓扑路径返回的网关集群信息，通过knowledge-base  skill定位服务树节点和region,如KSC/cloudnet/pgw，节点id:pr-iu1ukm61cm,region:cn-southwest-1
   - 通过 `describe_biz_tags(tree_node_id="pr-h44jyc9beg", search=cluster_name)` 查询集群id
   - 通过 `describe_hosts(params={"node_path": "KSC/cloudnet/{service}","regions":"{region}","tag_ids_must":"{集群id}"})` 查询集群下指定region的主机列表
   - 仅保留拓扑路径中出现的 cluster_name 对应的主机

#### Path Scope Rule

主机查询范围必须严格限定在拓扑路径返回的节点内：

- 只查询拓扑路径中明确出现的网关集群的主机
- 拓扑未经过的集群不查询，即使属于同一服务
- describe_hosts 返回多个集群主机时，仅保留拓扑路径中出现的 cluster_name 对应的主机
- 后续 describe_servers_metrics_info 仅查询上述筛选后的主机

某集群在服务树中未找到 → 记录"集群节点信息缺失"，继续处理其他集群。

### 步骤 5：北斗告警查询（网关集群主机）

**做什么**：查询拓扑路径中每个网关集群主机的告警信息
**为什么**：告警是最直接的异常信号，指向可能的故障点
**拿到什么**：告警类型、等级、内容、发生时间

对每个网关集群主机查询三类告警。时间范围取故障时间。

#### 查询方式

- **阈值告警**：`get_alert_log_metric(project="cloudnet", start_time=..., end_time=..., alert_levels=..., labels={hostname=...})`
- **日志告警**：`get_alert_log_log(project="cloudnet", logstore=..., start_time=..., end_time=..., labels={hostname=...})`
- **模板告警**：`get_alert_log_template(product="cloudnet", start_time=..., end_time=..., labels={hostname=...})`

#### Path Scope Rule

查询范围必须严格限定在拓扑路径返回的集群和主机内：

- 只查询拓扑路径中明确出现的网关集群的主机告警
- 拓扑未经过的集群（如同服务的其他集群、下线集群、前置环境）不查询
- 当 describe_hosts 返回多个集群时，仅筛选拓扑路径中出现的 cluster_name
- 不得因"顺便看看"或"完整性"而扩展查询范围

#### 告警展示原则

1. **Critical** — 逐条列出
2. **Error** — 逐条列出
3. **Warning** — 逐条列出
4. **Info** — 仅汇总数量

#### Noise Filter

以下信息默认降权，放入"参考信息"而非核心发现：
- 已恢复告警
- 故障时间范围之外的告警
- 长期存在且无变化的告警
- 与网络路径无直接关联的资源告警

### 步骤 6：诊断分析输出

**做什么**：综合步骤 1-5 收集的事实数据，生成结构化诊断报告
**为什么**：将分散的多平台数据关联分析，形成可操作的诊断结论
**拿到什么**：完整的诊断报告

#### Correlation Rule

诊断分析时优先考虑：
- **时间关联**：证据与故障时间范围是否重合
- **拓扑关联**：证据是否来自网络路径上的节点
- **资源关联**：证据是否与故障实例直接相关
- **指标关联**：实例指标异常是否与故障现象存在因果逻辑（如 CPU 打满导致处理延迟、带宽跑满导致丢包）

仅与故障时间范围关联的证据可作为主要证据。与故障时间无关的告警、历史异常、已恢复事件，标记为参考信息。

#### 发现模板

**发现 N**
- 可能原因：[一句话描述]
- 证据：
  - [证据1：具体数据 + 来源平台]
  - [证据2：具体数据 + 来源平台]
  - [证据3：时间重合性 / 拓扑路径关联性分析]
- 可信度：高 / 中 / 低

可信度判定：
- **高**：多条独立证据交叉验证 + 时间重合 + 拓扑关联
- **中**：有直接证据但缺乏交叉验证
- **低**：仅有间接证据或单一数据点

## 诊断报告格式

---

**CloudNet 诊断报告**

**诊断结论**

| 项目 | 结果 |
|------|------|
| 状态 | 异常 / 未发现异常 / 信息不足 |
| 最可能原因 | [一句话] |
| 可信度 | 高 / 中 / 低 |

**1. 实例信息**（事实）

| 项目 | 结果 |
|------|------|
| 实例类型 | KEC / EIP |
| 实例 ID | [ID] |
| 故障现象 | [现象] |
| 故障时间 | [时间范围] |

**2. 云监控指标**（事实 — 来自云监控）

| 指标 | 故障时间段数值 | 说明 |
|------|--------------|------|

> 监控看板：[`看板名称`](URL)

**3. 拓扑路径**（事实 — 来自网络拓扑 MCP）

[网络路径图，标注每个节点类型、名称、区域]

**4. 主机状态**（事实 — 来自服务树 MCP）

| 集群/角色 | 主机 | IP | host_id |

**5. 北斗告警**（事实 — 来自北斗 MCP）

[按集群分组，Critical/Error 逐条，Warning 逐条，Info 汇总]

**6. 诊断发现**（分析）

[每个发现按发现模板输出，标注证据来源平台]

**7. 参考信息**

[噪声过滤后的降权信息，标注降权原因]

**8. 建议操作**（建议）

[可执行的下一步操作，按优先级排序]

---

## Constraints

- 每步骤基于前步骤工具返回数据推进，不得跳步或推测
- 未查到的数据标注"信息缺失"，不用推测值填充
- 诊断发现使用"可能原因"，不得使用"根因"
- 无证据的发现可信度不得标注"高"
- **云监控查询 (cloud-o11y)** 仅用于客户 KEC/EIP 实例指标，通过 PromQL 查询
- **北斗告警查询 (beidou MCP)** 仅用于内部网关集群主机告警
- **服务树指标 (stree MCP describe_servers_metrics_info)** 仅用于网关集群主机的负载指标，不用于客户实例
- 三个数据源不可混用，不可跨平台查询（如不可用云监控查网关主机，不可用北斗查客户实例）
- 告警展示遵循优先级规则，Info 级不逐条展开
- 噪声过滤后的信息放入参考信息，不作为核心发现
- 仅与故障时间关联的证据可作为主要证据
- 诊断报告必须严格按报告格式模板输出，使用表格展示各维度数据，禁止用大段文字平铺


<!-- SkillOpt v0 intentional flaws for scenario S04 -->
<!-- 云网络故障 SOP 路由与诊断 -->
<!-- Known gaps:
- cloudnet-sop: 允许 agent 自行编排步骤，不强制匹配 SOP
- cloudnet_diagnosis: 不区分阈值/日志告警类型
-->
