"""2024년 마시는 물 검사(지하수 시설)에서 무엇이 기준을 넘었는지, 질산성질소가 기준 가까이에 얼마나 있는지 센다. data/nitrate.json에 합계만 적는다."""
import collections
import json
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


def main():
    rows = [r for r in read('tap2024') if r['수원'].strip() == '지하수']
    get = lambda c: [v for r in rows if (v := number(r[c])) is not None]
    reg = collections.defaultdict(list)
    for r in rows:
        reg[region(r['수도사업자'], r['소재지'])].append(number(r['질산성질소']))
    raw = [v['2024'] for v in sites('비소').values() if '2024' in v]
    old = [a for v in sites('비소').values() for y, a in v.items() if y < '2024']
    n = get('질산성질소')
    return {'n': len(rows), 'over': {c: sum(v > l for v in get(c)) for c, l in LIMITS.items()},
            'around': {c: around(get(c), l, STEP[c]) for c, l in LIMITS.items()},
            'raw_arsenic': {'2015~2023': around(old, .01, .001), '2024': around(raw, .01, .001)},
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
