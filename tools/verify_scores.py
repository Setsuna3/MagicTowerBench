"""Recompute the v1.0 scores from public results. No game files or network required."""
from pathlib import Path
import csv
import json
import math
import sys

# Per-task HP coordinates. The 90% point is calculated without integer rounding.
ANCHORS = {
    'spike_tower': (23, 88),
    'cabin': (1650, 5010),
    'wilds': (14817871, 30006506),
    'illusion_tower_1': (12300, 658077),
    'haunted_mansion': (3358453, 40580368),
    'mystic_stone_realm_2': (127087870, 695846779),
}
WEIGHT = dict(
    steel_plains=6, sapphire_tree=6, white_star_emperor=8,
    spike_tower=6, cabin=6, wilds=6,
    illusion_tower_1=10, haunted_mansion=10, mystic_stone_realm_2=12,
    magic_tower_50f=15, fates_finale_ch1=15,
)
WHITE = ((0,0),(13990815,10),(131920922,20),(168539914,30),(184062897,60),(185833590,100))
# The last 10 points are awarded only at the proven optimum.
WHITE_CURVE = WHITE[:-1] + ((WHITE[-1][0], 90),)
TREE_CURVE = ((626844,0),(1058411,30),(1312448,60),(1357038,90))

def interp(x,knots):
    for (lo,a),(hi,b) in zip(knots,knots[1:]):
        if x<=hi:
            return a+(b-a)*max(0,x-lo)/(hi-lo)
    return knots[-1][1]

def grass_score(hp):
    return 100 if hp >= 139 else 50 + 40 * hp / 139

def white_score(hp):
    return 100 if hp >= WHITE[-1][0] else interp(hp, WHITE_CURVE)

def tree_score(hp):
    return 100 if hp >= TREE_CURVE[-1][0] else interp(hp, TREE_CURVE)

def score(row):
    c=row['task']
    status=row['status']
    if status in ('excluded','running'):
        return None
    if status=='no_score':
        return 0.
    if status=='partial':
        if c=='magic_tower_50f':
            assert 1<=row['milestone']<=4
            return 5*row['milestone']
        assert c=='fates_finale_ch1'
        return {'supply':5,'arena':10,'lava':20,'cooled':25}[row['milestone']]
    assert status=='win'
    h=row['hp']
    assert h>0
    if c=='steel_plains':return grass_score(h)
    if c=='sapphire_tree':return tree_score(h)
    if c=='white_star_emperor':return white_score(h)
    if c in ANCHORS:
        b,r=ANCHORS[c]
        return interp(h,[(0,0),(b,30),(b+0.95*(r-b),90),(r,100)])
    if c=='magic_tower_50f':return interp(h,[(0,30),(.9*26165,90),(26165,100)])
    if c=='fates_finale_ch1':return min(100,30+70*row['inventory_v2']/56.04)
    raise ValueError(c)

def check(folder):
    data=json.loads((folder/'scores.json').read_text(encoding='utf-8'))
    with (folder/'scores.csv').open(encoding='utf-8-sig',newline='') as f:
        tab=list(csv.DictReader(f))
    rows=data['results']
    assert len(tab)==len(rows)==len(WEIGHT)*len(data['models'])
    assert [t['key'] for t in data['tasks']]==list(WEIGHT)
    totals={m:{} for m in data['models']}
    for r,t in zip(rows,tab):
        assert {k:'' if v is None else str(v) for k,v in r.items()}==t
        m,c=r['model'],r['task']
        assert c not in totals[m] and WEIGHT[c]==r['max_points']
        x=score(r)
        if x is None:
            assert r['points'] is None
            continue
        v=x*WEIGHT[c]/100
        assert math.isclose(v,r['points'],abs_tol=1e-8),(m,c,v,r['points'])
        totals[m][c]=v
    common=[c for c in WEIGHT if all(c in t for t in totals.values())]
    assert common==[data['tasks'][i]['key'] for i in data['common']]
    print(len(common),'common tasks, maximum',sum(WEIGHT[c] for c in common))
    for value,name in sorted(((sum(t[c] for c in common),m) for m,t in totals.items()),reverse=True):
        print(name,format(value,'.4f'))
    print('Verified',sum(map(len,totals.values())),'scores')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Run Python without -O')
    check(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1] / "leaderboard" / "data")
