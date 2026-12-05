# 太一基座加固报告 · 把“写在文档里的克制”搬进代码

- 版本：v0.3.2 → v0.3.3
- 基线提交：`c1cda5b`（main）
- 加固分支：`fix/restraint-in-code`
- 日期：2026-12-05

## 一句话结论

原来那 12 条“纸糊关节”，现在全部有代码兜着、有断言守着、有反向用例盯着——不是再写一段文档，而是换成**不读文档的 AI 也绕不过去的默认路径**。12/12 复核通过，测试 47 → 73 全绿。

## 五步落地

| 步骤 | 做法 | 文件 |
|---|---|---|
| ① 唯一入口 | 对外只剩 `Runtime.boot()` + `Runtime.submit()`；没 boot 拿 receipt 就抛 `AnchorMissing`。旧 `TaiyiKernel` 降为别名，闸门外单独调权限的旁路彻底删除 | `core/runtime.py`、`core/kernel.py` |
| ② 净化归一化 | 递归取任务里所有字符串（键和值），先 NFKC + 零宽清除 + 空白折叠，再匹配规则；`rm  -rf`、`rm\t-rf`、全角 `ｒｍ`、`rm -r -f`、`DROP  TABLE` 全拦 | `governance/gates.py` |
| ③ 自报换凭据 | 五项评审门必须交 `{uri, sha256, issuer, ts}` 并校验文件哈希；种子 status/evidence 纳入哈希；评级晋升需复核人≠核验人 + 在役证据，档位只准 1–5 | `evolution/kernel.py`、`seeds/loader.py`、`rating/ledger.py`、`rating/uptime.py` |
| ④ boot receipt 前置 | receipt = HMAC(策略指纹 + nonce + 时间 + 操作者)，策略指纹 = manifest 哈希 + 不变量集哈希 + 版本；TTL 12 小时 | `core/anchor.py` |
| ⑤ 外部 Merkle 锚定 | 四本账逐行算叶、算根，追加到 `anchor_roots.jsonl`；整账重写与锚对不上；远端上报缺配置就老实记 `local-only` | `ledger/anchor.py` |

配套：`governance/invariants.py`（13 条可执行红线）+ `docs/INVARIANTS.md`（契约表）+ `tools/doc_guard.py`（文档与代码双向校验）+ `taiko.py`（唯一 CLI）+ `.github/workflows/ci.yml`。

## 12 条缺陷逐条复核（实跑）

| 原缺陷 | 现在的结果 |
|---|---|
| 净化闸四种变体放行 | 5 种变体全拦 |
| 信封篡改只报不拦 | 完整性失败即抛 `EnvelopeError` |
| 超时是事后判定 | 0.05s 设定，0.05s 实际返回 |
| 在役计数器写档位 30 | 写 `new_level=3`、域 `execution_control` |
| 种子改 status 不进哈希 | 改任一字段即 `哈希不匹配` |
| 五项评审门自报 true 即通过 | 缺证据/伪造哈希/文件不存在都拦 |
| 拦截不留痕 | 被拦种子写进化台账 `event="blocked"` |
| 台账缺 reviewer/verifier | v2 必填、须不同人、须在役证据 |
| 五关实际三关 | 五关真跑，审计带五关 trace |
| 版本口径漂移 | 统一 0.3.3 |
| 整账重写洗白 | 台账内部极限如实标注，锚定报不一致 |
| 无 CI | pytest + doc_guard + invariants + 双账完整性 |

## 验证

```
python3 -m pytest -q                        # 73 passed
python3 tools/doc_guard.py                  # 通过（13 条双向一致）
python3 taiko.py invariants                 # total 13, failed []
python3 self_assess.py --anchor --verify     # 评级链通过 / 外部锚定通过
```

## 边界（不吹）

- 挡不住有心人改代码；挡的是不读文档的 AI 无意识跑偏：默认路安全、偏差大声、篡改可发现。
- 超时用线程，线程无法强杀，只保证“到点不再等”。
- 整本台账被整体降格重算，台账自身看不出来，靠外部锚定兜底（用例里写成两层结论）。

## 落地

```
cd taiyi-aios && git checkout -b fix/restraint-in-code
git am 0001-fix-security-v0.3.3.patch
python3 -m pytest -q
```
