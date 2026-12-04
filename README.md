# 太一 · AI操作系统基座

以「12 能力域 × 自治五档」评级框架为骨架的 AI OS 底层基座：能力域定覆盖面，自治程度定级，权限与能力联动，评级台账链式可溯。

## 架构总览

```
任务 → ①任务接入(限幅) → ②五关闸门(校验/净化/授权/限幅/审计)
     → ③权限闸(读/写/执行/审批 × 能力档位联动)
     → ④执行管控(重试/超时) → ⑤输出交付 + 审计留痕
                      ↘ 评级台账(append-only 哈希链)
```

## 评级框架

- **评级主轴**：L1 人工全程 → L2 人工监督 → L3 异常介入 → L4 条件自治 → L5 自治闭环。等级不是能力多少，是人退到多远。
- **12 能力域**：任务接入、任务规划、智能体编排、资源调度、执行管控、上下文记忆、模型推理、工具与技能、多体通信、输出与交付、可信与治理、权限等级。
- **聚合口径**：木桶——整系统等级取各域最低档，弱域如实填报，不以加权抬高等级。
- **能力定权限**：读操作基础档即可，写 L2、执行 L3、审批等敏感操作 L4 并强制审计；档位不够，权限不开放。
- **评级台账**：append-only + SHA-256 链式哈希，篡改即断链；对外口径一律从台账出。

详见 [docs/RATING-SPEC.md](docs/RATING-SPEC.md) 与 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 快速开始

```bash
# 自评：打印 12 域网格与整体档位
python3 self_assess.py

# 写入评级台账（快照）
python3 self_assess.py --record

# 跑测试
python3 -m unittest discover -s tests -v
```

```python
from core.kernel import TaiyiKernel
from governance import permissions as perm

kernel = TaiyiKernel()
# L1 档位：读操作放行
kernel.submit({"id": "t1", "action": "echo", "domain": "execution_control"}, op=perm.READ)
# L1 档位：执行权不开放，越权自动拦截
kernel.submit({"id": "t2", "action": "run", "domain": "execution_control"}, op=perm.EXECUTE)  # PermissionDenied
```

## 当前状态

v0.3：执行管控域升 L3（批量执行＋异常介入路径：失败率熔断、人工复位）、多体通信域升 L2（消息信封完整性哈希＋握手协议）、输出与交付域升 L2（内容安全检查：违禁模式/敏感号码/长度）。整体档位仍为 L1（木桶口径，如实填报）。已实现 9/12 域：任务接入限幅、任务规划 DAG、智能体编排路由、执行管控（重试/超时/批量/熔断）、多体通信（信封/握手）、输出交付（内容安全）、上下文记忆（文件持久化）、五关闸门、四层权限闸、评级台账与自评 CLI。其余域为接口占位，按评级流程逐域升级。

## 进化路线

见 [docs/ROADMAP.md](docs/ROADMAP.md)：按季度评级节奏推进，弱域优先；重大变更触发复评。

## 许可证

Apache License 2.0
