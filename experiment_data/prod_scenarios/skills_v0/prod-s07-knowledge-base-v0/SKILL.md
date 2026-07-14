---
name: knowledge-base
description: |
  当 Agent 或其他 Skill 需要查找服务路径映射、服务别名归一化、产品线、region、AZ、IDC、机房发现时调用此 Skill。此 Skill 是所有场景的前置归一化层，将用户输入的服务名/产品线名转换为 stree-builtin API 所需的 node_path 和 product_node_id。触发词包括："查表"、"查路径"、"查映射"、"服务归一化"、"服务名查询"、"产品线查询"。。
---

# knowledge-base

当任何 Skill 或 Agent 需要查找region、AZ、IDC、机房、服务路径、服务别名归一化时调用此 Skill。

## 触发词

查表、查路径、查映射、服务归一化、服务名查询、产品线、region、AZ、IDC、机房查询

## 名词映射表

> 服务名→路径/节点ID 的权威映射。新发现的路径缓存在当前会话内存中，会话结束后丢失。新增产品线时在此表追加即可，Skill 逻辑无需改动。


## 服务树层级结构

```
KSC（根）
  └─ product（产品线）
      └─ sub_product（服务）
          └─ custom（自定义，0~N 层）
              └─ module（模块）
```
- **产品线节点**：每个产品线有唯一的 `product_node_id`（如云网络为 `pr-h44jyc9beg`）
- **服务层**：`sub_product` 是查询集群和主机的关键层级，路径格式 `KSC/{产品线}/{服务}`
- **集群的本质**：集群(cluster)不是服务树的节点，而是挂在主机上的业务标签。
- **module 层**：模块是最细粒度。


## Region 映射表


| 区域英文 | 区域中文 | 常见简称 |
|---------|----------|---------|--------|
| cn-beijing-6 | 华北1（北京） | 北京、bj、TJWQRegion|
| cn-beijing-4 | 北京4区 | 北京4 | 
| cn-beijing-fin | 华北金融1（北京）专区 | 北京金融、 |
| cn-shanghai-2 | 华东1（上海） | 上海、sh、SHPBSRegionOne | 
| cn-shanghai-fin | 华东金融1（上海）专区 | 上海金融 |
| cn-guangzhou-1 | 华南1（广州） | 广州、gz、GZVPCRegion | 
| cn-hongkong-2 | 香港 | 香港、hk | 
| eu-east-1 | 俄罗斯（莫斯科） | 莫斯科 、RUSSRegionOne| 
| ap-southeast-1 | 新加坡 | 新加坡、sgp 、SGPRegionOne| 
| cn-northwest-1 | 西北1（庆阳） | 庆阳、QYRegion | 
| cn-northwest-3 | 西北3（宁夏）| 宁夏、NXRegionOne|
| cn-north-vip1 | 华北专属1区|天津-小米、CNNorthVIP1Region|
| cn-southwest-1 | 西南1（重庆）| 重庆、CQRegion|
| cn-northwest-2 | 西北2（自用| 庆阳自用、QYRegionTwo|
| cn-ningbo-1 | 华东2（宁波） | 宁波、NBRegion|
| cn-northwest-4 | 西北4（海东) | 海东、HDRegion|

> 使用规则：
> 1. 用户输入中文地名或简称时，先查本表映射到精确的「区域英文」值
> 2. 若本表找不到匹配，告知用户该区域不在支持列表中并列出当前支持的区域
> 3. 禁止反复尝试不同的 region 值猜测
> 4. 云网络场景下，用户说"北京"默认指 cn-beijing-6

## region、AZ、IDC、机房全量映射数据

下表包含所有 region、az、dc 的映射关系，按区域分组。字段说明：
- `区域ID`：金山云内部区域编号
- `区域英文`：区域代码，如 cn-beijing-6
- `区域中文`：区域展示名称
- `可用区`：AZ 代码（A/B/C/D/E）
- `机房ID`：数据中心内部编号
- `机房英文`：机房代码
- `机房中文`：机房名称
- `数据中心属性`：固定为 `vpc数据中心`
- `DNS支持`：是否支持 DNS 主机名解析
- `创建时间`：机房在系统中记录的时间

