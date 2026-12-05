# 评审记录：trust_governance 域补强（闸门留痕与规则可注入）

> 评审对象：分支 `feat/trust-governance-audit`，提交 `a05c1f9`。
> 评审方式：独立复核，逐条对照主干代码、既有测试与 manifest 实核。
> 评审日期：2026-12-05。本记录闭合评审门第 5 项（review_record）。

## 五项门逐项结论

| 门 | 结论 | 依据 |
|---|---|---|
| spec_compliance 规范符合性 | 通过 | 改动对齐既有五关结构；manifest 的 evidence 字段按实测回填，附测试名与代码路径；未改动能力域档位字段 |
| naming 命名口径 | 通过 | 新增方法 `stats`/`records` 与常量 `DEFAULT_BANNED` 沿用仓内 snake_case 惯例；未引入新的对外隐喻 |
| engineering 工程质量 | 通过 | 全量 55 项测试通过（既有 47 + 新增逐域 8）；纯标准库、无第三方依赖；向后兼容用例覆盖无审计句柄、无自定义规则的缺省路径 |
| semantic_alignment 语义层对齐 | 通过 | 五关顺序、权限闸分层口径未变；自治档 level 仍为 1（A1），未越级抬档；拦截留痕只作 A3 方向的证据铺垫，不构成当前定档依据 |
| review_record 评审记录入档 | 通过（本记录补入） | 即本文件，随分支入档 |

## 改动明细

| 文件 | 改动 |
|---|---|
| `governance/gates.py` | 被拒事件先写审计台账（门名、原因、任务号、域）；禁词表改为可注入、缺省沿用原三条；配额放行/拒绝计数；新增 `stats()` |
| `domains/trust_governance.py` | Facade 透传闸门计数 `stats()` 与审计条目快照 `records()`；`vet` 入口签名不变 |
| `tests/test_trust_governance.py` | 新增 8 项逐域用例：净化/结构非法拦截留痕、规则可注入、配额计数、审计链可验、向后兼容、Facade 计数与记录透传 |
| `domains/manifest.json` | trust_governance 的 evidence 按实测回填；level 保持 1 |

## 事实核对

- 新增 8 项用例在临时审计文件上运行，拦截条目写入后 `AuditLog.verify()` 仍为 True；
- 缺省禁词仍为 `rm -rf`、`DROP TABLE`、`<script>`，既有冒烟断言不受影响；
- 未在役：本补强为实现程度证据，未达 30 天 / 1 万次 / 90 天留存门槛，不计在役计分。

## 边界与遗留

- 闸门规则仅进程内计数，未接外部限流；配额可观测性后续可再接持久化；
- 台账落点统一（H1）、逐域测试框架拆分（H2）为本清单另列专项，未在本次范围内；
- 本记录为动码补强评审；合并主干仍须拍板授权。
