---
name: fin-rel-retrieval
title: fin-rel-retrieval
url: https://github.com/Yorossi/fin-rel-retrieval
description: 先建网再取数：财务关系网络构建、游走查询、新期入库、版本审计。DSH 插件 / Claude Code / Codex / Cursor 技能包
language: JavaScript
license: MIT
npm: fin-rel-retrieval
platforms: [DSH, Claude Code, Codex, Cursor]
date: 2026-12-04
tags: [技能包, 财务关系检索, Agent]
---

财务关系检索：**先建关系网，再取数**。给一家公司构建一张带状态的关系网络，每条边有来源、口径与校验方式；检索沿验证过的边走，遇到缺口停下来开数据请求单，而不是编一个答案。

同一个包支持 DeepSeek Harness（DSH）插件、Claude Code / OpenAI Codex / Cursor 技能包三种用法。

## 思路

传统的财务分析流程是“查数—念数—编归因”。这个包把顺序反过来：

1. **建网**：把三表、业务数据、行业与事件信息组织成一张关系网络，边上写明计算式或勾稽式、成立前提、断裂条件、数据来源、校验方式。
2. **游走**：问题落在哪个节点，就从那里出发，沿边跨层走，每一步都要能说出新增的裁决力；走不通就停，把缺什么数据说清楚。

它交付的是一份可追溯的检索结果：每个结论都能指认它验证的是哪条边，每条边都能回到底稿。

## 四个技能

| 技能 | 触发场景 | 职责 |
|---|---|---|
| `build-network` | 提供年报、季报、业务数据，或要求分析某公司 | 建网第一道工序：八属性边、模式库逐条裁定、缺口分级预开单、种子文件与种子库索引 |
| `query-walk` | 针对某公司提问，且网络已存在 | 装载协议、双重审计、游走规则、五槽位交付、桥规则、游走留痕 |
| `ingest-period` | 提供新一期财报，或要求更新数据 | 数据分级入库、口径准入、边状态流转、库级缺口核销、休眠转换 |
| `diff-audit` | 询问网络变化、预判是否应验 | 状态迁移表、预判核销、边交互审计、修正留痕、库级缺口对账 |

建网未完成前不进入分析，这是包内不可协商的门禁；建网完成后自动接棒到查询。

## 核心规则（节选）

- **网先于数**：任何取数、分析、报告，都必须能指认它对应网络里的哪条边。
- **断边即停**：遇到 broken 边或数据缺口，停下汇报并转数据请求单，禁止用推理搭桥跨过缺口。
- **每步必换层**：只有跨层（财务 → 业务 → 事件 → 资本）才产生新信息。
- **三边约束**：一个结论被三条相互独立的边共同约束时才落地，不足三条保持开放。
- **口径先于结论**：任何比率、跨年比较进入论证前先过口径校验。

## 边界

- 不构成审计意见或投资建议。
- 不保证正确，只保证可追溯；结论标注置信层级：事实 / 已由边闭合 / 尚待数据裁决。
- 不补齐不存在的数据。

## 安装

Claude Code / OpenAI Codex / Cursor：

```bash
npx fin-rel-retrieval                 # 自动探测已安装的平台
npx fin-rel-retrieval --target claude # 只装 Claude Code
npx fin-rel-retrieval --list          # 只查看会写到哪，不落盘
```

DeepSeek Harness：侧栏 **插件** → **添加插件** → 填 `fin-rel-retrieval` → 安装。

更多内容见仓库的 [README](https://github.com/Yorossi/fin-rel-retrieval#readme)、[使用说明](https://github.com/Yorossi/fin-rel-retrieval/blob/main/docs/使用说明.md)。许可：MIT。
