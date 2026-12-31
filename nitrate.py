"""2024년 마시는 물 검사(지하수 시설)에서 무엇이 기준을 넘었는지, 질산성질소가 기준 가까이에 얼마나 있는지 센다. data/nitrate.json에 합계만 적는다."""
import collections
import csv
import io
import json
import random
import statistics

from build import HERE, number, read, region, sites, tap

LIMITS = {'질산성질소': 10, '비소': .01, '불소': 1.5, '우라늄': 30}   # 먹는물 수질기준 별표 1. 우라늄만 µg/L, 나머지는 mg/L
STEP = {'질산성질소': 1, '비소': .001, '불소': .1, '우라늄': 3}        # 기준의 10분의 1(불소는 적힌 자리인 0.1)


def around(values, limit, step):
    """기준 바로 아래 한 칸 (limit-step, limit]와 바로 위 한 칸 (limit, limit+step]에 든 수"""
    e = step * 1e-6
    return [sum(limit - step + e < v <= limit + e for v in values), sum(limit + e < v <= limit + step + e for v in values)]


def bins(values, top=16):
    """(0,1], (1,2] ... 마지막 칸은 top보다 큰 값. 0은 첫 칸에 넣는다."""
    out = [0] * (top + 1)
    for v in values:
        out[min(top, max(0, -int(-(v - 1e-9) // 1) - 1))] += 1
    return out


def network(col=5):
    """국가지하수관리측정망의 [측정소, 값]. 5는 질산성질소, 7은 비소 칸이다. 나라가 재는 관정이라 마시는 물 기준을 통과할 까닭이 없다. '불검출'은 0, 못 잰 것은 뺀다."""
    for y in (2020, 2022, 2024):
        for r in list(csv.reader(io.StringIO((HERE / 'work' / f'net{y}.csv').read_bytes().decode('cp949'))))[1:]:
            v = 0.0 if r[col].strip() == '불검출' else number(r[col].strip())
            if v is not None:
                yield r[0], v


def edge(pairs, limit=10, times=2000):
    """기준의 0.8배 넘고 기준 이하, 기준 넘고 1.2배 이하(질산성질소는 8~10과 10~12), 뒤를 앞으로 나눈 비율의 95% 범위. 같은 측정소를 통째로 다시 뽑는다."""
    g = collections.defaultdict(lambda: [0, 0])
    for k, v in pairs:
        x = v / limit * 10
        g[k][0] += 8 + 1e-6 < x <= 10 + 1e-6
        g[k][1] += 10 + 1e-6 < x <= 12 + 1e-6
    q, rnd = [x for x in g.values() if any(x)], random.Random(1)
    s = sorted(sum(x[1] for x in z) / max(1, sum(x[0] for x in z)) for z in (rnd.choices(q, k=len(q)) for _ in range(times)))
    return [sum(x[0] for x in q), sum(x[1] for x in q), [round(s[int(times * .025)], 2), round(s[int(times * .975)], 2)]]


def wells():
    """측정망의 {(측정소, 암반·충적 등): {해: 그해 첫 질산성질소 값}}"""
    out = collections.defaultdict(dict)
    for y in (2020, 2022, 2024):
        rows = list(csv.reader(io.StringIO((HERE / 'work' / f'net{y}.csv').read_bytes().decode('cp949'))))[1:]
        for r in sorted(rows, key=lambda r: r[2]):
            v = 0.0 if r[5].strip() == '불검출' else number(r[5].strip())
            if v is not None:
                out[r[0], r[1].strip()].setdefault(y, v)
    return out


def later(histories, times=2000):
    """앞 해의 값으로 나누어, 2년 뒤 10을 넘은 [수, 관정, 95% 범위(%)]. 같은 측정소를 통째로 다시 뽑는다."""
    names, g = ('5 이하', '5~8', '8~10', '10 넘음'), collections.defaultdict(lambda: collections.defaultdict(list))
    for (place, _), v in histories.items():
        for y in v:
            if y + 2 in v:
                g[names[sum(v[y] > x for x in (5, 8, 10))]][place].append(v[y + 2] > 10)
    out = {}
    for k in names:
        q, rnd = list(g[k].values()), random.Random(1)
        if q:
            s = sorted(sum(map(sum, z)) / sum(map(len, z)) for z in (rnd.choices(q, k=len(q)) for _ in range(times)))
            out[k] = [sum(map(sum, q)), sum(map(len, q)), [round(100 * s[int(times * x)]) for x in (.025, .975)]]
    return out


def main():
    rows = [r for r in read('tap2024') if r['수원'].strip() == '지하수']
    get = lambda c: [v for r in rows if (v := number(r[c])) is not None]
    reg = collections.defaultdict(list)
    for r in rows:
        reg[region(r['수도사업자'], r['소재지'])].append(number(r['질산성질소']))
    raw = [v['2024'] for v in sites('비소').values() if '2024' in v]
    old = [a for v in sites('비소').values() for y, a in v.items() if y < '2024']
    n = get('질산성질소')
    net = list(network())
    return {'n': len(rows), 'over': {c: sum(v > l for v in get(c)) for c, l in LIMITS.items()},
            'around': {c: around(get(c), l, STEP[c]) for c, l in LIMITS.items()},
            'raw_arsenic': {'2015~2023': around(old, .01, .001), '2024': around(raw, .01, .001)},
            'edge': {'마을 수도': edge(enumerate(n)), '측정망': edge(net), '원수 비소': edge([(k, a) for k, v in sites('비소').items() for a in v.values()], .01), '측정망 비소': edge(network(7), .01)}, 'net': [len({k for k, _ in net}), len(net), sum(v > 10 for _, v in net)],
            'later': later(wells()),
            'bins': bins(n), 'near': sum(8 < v <= 10 for v in n), 'median': statistics.median(n), 'max': max(n),
            # 시군: [시설, 가운데값, 8 넘고 10 이하, 10 넘음]
            'region': {k: [len(v), round(statistics.median(v), 1), sum(8 < x <= 10 for x in v), sum(x > 10 for x in v)]
                       for k, v in sorted(reg.items()) if len(v) >= 5}}


if __name__ == '__main__':
    d = main()
    (HERE / 'data/nitrate.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print({k: v for k, v in d.items() if k != 'region'}, len(d['region']))
    b = d['bins']; print([round(y / x, 2) for x, y in zip(b, b[1:])])
    print('시군 이름 이상', [k for k in d['region'] if len(k.split()) > 2 or not k])
