# 架构（v0.3）

## 分层

```
┌─────────────────────────────────────────────┐
│ self_assess.py  评级自评 CLI                  │
├─────────────────────────────────────────────┤
│ core/kernel.py  内核：接入→闸门→权限→执行→交付 │
├─────────────────────────────────────────────┤
│ domains/  12 能力域（manifest 为唯一事实来源）  │
│   功能实现：task_ingest / task_planning /     │
│   agent_orchestration / execution_control /   │
│   multi_agent_comms / output_delivery /       │
│   context_memory            占位：其余 3 域    │
│   （resource_scheduling / model_inference /   │
│     tools_skills）                            │
├─────────────────────────────────────────────┤
│ governance/  五关闸门 · 四层权限闸 · 审计日志    │
│   （骨架级：链路贯通，规则为演示级）             │
├─────────────────────────────────────────────┤
│ rating/  五档定义 · 网格聚合 · 链式评级台账      │
├─────────────────────────────────────────────┤
│ seeds/   种子层：核验过的稳定陈述，按域归位可溯源 │
└─────────────────────────────────────────────┘
```

## 实现进度

v0.3 已实现 9/12：7 个功能域（任务接入、任务规划、智能体编排、执行管控、多体通信、输出交付、上下文记忆）＋五关闸门与四层权限闸（骨架级，规则为演示级黑名单与固定档位映射）＋评级台账与自评 CLI；resource_scheduling、model_inference、tools_skills 为接口占位。

## 关键设计

1. **manifest 单一事实来源**：`domains/manifest.json` 记录每域档位与证据，代码与文档均从这里读。
2. **权限即治理**：权限不是配置项，是能力档位的函数——`governance/permissions.py` 把「能力定权限」落成硬约束，越权在闸门层拦截。
3. **一切留痕**：审计日志与评级台账都是 append-only 哈希链，单条篡改即断链，`verify()` 一键核验。
4. **纯标准库**：零第三方依赖，Python 3.8+ 可跑。

## 目录

```
core/        内核闭环
domains/     12 能力域（manifest.json + 实现/占位）
governance/  闸门、权限、审计
rating/      档位、网格、台账
seeds/       核验过的稳定陈述种子（registry.json + 加载器 + 复核测试）
ledger/      评级台账 rating_ledger.json（入库，对外口径唯一来源）；运行期审计与快照（jsonl/memory，gitignore）
tests/       冒烟测试
```