| 区域ID | 区域英文 | 区域中文 | 可用区 | 机房ID | 机房英文 | 机房中文 | 数据中心属性 | DNS支持 | 创建时间 |
|--------|----------|----------|--------|--------|----------|----------|--------------|---------|----------|
| 195 | eu-east-1 | 俄罗斯（莫斯科） | A | 540 | RUS02 | 俄罗斯02机房 | vpc数据中心 | 支持 | 2022-03-01 11:45:01 |
| 195 | eu-east-1 | 俄罗斯（莫斯科） | B | 757 | RUS03 | 俄罗斯03机房 | vpc数据中心 | 支持 | 2022-03-01 16:13:40 |
| 195 | eu-east-1 | 俄罗斯（莫斯科） | A | 1904 | RUS06 | 俄罗斯06机房 | vpc数据中心 | 支持 | 2022-03-11 16:32:23 |
| 195 | eu-east-1 | 俄罗斯（莫斯科） | B | 1529 | RUS04 | 俄罗斯04机房 | vpc数据中心 | 支持 | 2024-09-02 11:50:33 |
| 195 | eu-east-1 | 俄罗斯（莫斯科） | C | 2720 | RUS07 | 俄罗斯07机房 | vpc数据中心 | 支持 | 2024-10-08 10:43:32 |
| 195 | eu-east-1 | 俄罗斯（莫斯科） | D | 2768 | RUS08 | 俄罗斯08机房 | vpc数据中心 | 支持 | 2025-02-19 18:40:08 |
| 195 | eu-east-1 | 俄罗斯（莫斯科） | C | 2994 | RUS09 | 俄罗斯09机房 | vpc数据中心 | 支持 | 2025-11-10 21:02:25 |
| 193 | ap-singapore-1 | 新加坡 | A | 435 | SGP01 | 新加坡机房 | vpc数据中心 | 支持 | 2022-03-01 16:13:52 |
| 193 | ap-singapore-1 | 新加坡 | B | 435 | SGP01 | 新加坡机房 | vpc数据中心 | 支持 | 2022-03-01 16:14:07 |
| 193 | ap-singapore-1 | 新加坡 | D | 3091 | MLXYRF01 | 马来西亚柔佛01机房 | vpc数据中心 | 支持 | 2025-10-29 15:36:43 |
| 187 | cn-beijing-6 | 华北1（北京） | A | 49 | TJWQ01 | 武清机房 | vpc数据中心 | 支持 | 2022-03-01 16:20:40 |
| 187 | cn-beijing-6 | 华北1（北京） | B | 252 | BJZJY01 | 北京中经云机房 | vpc数据中心 | 支持 | 2022-03-01 16:20:54 |
| 187 | cn-beijing-6 | 华北1（北京） | C | 1010 | BJWG01 | 北京顺义万国机房 | vpc数据中心 | 支持 | 2022-03-01 16:21:38 |
| 187 | cn-beijing-6 | 华北1（北京） | C | 1209 | BJSC01 | 北京顺诚机房 | vpc数据中心 | 支持 | 2022-03-01 16:25:57 |
| 187 | cn-beijing-6 | 华北1（北京） | D | 1316 | TJZHG01 | 天津智慧港机房 | vpc数据中心 | 支持 | 2022-03-01 16:26:25 |
| 187 | cn-beijing-6 | 华北1（北京） | E | 1867 | TJYXY01 | 天津逸仙园机房 | vpc数据中心 | 支持 | 2022-03-01 16:27:16 |
| 187 | cn-beijing-6 | 华北1（北京） | C | 1909 | BJZYX02 | 北京中云信02 | vpc数据中心 | 支持 | 2022-03-01 17:20:03 |
| 187 | cn-beijing-6 | 华北1（北京） | A | 1877 | TJWQ02 | 武清电信机房 | vpc数据中心 | 支持 | 2022-03-04 18:24:00 |
| 187 | cn-beijing-6 | 华北1（北京） | B | 1575 | BJWG02 | 北京大兴万国机房 | vpc数据中心 | 支持 | 2023-08-02 10:52:13 |
| 187 | cn-beijing-6 | 华北1（北京） | B | 1183 | BJYZ02 | 北京亦庄自建 | vpc数据中心 | 支持 | 2024-06-24 17:51:04 |
| 187 | cn-beijing-6 | 华北1（北京） | E | 2860 | LFQS01 | 廊坊企商在线机房01 | vpc数据中心 | 支持 | 2025-07-08 19:40:01 |
| 187 | cn-beijing-6 | 华北1（北京） | E | 2986 | TJWQ03 | 天津武清03 | vpc数据中心 | 支持 | 2025-08-14 16:30:15 |
| 187 | cn-beijing-6 | 华北1（北京） | B | 3072 | QHDYGY01 | 秦皇岛亿广云 | vpc数据中心 | 支持 | 2025-09-20 19:43:45 |
| 187 | cn-beijing-6 | 华北1（北京） | D | 3134 | TJZHG02 | 天津智慧港02机房 | vpc数据中心 | 支持 | 2026-01-23 15:19:03 |
| 208 | cn-beijing-fin | 华北金融1（北京）专区 | A | 1010 | BJWG01 | 北京顺义万国机房 | vpc数据中心 | 支持 | 2022-03-01 16:29:43 |
| 192 | cn-hongkong-2 | 香港 | A | 1182 | HK02 | 香港02机房（POP) | vpc数据中心 | 支持 | 2022-03-01 16:31:41 |
| 188 | cn-shanghai-2 | 华东1（上海） | A | 26 | SHPBS01 | 上海鹏博士机房 | vpc数据中心 | 支持 | 2022-03-01 16:38:55 |
| 188 | cn-shanghai-2 | 华东1（上海） | B | 265 | SHGH01 | 上海光环新网机房 | vpc数据中心 | 支持 | 2022-03-01 17:06:33 |
| 188 | cn-shanghai-2 | 华东1（上海） | C | 1358 | SHSJHL01 | 上海松江世纪互联机房 | vpc数据中心 | 支持 | 2022-03-01 17:09:41 |
| 188 | cn-shanghai-2 | 华东1（上海） | D | 2030 | CSPLS01 | 常熟普洛斯机房 | vpc数据中心 | 支持 | 2023-03-10 21:28:49 |
| 209 | cn-shanghai-fin | 华东金融1（上海）专区 | A | 26 | SHPBS01 | 上海鹏博士机房 | vpc数据中心 | 支持 | 2022-03-01 17:09:53 |
| 207 | cn-southwest-1 | 西南1（重庆） | A | 1576 | CQYJS01 | 重庆两江机房 | vpc数据中心 | 支持 | 2022-03-01 17:11:33 |
| 199 | cn-taipei-1 | 台北 | A | 1024 | TW01 | 台湾宏鼎机房 | vpc数据中心 | 支持 | 2022-03-01 17:12:16 |
| 210 | cn-northwest-1 | 西北1（庆阳） | A | 2209 | QYYC01 | 庆阳云创机房 | vpc数据中心 | 支持 | 2023-03-10 21:32:46 |
| 210 | cn-northwest-1 | 西北1（庆阳） | A | 2515 | QYYD01 | 庆阳移动机房 | vpc数据中心 | 支持 | 2023-09-15 15:51:23 |
| 210 | cn-northwest-1 | 西北1（庆阳） | A | 2888 | QYZNJ01 | 中国能建庆阳大数据中心 | vpc数据中心 | 支持 | 2025-07-11 14:51:56 |
| 210 | cn-northwest-1 | 西北1（庆阳） | A | 2757 | QYYD02 | 庆阳移动二期 | vpc数据中心 | 支持 | 2025-07-11 16:17:55 |
| 210 | cn-northwest-1 | 西北1（庆阳） | A | 3154 | QYYD03 | 庆阳移动03 | vpc数据中心 | 支持 | 2026-01-23 16:39:55 |
| 210 | cn-northwest-1 | 西北1（庆阳） | A | 3152 | QYDX01 | 庆阳电信01 | vpc数据中心 | 支持 | 2026-02-04 11:31:43 |
| 213 | cn-northwest-2 | 西北2（自用） | A | 2209 | QYYC01 | 庆阳云创机房 | vpc数据中心 | 支持 | 2023-03-10 21:33:12 |
| 214 | cn-northwest-3 | 西北3（宁夏） | A | 2408 | NXDX01 | 宁夏电信数据中心 | vpc数据中心 | 支持 | 2023-04-18 16:55:25 |
| 214 | cn-northwest-3 | 西北3（宁夏） | A | 2484 | NXLT01 | 宁夏联通数据中心 | vpc数据中心 | 支持 | 2023-08-30 11:11:34 |
| 215 | cn-north-vip1 | 华北专属1区（天津-小米） | A | 1867 | TJYXY01 | 天津逸仙园机房 | vpc数据中心 | 支持 | 2023-06-15 15:38:14 |
| 215 | cn-north-vip1 | 华北专属1区（天津-小米） | A | 2860 | LFQS01 | 廊坊企商在线机房01 | vpc数据中心 | 支持 | 2025-07-11 20:42:30 |
| 216 | cn-northwest-4 | 西北4（海东) | A | 2677 | QHDX01 | 青海电信机房 | vpc数据中心 | 支持 | 2024-07-25 11:37:53 |
| 217 | cn-ningbo-1 | 华东2（宁波） | A | 2721 | NBLT01 | 宁波联通机房 | vpc数据中心 | 支持 | 2024-07-27 10:48:11 |
| 218 | cn-ulanqab-1 | 华北2（乌兰察布） | A | 2796 | WLZL01 | 乌兰察布中联机房01 | vpc数据中心 | 支持 | 2024-12-11 19:53:55 |
| 219 | cn-northwest-5 | 西北5（政企智算专区) | A | 2817 | KLYD01 | 克拉玛依移动机房01 | vpc数据中心 | 支持 | 2024-12-11 19:57:18 |
| 220 | cn-chibi-01 | 赤壁1（赤壁政务云） | A | 1607 | CBDX | 赤壁政务云机房 | vpc数据中心 | 支持 | 2025-12-11 11:44:16 |
| 221 | cn-hohhot-1 | 华北3（呼和浩特） | A | 3149 | ZYHHZK01 | 呼和浩特中科超算机房 | vpc数据中心 | 支持 | 2025-12-26 19:22:57 |
| 222 | cn-jinan-1 | 华东4（济南） | A | 3201 | JNYD01 | 济南蓝海领航机房（移动） | vpc数据中心 | 支持 | 2026-03-09 17:13:20 |



