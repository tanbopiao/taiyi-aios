---
name: taiyi-aios
description: AI OS 基座：12 能力域 × 自治五档评级框架，能力定权限、五关闸门治理、链式评级台账可验篡改，纯标准库实现。
---

# 太一 · AI OS 基座

当需要给智能体系统做能力域盘点、自治档位评定，或要求评级结论可验证、防篡改时使用。以「12 能力域 × 自治五档」框架评定系统覆盖面与自治程度，能力档位决定权限边界，评级结论落链式哈希台账。

## 用法

```bash
# 自评：打印 12 域网格与整体档位
python3 self_assess.py

# 写入评级运行期快照（对外口径唯一来源是已归档的 ledger/rating_ledger.json）
python3 self_assess.py --record

# 行为回归入口：代码单测 + 黄金题集结构校验
python3 evals/run.py
```

接入与部署方式见 README「快速开始」；评级口径见 docs/RATING-SPEC.md，架构分层见 docs/ARCHITECTURE.md。

## 输出说明

12 能力域逐格评定结果与整体档位（木桶口径，取各域最低档）：每格附证据，权限按档位联动（读基础档、写 A2、执行 A3、审批 A4 并强制审计），评级记录以 append-only SHA-256 链式哈希落台账，`verify()` 一键核验是否被篡改。

## 边界

- 当前各域多为"已实现未在役"（见 domains/manifest.json 证据列），档位如实标注
- 基因层（core/rom_dna.ini）为蓝图，加载与锁死机制属后续演进
- 部署专用件不入公开仓，按脱敏纪律留本地
