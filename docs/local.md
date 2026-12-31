# 本地评测

使用 Python 3.10+，在仓库根目录运行。导出题包和判分只需 Python 标准库。

## 选择题目

从[题目列表](tasks.md)查找题号，或运行以下命令检查模拟器并查看各题时限。

```bash
python3 tools/evaluate.py check
```

## 用自己的智能体

以野外为例，将题包导出到新目录。

```bash
python3 tools/evaluate.py export wilds runs/wilds
```

1. 将 `runs/wilds/prompt.txt` 作为首条用户消息，仅挂载 `runs/wilds/public/` 作为选手工作目录。
2. 每轮在沙箱内运行选手回复的 Python 代码，返回程序输出。工作目录跨轮保留。
3. 选手将路线保存为 `answer.json`，内容为 JSON 整数数组。钢铁草原也可直接回复数组，由客户端写入文件。
4. 每次保存后，在裁判端运行以下命令，保留限时内的最高分。

```bash
python3 tools/evaluate.py judge wilds runs/wilds/public/answer.json
```

`status` 表示完成情况，`score` 是得分率，`points` 是计入总榜的分数。非法动作的原因见 `error`。

## 自动跑限时会话

在 Linux 上安装 bubblewrap、util-linux 和 Python 3。使用专用的非特权环境，在宿主层限制进程数和磁盘用量。以下示例连接兼容 Chat Completions 的本地服务。

```bash
python3 tools/run_agent.py wilds --output runs/wilds-api \
  --base-url http://127.0.0.1:8080/v1 --model MODEL_ID
```

- 每场指定新的输出目录。程序在沙箱预检后开始计时，自动试算、反馈和判分，详见[评测方法](protocol.md)。
- 默认请求 `high` 推理档位，使用服务默认值时加 `--effort omit`。连接远程服务时使用 HTTPS，加 `--allow-remote --key-env OPENAI_API_KEY`，密钥从环境变量读取。
- `run.json` 记录成绩和用时，`prompt_sent.txt` 保存实际题面，`candidates.jsonl` 记录候选路线。得分后，`best.json` 和 `answer.json` 保存最佳记录与路线。
