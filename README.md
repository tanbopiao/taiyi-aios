# 太一 · AI OS 基座

[中文](README.md) | English

> **Taiyi · AI OS Foundation** — an AI operating-system base built on a 12-capability-domain × 5-level autonomy rating framework. Capabilities define permissions; hash-chained rating ledgers keep every claim verifiable. Pure Python.

> 保存网络锚点：[github.com/tanbopiao](https://github.com/tanbopiao)（网络枢纽）· [huodouai.com](https://huodouai.com)（维护者站点）· 对齐收编网络装修标准
智能体系统长大之后，往往是这样一幅图景：网关、记忆、台账、工具、各个作品仓各自成形，靠桥接和约定拼在一起——每个模块单看都能跑，合起来却没有一个统一的底座托住它们。房间越盖越多，梁和地基却一直是借来的。

太一就是那块地基。它不是再多一个模块，而是把「嫁接」变成「融合」的接入面：

- **12 能力域是统一的插槽**——任何能力按域归位，不再各说各话；
- **五关闸门与四层权限是统一的行为语言**——所有动作过同一套闸，能力档位决定权限边界；
- **链式评级台账是统一的记账方式**——档位与证据 append-only、SHA-256 链式哈希，篡改即断链，对外口径一律从台账出。

融合为一，不是把所有模块捏成一团，而是让它们第一次有了长成一体的可能。

以「12 能力域 × 自治五档」评级框架为骨架：能力域定覆盖面，自治程度定级，权限与能力联动。

## 它跑起来是什么样

评级自评四步流程的实际输出（12 域逐格评定、木桶定档、台账验链）：

<p align="center">
  <img src="docs/demo-self-assess.svg" alt="太一基座评级自评演示：12 能力域逐格评定，木桶 A1 定档，链式哈希台账校验通过" width="560">
</p>

## 架构总览

体系全景（五层 + 双桥接通道）：

<p align="center">
  <img src="docs/architecture-overview.svg" alt="太一 · AI OS 体系全景架构图：对外接口层（ATH/A2A）→ 工具层（MCP/技能包）→ 太一·AI OS 基座 → 云端双内核 → 璇玑总仓，侧挂种子投喂与审计互通" width="480">
</p>

基座运行级主链路：

```
任务 → ①任务接入(限幅) → ②五关闸门(校验/净化/授权/限幅/审计)
     → ③权限闸(读/写/执行/审批 × 能力档位联动)
     → ④执行管控(重试/超时) → ⑤输出交付 + 审计留痕
                      ↘ 评级台账(append-only 哈希链)
```

## 评级框架

- **评级主轴**：A1 人工全程 → A2 人工监督 → A3 异常介入 → A4 条件自治 → A5 自治闭环。等级不是能力多少，是人退到多远。
- **12 能力域**：任务接入、任务规划、智能体编排、资源调度、执行管控、上下文记忆、模型推理、工具与技能、多体通信、输出与交付、可信与治理、权限等级。
- **聚合口径**：木桶——整系统等级取各域最低档，弱域如实填报，不以加权抬高等级。
- **能力定权限**：读操作基础档即可，写 A2、执行 A3、审批等敏感操作 A4 并强制审计；档位不够，权限不开放。
- **评级台账**：append-only + SHA-256 链式哈希，篡改即断链；对外口径一律从台账出。
- **符号消歧**：本仓 A1–A5 刻画**自治程度**（谁在驱动），与体系《智能体操作系统能力评级标准》中刻画**能力等级**的 L1–L5 分轴不同义，互不换算。
- **信通院对照注**（2026-12-07 宗源确认）：12 域中前 10 域（任务接入、任务规划、智能体编排、资源调度、执行管控、上下文记忆、模型推理、工具与技能、多体通信、输出与交付）与信通院《智能体操作系统能力评价方法》十大维度同名同轴，对齐天然成立；可信与治理、权限等级为体系自加域，对应院方「功能可信、权限可靠」可信要求，保留不删并；院方「行为可干预」暂无独立域，记观察点。A1–A5 对 AICloudMSP 五级仅作影射参照，不申报、不对表。

详见 [docs/RATING-SPEC.md](docs/RATING-SPEC.md) 与 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 快速开始

```bash
# 自评：打印 12 域网格与整体档位
python3 self_assess.py

# 写入评级台账（快照；追加到 ledger/ratings.jsonl 运行期快照，gitignore）
python3 self_assess.py --record
# 注意：对外口径唯一来源是已归档的 ledger/rating_ledger.json（入库），
# 与 --record 写入的运行期快照 ratings.jsonl 是两个文件，不混用。

# 跑测试（pytest 口径，47 项全绿为基线）
python3 -m pytest tests/ -q

# 或用标准库
python3 -m unittest discover -s tests -v
```

```python
from core.kernel import TaiyiKernel
from governance import permissions as perm

kernel = TaiyiKernel()
# A1 档位：读操作放行
kernel.submit({"id": "t1", "action": "echo", "domain": "execution_control"}, op=perm.READ)
# A1 档位（task_ingest 域）：执行权不开放，越权自动拦截
kernel.submit({"id": "t2", "action": "run", "domain": "task_ingest"}, op=perm.EXECUTE)  # PermissionDenied
```

## 当前状态

v0.3：执行管控域升 A3（批量执行＋异常介入路径：失败率熔断、人工复位）、多体通信域升 A2（消息信封完整性哈希＋握手协议）、输出与交付域升 A2（内容安全检查：违禁模式/敏感号码/长度）。整体档位仍为 A1（木桶口径，如实填报）。已实现 9/12 域：任务接入限幅、任务规划 DAG、智能体编排路由、执行管控（重试/超时/批量/熔断）、多体通信（信封/握手）、输出交付（内容安全）、上下文记忆（文件持久化）为功能实现；五关闸门、四层权限闸为骨架级（链路贯通、规则为演示级黑名单与固定档位映射，自动化程度待后续版本提升），评级台账与自评 CLI 可用。其余域为接口占位，按评级流程逐域升级。

## 进化路线

见 [docs/ROADMAP.md](docs/ROADMAP.md)：按季度评级节奏推进，弱域优先；重大变更触发复评。

## 文档

- [变更日志](CHANGELOG.md)：各版本显著变更。
- [术语表](docs/GLOSSARY.md)：项目隐喻与通用术语对照，新贡献者建议先读。
- [评级规范](docs/RATING-SPEC.md)：12 能力域 × 自治五档的评级口径。
- [架构说明](docs/ARCHITECTURE.md)：内核闭环与组件设计。
- [工程化阶段分级与自治档判据规范（草案）](docs/specs/工程化阶段分级与自治档判据规范-v0.1-draft.md)：E0–E4 工程化阶段轴与自治档客观判据，v0.1 草案待评审。
- [评审门对齐与证据补强清单（草案）](docs/specs/评审门对齐与证据补强清单-v0.1-draft.md)：逐域缺口、横向基础项与优先级，v0.1 草案待评审。

## 许可证

Apache License 2.0

<!-- PORTAL:START (auto portal links, do not remove) -->

---

<p align="center">
  🌐 <a href="https://www.huodouai.com">火斗云智AIOS · 官网</a> ｜
  🧩 <a href="https://www.modelscope.cn/profile/zongyuanroot">魔搭 · ModelScope</a> ｜
  🧭 <a href="https://github.com/tanbopiao#从这里开始--start-here">更多作品 · 门面导航</a>
</p>

<p align="center"><sub>Portal links auto-appended · 只增不覆盖 · Powered by 火斗云智AIOS</sub></p>
<!-- PORTAL:END -->


## Contact / 联系

- Email: [195162494@qq.com](mailto:195162494@qq.com)
- Website / 官网: [huodouai.com](https://www.huodouai.com)


## FAQ

**What is taiyi-aios?**
太一 · AI OS 基座 (taiyi-aios) — 智能体系统长大之后，往往是这样一幅图景：网关、记忆、台账、工具、各个作品仓各自成形，靠桥接和约定拼在一起——每个模块单看都能跑，合起来却没有一个统一的底座托住它们。房间越盖越多，梁和地基却一直是借来的。. It is an original work of the tanbopiao preservation network, aligned with the network's curation standard and actively maintained.

**Who maintains this repository?**
The [tanbopiao preservation network](https://github.com/tanbopiao) — maintainer site: [huodouai.com](https://huodouai.com).

**Is this part of a larger network?**
Yes. It belongs to the [tanbopiao preservation network](https://github.com/tanbopiao), whose curation standard this repository follows; see [huodouai.com](https://huodouai.com) for the maintainer site.

## Agent 一键接入

```bash
python3 self_assess.py              # 自评：打印 12 域网格与整体档位
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)
