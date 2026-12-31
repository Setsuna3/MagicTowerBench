# 附录 · 六道题的最优性证明

以下六题按 v1.0 题包的固定入口和动作规则计算。回放给出一条能达到表中 HP 的路线，各题的证明则说明为什么任何合法路线都无法超过它。

| 题目 | 最优 HP | 证明方法 |
|---|---:|---|
| [钢铁草原](#钢铁草原) | 139 | 按击杀集合做动态规划 |
| [蓝宝石树](#蓝宝石树) | 1,357,038 | 交换相邻块，逐步合并父子节点 |
| [白星皇独立战](white.md) | 185,833,590 | 逐回合保留双方血量的非支配状态 |
| [尖角塔](small.md#尖角塔) | 88 | 按已处理的障碍集合去重 |
| [巫族领地·屋内（前半）](small.md#cabin) | 5,010 | 用简化地图给出剩余损失的下界 |
| [野外](wild.md) | 30,006,506 | 结合区域连通性与气息预算，求总战损下界 |

<details>
<summary>回放六条达到最优值的路线</summary>

将[交互记录](https://github.com/Setsuna3/MagicTowerBench/releases/download/v1.0/trajectories.zip)保存为仓库根目录下的 `trajectories.zip`，在该目录运行以下代码，回放 GPT-6.3 Astra 的六条计分路线。

```bash
python3 - <<'PY'
import json
import sys
from zipfile import ZipFile

sys.path.insert(0, "tools")
from evaluate import simulator

with ZipFile("trajectories.zip") as logs:
    for task in (
        "steel_plains", "sapphire_tree", "white_star_emperor",
        "spike_tower", "cabin", "wilds",
    ):
        run = logs.read(f"trajectories/{task}/gpt-6.3-astra.jsonl")
        route = json.loads(run.splitlines()[-1])["answer"]
        result = simulator(task)(route)
        assert result["won"]
        print(task, result["hp"])
PY
```

</details>

## 钢铁草原

在[模拟器](../../tasks/steel_plains/public/grass.py)中，每次击杀普通怪都会打开它相邻的全部房间，自动收取其中尚未领取的资源。给定已击杀集合 S，初始房间与这些相邻房间的并集就确定了可达区域、三围和能接触的敌人。

**同一集合只需保留最高 HP。** 普通怪的战损只取决于三围，因此较高 HP 的路线可以照走较低 HP 路线的每一步。首领会吸血，但入战 HP 从 h 增加到 h + 1 时，吸血量 ⌊0.34h⌋ 至多增加 1，战后 HP 仍然单调不减。

从空集开始，按集合大小逐层枚举所有能存活的击杀。收齐属性宝石后，既可挑战首领，也可继续打普通怪。首领战前共处理 55,212 个不同的击杀集合，枚举 314,899 次合法转移，其中 9 次击败首领。最佳路线以 4,149 HP 入战，损失 4,010 HP，剩 **139 HP**。

## 蓝宝石树

[地图](../../tasks/sapphire_tree/public/map.json)中共有 823 颗蓝宝石，敌人攻击为 824。即使按零防御计算全部 2,491 次反击，总损失也只有 2,052,584，比初始 HP 少 1。于是所有满足前置关系的顺序都能存活，每颗宝石都恰好为之后的每次反击节省 1 HP。

每个房间的反击次数等于敌人 HP 减 1。把一段连续攻略的房间视为一个块，记宝石总数为 g，反击总次数为 t。对可交换的相邻块 A、B，先打 A 比先打 B 多保留的 HP 为

```text
g(A) × t(B) − g(B) × t(A)
```

交换后防御相同，后续战损不变。因此在两种次序中，g/t 较大的块排在前面，剩余 HP 至少一样多。

**每次选全树中 g/t 最大的非根块 X，接到它的父块末尾。** 初始每个房间各成一块，用虚拟根连接所有入口。在任一最优顺序中，X 的所有祖先最迟排到父块处，后代都排在 X 之后。因此夹在父块与 X 之间的每个块都可以与 X 交换。逐一把 X 向前移到紧随父块的位置，每次都不会降低 HP。

因此合并父块与 X 后仍保留至少一个最优顺序。合并时累加 g 和 t，并把两块的其余子节点接到新块上。重复 100 次后，虚拟根中的顺序即为最优顺序。按[模拟器](../../tasks/sapphire_tree/public/tree_game.py)回放，剩 **1,357,038 HP**。

[计分规则](../scoring.md) · [返回榜单](../../README.zh-CN.md)