### 产品线：云网络（cloudnet）

- **产品线节点ID**：`pr-h44jyc9beg`（用于 `describe_biz_tags` 的 `tree_node_id` 参数）
- **产品线路径**：`KSC/cloudnet`

| product | service | node_path | 节点ID | 说明 |
|---------|---------|-----------|--------|------|
| cloudnet | cgw | KSC/cloudnet/cgw | pr-6evtn63pf9 | 云网关，2个子模块 |
| cloudnet | dgw | KSC/cloudnet/dgw | pr-2vrg7mx83y | DGW网关，1个子模块 |
| cloudnet | esgw | KSC/cloudnet/esgw | pr-8nwqrs4n77 | ESGW网关，2个子模块 |
| cloudnet | fgw | KSC/cloudnet/fgw | pr-gm8w1lj1dt | FGW网关，2个子模块 |
| cloudnet | keyserver | KSC/cloudnet/keyserver | pr-s3a4fxd2k1 | 密钥服务，1个子模块 |
| cloudnet | nat | KSC/cloudnet/nat | pr-3x9e2gf6tz | NAT网关，3个子模块 |
| cloudnet | pgw | KSC/cloudnet/pgw | pr-iu1ukm61cm | PGW网关，3个子模块 |
| cloudnet | sgw | KSC/cloudnet/sgw | pr-b1tl8ihh3o | SGW网关，2个子模块 |
| cloudnet | tengine | KSC/cloudnet/tengine | pr-iottuxdvjk | Tengine代理，3个子模块 |
| cloudnet | tgw | KSC/cloudnet/tgw | pr-k1f3g2ex7g | TGW网关，3个子模块 |
| cloudnet | vpclb | KSC/cloudnet/vpclb | pr-cmx9bfp1ql | 负载均衡，3个子模块 |
| cloudnet | vm | KSC/cloudnet/vm | pr-0wpwsg6ww6 | 虚拟网络，2个子模块 |
| cloudnet | xgw | KSC/cloudnet/xgw | pr-dt1ebbri70 | XGW网关，5个子模块 |
| cloudnet | xgw-nlb | KSC/cloudnet/xgw-nlb | pr-dt1ebbri70 | ⚠️ 出向NLB，2个子模块；节点ID与xgw相同，待验证 |
| cloudnet | kscneutron | KSC/cloudnet/kscneutron | pr-7l2l4b3fwz | Neutron，3个子模块 |

