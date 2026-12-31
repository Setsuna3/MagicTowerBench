# MagicTowerBench

**AI 能打通魔塔吗？离最优解还有多远？**

[English](README.md) · [榜单](https://setsuna3.github.io/MagicTowerBench/zh.html) · [题目](docs/tasks.md) · [评测方法](docs/protocol.md) · [计分规则](docs/scoring.md) · [快速开始](#快速开始) · [引用](CITATION.cff)

MagicTowerBench 包含 [11 道题目](docs/tasks.md)，分为拆塔基础（3 题）、综合优化（6 题）和长程战略（2 题）。每题限时 30 或 60 分钟，智能体编写 Python 程序，用模拟器反复试走，按限时内的最佳合法路线计分。

![钢铁草原的打怪顺序、野外的镜花水月和魔塔 50 层的商店选择](leaderboard/assets/decisions.png)

## 评测结果 · v1.0

<!-- top-five -->

共 13 款模型参评，按总分列出前五名。

| 模型 | 总分 | 通关题数 | 拆塔基础 | 综合优化 | 长程战略 |
|---|---:|---:|---:|---:|---:|
| GPT-6.3 Astra | **93.74** | **11** | **20.00** | **48.26** | **25.48** |
| GPT-6.2 Astra | 86.91 | **11** | **20.00** | 46.97 | 19.93 |
| Gemini Neon | 69.71 | 10 | **20.00** | 41.18 | 8.53 |
| GPT-6.2 Sol | 68.91 | 10 | **20.00** | 44.02 | 4.89 |
| GPT-6 Astra | 68.39 | 10 | 19.16 | 43.57 | 5.66 |

<!-- /top-five -->

**[完整榜单](https://setsuna3.github.io/MagicTowerBench/zh.html)** · [逐题得分](leaderboard/data/by-task.json) · [交互记录与路线](https://github.com/Setsuna3/MagicTowerBench/releases/download/v1.0/trajectories.zip)

## 快速开始

用 Python 3.10+ 导出「野外」题包。

```bash
python3 tools/evaluate.py export wilds runs/wilds
```

将 `runs/wilds/prompt.txt` 发给智能体，以 `runs/wilds/public/` 为工作目录。智能体保存 `answer.json` 后，在仓库根目录判分。

```bash
python3 tools/evaluate.py judge wilds runs/wilds/public/answer.json
```

[本地评测](docs/local.md) · [参赛配置](docs/config.md) · [最优性证明](docs/appendix/README.md) · [致谢](ACKNOWLEDGMENTS.md) · [许可证](LICENSE)

评测代码采用 MIT 许可证，第三方材料遵循各自的授权条款。
