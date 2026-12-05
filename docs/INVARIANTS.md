# 太一基座不变量清单（INVARIANTS）

本表是**文档与代码的契约**，不是说明文档。每一行对应 `governance/invariants.py` 里一个
可执行断言对象；`tools/doc_guard.py` 双向核对：表里有、代码里必须有；代码里有、表里必须有。
缺任何一边，CI 红。

改动纪律：
1. 先在本表登记 `INV-*`（写清口径与代码锚点）；
2. 再在 `governance/invariants.py` 加同名断言与反向用例；
3. 最后才改实现。倒过来做，就是又回到“写在文档里”的老路。

| 编号 | 口径（一句话） | 代码锚点 |
|---|---|---|
| INV-ANCHOR-01 | 任何执行者第一步必须 boot；无 receipt 不得提交任务 | core/anchor.py::verify |
| INV-ANCHOR-02 | 策略（manifest 或不变量集）变更后，旧 receipt 立即失效 | core/anchor.py::policy_digest |
| INV-GATE-05 | 闸门必须实跑五关：校验→净化→授权→限幅→审计；授权不可在闸门外省略 | governance/gates.py::FiveGates.run |
| INV-SANITIZE-01 | 净化必须先归一化再匹配：多空格/制表符/全角等变体一律拦截 | governance/gates.py::_normalize |
| INV-SANITIZE-02 | 净化不得误伤：正常中文与普通文本必须放行 | governance/gates.py::FiveGates._gate_sanitize |
| INV-ENVELOPE-01 | 信封完整性失败必须阻断执行，不得只报不拦 | domains/multi_agent_comms.py::Envelope.run |
| INV-TIMEOUT-01 | 超时必须按截止时间返回，不得等执行体跑完再算账 | domains/execution_control.py::Executor._run_one |
| INV-RATING-SCHEMA-01 | 评级台账必须带复核人/核验人与在役证据；无复核不得晋升；档位只允许 1–5 | rating/ledger.py::RatingLedger.append |
| INV-UPTIME-01 | 在役天数只映射到 1–5 档，且不得向未登记域名写档位 | rating/uptime.py::InServiceCounter.settle |
| INV-SEED-HASH-01 | 种子的核验状态与证据必须纳入哈希：改 status/evidence 必须断链 | seeds/loader.py::_hash_payload |
| INV-EVO-EVIDENCE-01 | 五项评审门必须凭可机验证据通过，自报 true 一律拦截 | evolution/kernel.py::EvolutionKernel.review |
| INV-EVO-TRACE-01 | 被拦截的种子必须落台账，不得只留在内存报告里 | evolution/kernel.py::EvolutionKernel.cycle |
| INV-DAG-ANCHOR-01 | 三本账的 Merkle 根必须逐日落外部锚，整账重写必须与锚对不上 | ledger/anchor.py::anchor_roots |

## 三条元规则（对本表本身生效）

- **META-INV-01**：禁止出现“只在文档里、没有 INV 编号”的红线句。新增红线必须先进本表。
- **META-INV-02**：INV 只能加，不能删。确需废止时标 `status: retired` 并保留原文与废止理由。
- **META-INV-03**：每条 INV 必须自带一个“反例”（曾能绕过的写法），否则视为没写完。
