在《光明崎岖》钢铁草原收齐所有属性宝石并击败 Boss，合法通关后只比较最终剩余 HP，越高越好。无需杀光普通怪。击杀数、剩余物资、行动步数和耗时均不单独计分。只提交 JSON 整数数组，每个数字是一个要打的敌人编号，从 0 开始。不可重复，最后必须是 11 号 Boss。
可用 echo '[]' | python grass.py stage3_model.txt 查看起点。将 [] 换成你的动作序列可试走。costs 为合法目标和战损。也可导入 grass.Grass('stage3_model.txt')，调用 initial、legal(s)、step(s,i)、won(s)。
战胜一个敌人会自动收取它连接的新房间资源。rooms 和 killed 为已访问房间和已杀敌人的位掩码。游戏对象的 rooms 每项依次是攻、防、魔防、血，adj[i] 是敌人 i 连接的房间位掩码。战斗规则见 grass.py。
