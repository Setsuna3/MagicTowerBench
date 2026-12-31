# MagicTowerBench

**Can AI beat Magic Tower? How close can it get to optimal play?**

[中文](README.zh-CN.md) · [Leaderboard](https://setsuna3.github.io/MagicTowerBench/) · [Tasks](docs/tasks.md) · [Protocol](docs/protocol.md) · [Scoring](docs/scoring.md) · [Quick start](#quick-start) · [Citation](CITATION.cff)

MagicTowerBench includes [11 tasks](docs/tasks.md) across three categories — Fundamentals (3), Optimization (6), and Long-term Strategy (2). Agents have 30 or 60 minutes per task to write Python code and test routes in a simulator, with each task scored on the best valid route found within the time limit.

![Combat order in Steel Plains, Moon Mirage in the Wilds, and a shop decision in Magic Tower 50F](leaderboard/assets/decisions.en.png)

## Results · v1.0

<!-- top-five -->

Top 5 of 13 models by overall score.

| Model | Overall | Clears | Fundamentals | Optimization | Long-term Strategy |
|---|---:|---:|---:|---:|---:|
| GPT-6.3 Astra | **93.74** | **11** | **20.00** | **48.26** | **25.48** |
| GPT-6.2 Astra | 86.91 | **11** | **20.00** | 46.97 | 19.93 |
| Gemini Neon | 69.71 | 10 | **20.00** | 41.18 | 8.53 |
| GPT-6.2 Sol | 68.91 | 10 | **20.00** | 44.02 | 4.89 |
| GPT-6 Astra | 68.39 | 10 | 19.16 | 43.57 | 5.66 |

<!-- /top-five -->

**[Full leaderboard](https://setsuna3.github.io/MagicTowerBench/)** · [Per-task scores](leaderboard/data/by-task.en.json) · [Interaction logs and routes](https://github.com/Setsuna3/MagicTowerBench/releases/download/v1.0/trajectories.zip)

## Quick start

Use Python 3.10+ to export the task package for *The Wilds*.

```bash
python3 tools/evaluate.py export wilds runs/wilds
```

Send the agent the contents of `runs/wilds/prompt.txt` and set its working directory to `runs/wilds/public/`. Once it saves `answer.json`, run the judge from the repository root.

```bash
python3 tools/evaluate.py judge wilds runs/wilds/public/answer.json
```

[Local evaluation](docs/local.md) · [Evaluation configurations](docs/config.md) · [Optimality proofs](docs/appendix/README.md) · [Acknowledgments](ACKNOWLEDGMENTS.md) · [License](LICENSE)

The benchmark code is released under the MIT License. Third-party materials remain subject to their respective terms.
