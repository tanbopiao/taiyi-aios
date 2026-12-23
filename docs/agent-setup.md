# Agent 自装手册 — taiyi-aios

## 1. 环境确认

```bash
python3 --version
```

## 2. 安装

```bash
python3 self_assess.py              # 自评：打印 12 域网格与整体档位
python3 self_assess.py --record     # 写入评级台账（运行期快照）
python3 -m pytest tests/ -q         # 跑测试（47 项全绿为基线）
```

## 3. 验证

```bash
python3 -m pytest tests/ -q
```

自检通过即安装成功。

## 4. 首次调用自检

按 README 的快速开始/最小用法跑一遍，输出与 README 预期一致即接入完成。

## 5. 常见问题

- **安装失败**：确认 Python 版本与网络可达；纯标准库实现无需额外系统依赖。
- **自检不过**：先确认在仓库根目录或包已正确安装；再对照 README 的边界说明节。
