"""Public simulator. Read a JSON list of room IDs from standard input."""

import json
import sys
from pathlib import Path


def replay(game, order):
    rooms = game["rooms"]
    if type(order) is not list or len(order) > len(rooms):
        raise ValueError("expected a list of room IDs")
    done = set()
    defense = 0
    hp = game["hero_hp"]
    for step, i in enumerate(order, 1):
        if type(i) is not int or not 0 <= i < len(rooms) or i in done:
            raise ValueError(f"invalid room at step {step}")
        parent, health, gems = rooms[i]
        if parent != -1 and parent not in done:
            raise ValueError(f"locked room at step {step}")
        hp -= (health - 1) * max(0, game["enemy_atk"] - defense)
        if hp <= 0:
            raise ValueError(f"dead at step {step}")
        defense += gems
        done.add(i)
    return dict(won=len(done) == len(rooms), hp=hp, defense=defense)


if __name__ == "__main__":
    data = json.loads(Path(__file__).with_name("map.json").read_text())
    try:
        print(json.dumps(replay(data, json.load(sys.stdin))))
    except ValueError as e:
        print(json.dumps(dict(won=False, error=str(e))))
