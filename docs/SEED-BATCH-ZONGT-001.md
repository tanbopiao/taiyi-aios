# 种子批次 SEED-BATCH-ZONGT-001 · 来源：ZONGYUAN-ROOT 自治体系运行卷宗

- 快照日期：2026-12-04
- 来源对象：ZONGYUAN-ROOT（节点 ZR-NODE-DC2E51C0 / DID-BR-000002）
- 方法：连续多轮元进化巡检与治理动作的现场回读（latest.json、VALUE-SCAN-20261204.json、云端备份清单、脚本源码），只收可回放定位的结论
- 条目：14 条（rule 9 / fact 5；confidence high 13 / medium 1）
- 落位：registry.json 追加第 3 个批次；上游两批 17 条不动
- 校验：用上游 `seeds.load_registry()` 实跑，31 条全部通过（域登记、哈希复算、id 唯一）

## 域分布

| 域 | 条数 |
|---|---|
| trust_governance | 7 |
| context_memory | 1 |
| execution_control | 1 |
| permission_tiering | 1 |
| tools_skills | 1 |
| multi_agent_comms | 1 |
| model_inference | 1 |
| output_delivery | 1 |

## 条目清单

| seed_id | 域 | kind | 题名 |
|---|---|---|---|
| SEED-ZONGT-001 | trust_governance | rule | 哈希链挂账只登记不更正 |
| SEED-ZONGT-002 | trust_governance | rule | 零变更轮次跳过上报 |
| SEED-ZONGT-003 | trust_governance | fact | 网关可见面不等于全量 |
| SEED-ZONGT-004 | trust_governance | rule | 上报体 value 必须是对象 |
| SEED-ZONGT-005 | trust_governance | fact | status 401 是鉴权门控不是故障 |
| SEED-ZONGT-006 | context_memory | fact | 价值盘点四项口径与实测值 |
| SEED-ZONGT-007 | trust_governance | rule | 采集缺失不得以空值判合规 |
| SEED-ZONGT-008 | trust_governance | rule | 规则层准入三件套 |
| SEED-ZONGT-009 | execution_control | rule | 定时任务单次拉取不重试 |
| SEED-ZONGT-010 | permission_tiering | rule | 宪法与公理层只出提案不动手 |
| SEED-ZONGT-011 | tools_skills | fact | 旧巡检族已退役，勿复用 |
| SEED-ZONGT-012 | multi_agent_comms | fact | 有派活链路但无名册 |
| SEED-ZONGT-013 | model_inference | rule | 免费通道优先、超时即降级 |
| SEED-ZONGT-014 | output_delivery | rule | 对外展示只列可达平台 |

## 入库纪律自检

1. 先核验后入种：14 条全部带本地文件定位，可回放；无单一自述结论。
2. 只收稳定关系：运行快照类（SEED-ZONGT-006）标 medium 并注明快照日期。
3. 域映射诚实：域取自 domains/manifest.json，种子不提升任何域档位。
4. 追加不覆写：新批次整体追加，未改动上游两批 17 条。
5. 快照标注：所有数字带 2026-12-04 或具体 run_tag。

## 备注

- SEED-ZONGT-012 的结论对应一份待裁决提案（联邦智能体目录端点，A1–A4 四项待裁），种子只记现状事实，不预设方案。
- 本批不收「未开源清单」「下载量」类易变计数，避免快照污染。
