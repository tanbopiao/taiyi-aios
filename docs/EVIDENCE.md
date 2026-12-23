# EVIDENCE · 声称即对账

## 声称即对账表

| 产品声称 | 证据类型 | 如何复现 | 预期结果 |
| --- | --- | --- | --- |
| 12 能力域×自治五档评级框架自评 | 功能实测 | python3 self_assess.py | 打印 12 域网格与整体档位 |
| 评级台账哈希链式可溯；对外口径唯一来源为已归档 ledger/rating_ledger.json | 功能实测 | python3 self_assess.py --record 后核对 ledger/rating_ledger.json | 快照与归档台账分离，不混用 |
| 47 项测试全绿为基线 | 自测脚本 | python3 -m pytest tests/ -q | 47 passed |

> 定性声称以文档审读与结构核对为准；可跑命令以本机重跑为准。

## 一键复现

```bash
python3 self_assess.py              # 自评：打印 12 域网格与整体档位
python3 -m pytest tests/ -q
```

## 回链

维护者站点与成果总册：[huodouai.com](https://huodouai.com)
