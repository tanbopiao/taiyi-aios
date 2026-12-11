# evals/ — 行为评测层

现有 `tests/` 是代码单测（实现正确性）；本目录补**行为回归**：黄金题集锁定"同样的输入必须得到同样的输出"，防提示词与调度层漂移。

## 黄金题格式（golden/*.json）

```json
{
  "id": "G-001",
  "domain": "trust_governance",
  "input": {"action": "deliver", "content": "示例文本"},
  "expect_contains": ["关键词或行为特征"],
  "expect_not": ["禁止出现的内容"]
}
```

## 回归入口

```
python evals/run.py
```

做两件事：① 跑全量代码单测（unittest discover）；② 校验黄金题集结构完整。任何改动先跑本入口，全绿才过闸。