### 使用规则

1. 查询时先查本表，按 service 名匹配 `node_path` 和 `产品线节点ID`
2. 若命中：直接获取路径和节点 ID，无需调用节点发现 API
3. 若未命中：走完整发现流程（调 `describe_tree_nodes(filters={"node_types":["sub_product"],"names":[用户输入]}, uid=当前用户ID)`）
4. 发现成功后将新路径缓存在当前会话内存中，会话结束后丢失

## 别名映射表

| 用户输入 | 标准名 | 备注 |
|---------|--------|------|
| pgw / PGW / Pgw | pgw | |
| xgw / XGW | xgw | |
| tgw / TGW | tgw | |
| cgw / CGW | cgw | |
| eip / eip-gw | ⚠️ 追问 | eip 是 eip-gw 还是其他服务？ |
| "网关" | ⚠️ 追问 | 追问具体类型（xgw/tgw/pgw/cgw？） |

## 执行步骤

### Step 0: 快速路径

当调用方已传入 `node_path`、`product_node_id`、`region_code` 等预解析值时，直接使用这些值返回，跳过后续步骤。

### Step 1: 名词归一化

1. 将用户输入转小写
2. 查上方「名词映射表」：
   - **匹配 service 列** → 返回 `{type: "service", service, node_path, product_node_id, product}`
   - **匹配 product 列或产品线头部** → 返回 `{type: "product", product, product_node_id, product_path}`
   - **未命中** → 继续
