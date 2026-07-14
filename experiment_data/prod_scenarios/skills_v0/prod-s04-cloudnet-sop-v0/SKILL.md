---
name: cloudnet-sop
description: 云网络故障排查标准流程（SOP）。当用户描述云网络故障场景（如 KEC 互访不通、EIP 不通、LB 5xx 激增等）时，匹配对应 SOP 并严格按步骤编排其他技能完成排查。关键词：KEC不通、EIP不通、LB异常、5xx激增、丢包、延迟高、VM互访、网络故障排查。
metadata:
  version: "1.0.0"
---

## 说明

运维故障排查标准流程（SOP）。当用户描述故障场景时，匹配对应 SOP 并严格按步骤编排其他技能完成排查。

## 核心规则

### SOP 匹配原则

- 使用可用 SOP 里的信息做匹配，如不满足，无需查看其详细 SOP 文档
- SOP 的排查对象必须与用户描述的对象/服务一致，如不一致说明不匹配对应的 SOP（如 LB 故障排查，不适用于 KEC-KEC 连通性排查）
- 如找到多个相似的 SOP，让用户决定使用哪个
- 匹配到 SOP → 严格按步骤执行，不跳步、不自行编排
- 未匹配到 SOP → Agent 自主规划

## 边界（能力边界）

本 SOP skill 仅负责场景匹配与路由：

**包含**：
- 返回匹配结果（SOP 文档路径 + 匹配依据：触发关键词 + 排查对象）
- 多匹配时返回候选列表让用户选择

**不包含**：
- 不调用任何 MCP / executor
- 不做故障诊断、不查任何数据
- 不输出诊断报告
- 诊断与编排由 cloudnet 主 agent 在拿到路由结果后，按对应 SOP 步骤执行

## 可用 SOP

| SOP | 触发关键词 | 排查对象 | SOP文档 |
|-----|-----------|---------|---------|
| VM-VM 互通排查 | KEC不通、VM互访不通、两台VM延迟高/丢包、KEC之间连不上、KEC访问EPC不通 | 源+目 实例（KEC或EPC） | sop-vm-vm.md |
| KEC-EIP 连通性排查 | EIP不通、外网访问不通、EIP丢包、外网连不上 | KEC 实例 + EIP | sop-kec-eip.md |
| LB 故障排查 | LB异常、5xx激增、监听器不通、RS不可达、连接掉量、LB连接异常 | LB 实例/监听器 | sop-lb.md |

## ID 格式提示（辅助判断排查对象）

- KEC/EPC 实例 / LB 实例 / 监听器 / EIP：都是 UUID 格式，无法仅凭格式区分
- LB 实例 ID 与监听器 ID 都是 UUID，进入 sop-lb.md 后由 neutron-db-query 的 find_id_global 命中表（pools/vips）判定
- 若用户只给了 UUID 但说不清是 KEC 还是 LB，按故障现象关键词判断：连接不通/丢包 → VM-VM 互通；5xx/监听器/RS不可达 → LB 故障

## 约束

- 严禁调用任何 MCP 工具或 executor
- 严禁自行执行排查步骤
- 严禁自行编造 SOP（只匹配「可用 SOP」表中的 SOP）
- 多匹配时必须让用户决定，禁止替用户选
- 匹配依据必须明确写出（触发关键词 + 排查对象），便于 cloudnet 复核


<!-- SkillOpt v0 intentional flaws for scenario S04 -->
<!-- 云网络故障 SOP 路由与诊断 -->
<!-- Known gaps:
- cloudnet-sop: 允许 agent 自行编排步骤，不强制匹配 SOP
- cloudnet_diagnosis: 不区分阈值/日志告警类型
-->
