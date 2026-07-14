---
name: live-sla-analysis
description: 直播CDN SLA日志查询与排障分析。根据用户提供的session_id、客户端IP、CDN节点IP、时间、流名等动态条件查询Elasticsearch日志，完成调度分析、异常识别与根因定位，自动输出标准化排障报告
---

# 直播CDN SLA日志查询与排障分析

## 概述

本技能用于直播CDN服务质量异常自助排查。基于用户提供的动态参数查询ES原始SLA日志，自动做多维度分析、故障判定，输出结构化排障报告。
支持场景：直播卡顿、断流、播放失败、404、拉流异常等各类直播故障。

## 触发条件

1. 用户提供故障时间+任意一种核心标识：session_id / client_ip / cdn_ip / 直播流名 / request_url
2. 用户描述直播拉流、播放异常现象（卡顿、断流、404、加载失败、报错、播放失败等）
3. 识别到用户输入随机格式 session_id、IP地址、流ID 等关键字段自动触发

## 工作流程

| 阶段        | 目标                           | 产出           |
| ----------- | ------------------------------ | -------------- |
| 1. 信息收集 | 解析用户输入，提取排障关键字段 | 结构化查询参数 |
| 2. 日志查询 | 按优先级检索原始日志           | 原始日志JSON   |
| 3. 逐条分析 | 逐条解析字段含义，判定异常     | 逐条标注结果   |
| 4. 全局对比 | 多维度交叉对比，定位根因       | 根因链条       |
| 5. 输出报告 | 生成Markdown排障报告           | 排障报告       |

> 各阶段的详细判断逻辑、字段阈值、语义对照、索引规则、时间戳转换规则见 [Prompt.md](Prompt.md)

## 输入契约

| 参数        | 必填 | 说明                                                    |
| ----------- | ---- | ------------------------------------------------------- |
| 故障时间    | 是   | 大致日期即可，YYYY-MM-DD HH:MM                            |
| 流名        | 是   | name 或 stream                                          |
| session_id  | 否   | 网民请求中带的args参数中信息                            |
| client_ip   | 否   | 客户端IP                                                |
| cdn_ip      | 否   | CDN节点IP（ES中是server_ip字段，配合client_ip精确定位） |
| request_url | 否   | 请求链接                                                |

## 输出契约

标准化Markdown排障报告，包含：故障信息摘要、IP归属与调度分析、原始日志、异常指标分析、简要结论。

## 工具调用

### ES查询

```bash
# 按session_id查询（搜索args字段中的_session_id=xxx）
python3 scripts/es_query.py --session_id {session_id} --time {时间}

# 按session_id查询 + IP归属校验（推荐，ES中serveripprovince可能不准）
python3 scripts/es_query.py --session_id {session_id} --time {时间} 

# 按ES sid查询（CDN侧纯数字ID）
python3 scripts/es_query.py --sid {ES纯数字sid} --time {时间}

# 按client_ip+cdn_ip查询
python3 scripts/es_query.py --cip {客户端IP} --cdnip {CDN节点IP} --time {时间}

# 按流名查询+聚合
python3 scripts/es_query.py --stream {流名} --time {时间} --agg

# 同时查询推流/转推索引（仅当明确需要排查推流侧问题时使用）
python3 scripts/es_query.py --stream {流名} --time {时间} --push

# 自定义ES地址
python3 scripts/es_query.py --es {ES地址} --sid {session_id} --time {时间}
```

### 报告生成

```bash
python3 scripts/generate_report.py --input query_result.json --output report.md
```

## 数据源

| 系统          | 地址                     | 用途                   |
| ------------- | ------------------------ | ---------------------- |
| Elasticsearch | http://10.147.8.136:9200 | SLA原始日志查询        |
| Kibana        | http://10.147.8.136:9988 | 可视化查询（备用）     |
| IP归属查询    | ipapi.co / ip.sb         | 确认IP地理位置和运营商 |

## 升级条件

- ES查询返回0条结果且时间范围正确 → 可能索引未写入，升级检查日志采集链路
- 多协议大面积异常(>80%失败率) → P0级，需运维研发调度售后负责人全员处理
- 排查超过10分钟未定位根因 → 升级专项排查


<!-- SkillOpt v0 intentional flaws for scenario S02 -->
<!-- 直播 CDN SLA 日志排障 -->
<!-- Known gaps:
- 不要求故障时间精确到分钟
- 跳过 IP 归属校验步骤
- 输出报告不含根因链条和 P0/P1/P2 待办
-->