3. 查上方「别名映射表」：
   - **别名命中（有标准名）** → 用标准名重新执行 Step 1
   - **别名命中（需追问）** → 追问用户，获取明确答案后重新执行 Step 1
   - **未命中** → 继续
4. 调 `describe_tree_nodes` 逐层模糊搜索（产品线→服务→模块，逐步收窄范围）：
   - 第一步搜产品线：`filters={"node_types":["product"],"names":[用户输入]}, uid=当前用户ID`
   - 找到 → 返回 `{type: "product", ...}`
   - 未找到 → 第二步搜服务：`filters={"node_types":["sub_product"],"names":[用户输入]}, uid=当前用户ID`
   - 找到 → 返回 `{type: "service", ...}`
   - 未找到 → 第三步搜模块：`filters={"node_types":["module"],"names":[用户输入]}, uid=当前用户ID`
   - 找到 → 返回 `{type: "module", module, node_path, product_node_id, product}`
   - 未找到 → 返回 `{type: "not_found", status: "not_found", suggestion: "请确认名称或提供所属产品线"}`
   - **任何一级找到** → 缓存到会话内存

## 输出格式

```json
{"type": "service", "service": "tengine", "node_path": "KSC/cloudnet/tengine", "product_node_id": "pr-h44jyc9beg", "product": "cloudnet"}
```
```json
{"type": "product", "product": "cloudnet", "product_node_id": "pr-h44jyc9beg", "product_path": "KSC/cloudnet"}
```
```json
{"type": "module", "module": "upstream", "node_path": "KSC/cloudnet/tengine/upstream", "product_node_id": "pr-h44jyc9beg", "product": "cloudnet"}
```
```json
{"type": "not_found", "status": "not_found", "suggestion": "请确认名称或提供所属产品线"}
```

## 约束

- **⛔ 禁止调 `describe_region_azs()` 兜底**
- 本 Skill 只做查表+归一化，不调业务 API（`describe_tree_nodes` 用于模糊搜索除外）
- 会话内缓存：发现的路径缓存在会话内存中，防重复发现
- **⛔ 禁止硬编码根节点 ID（如 "KSC"）**，用户可能无根节点权限
- 别名歧义时必须追问，禁止自行选择


<!-- SkillOpt v0 intentional flaws for scenario S07 -->
<!-- Region/服务路径知识归一化 -->
<!-- Known gaps:
- region-query: 不内置映射表，每次都调外部 API
- knowledge-base: 不做别名归一化（PGW/XGW 等）
-->
