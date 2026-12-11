# 能力域契约模板（domains/_contract_template.md）

`domains/manifest.json` 记录档位与证据；本模板补**接口契约**：每个能力域启用时复制一份，按域命名（如 `execution_control_contract.md`）。

```markdown
# 契约：<域中文名>（<domain_id>）
- 档位：L<n>（取自 manifest.json，不在此改档）
- 输入：<参数、类型、约束>
- 输出：<返回结构、错误形态>
- 不变量：<同输入必同输出；禁止调用的东西>
- 证据：<对应测试文件与评级台账条目>
```

纪律：契约与实现不一致时，以测试和台账为准修契约或修实现，二者必须同一次过闸。
