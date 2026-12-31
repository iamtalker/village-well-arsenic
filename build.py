"""시설마다 해마다의 원수 비소와 불소를 잇고, 시군별 합계만 data/result.json에 적는다. 시설 이름과 주소는 싣지 않는다."""
import collections
import csv
import io
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
LIMIT = 0.01  # mg/L. 지하수 원수 기준은 먹는물 기준과 같다(상수원관리규칙 제24조제1항제4호)
FLUORIDE = 1.5  # mg/L. 먹는물 수질기준 별표 1 제2호나목. 2.0은 샘물·염지하수의 기준이다
YEARS = [str(y) for y in range(2015, 2026)]
SOURCE = {y: 'raw2022' for y in YEARS[:8]} | {'2023': 'raw2023', '2024': 'raw2024', '2025': 'raw2025'}
SHORT = {'강원특별자치도': '강원', '강원도': '강원', '경기도': '경기', '경상남도': '경남', '경상북도': '경북', '전라남도': '전남',
         '전남광주통합특별시': '전남', '전라북도': '전북', '전북특별자치도': '전북', '충청남도': '충남', '충청북도': '충북'}


def region(name, addr=''):
    name = re.sub(r'\s+', ' ', name).strip()
    if '군위군' in name or '군위군' in addr:
        return '대구 군위군'
    head, _, tail = name.partition(' ')
    return f'{SHORT[head]} {tail}' if head in SHORT else name.replace('광역시', '')


def village(addr):
    m = re.search(r'(\S+[읍면동])\s*(\S+리)?', re.sub(r'\(.*?\)', '', addr))
    return (m[1] + (m[2] or '')) if m else ''


def read(name):
    raw = (HERE / 'work' / f'{name}.csv').read_bytes()
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp949')
    return csv.DictReader(io.StringIO(text))


def number(x):
    try:
        return float((x or '').replace(',', ''))
    except ValueError:
        return None


def sites(col='비소'):
    """{(시군, 이름, 마을): {해: 값}}. 같은 해에 여러 줄이면 큰 값."""
    out = collections.defaultdict(dict)
    for name in sorted(set(SOURCE.values())):
        for r in read(name):
            y, a = r['검사년도'][:4], number(r[col])
            if col == '불소' and y == '2025':  # 이 해의 불소는 모두 0이라 쓰지 않는다
                continue
            if SOURCE.get(y) == name and r['수원'].strip() == '지하수' and a is not None:
                k = (region(r['지역'], r['측정지점주소']), re.sub(r'\s', '', r['소규모수도시설명']), village(r['측정지점주소']))
                out[k][y] = max(a, out[k].get(y, 0))
    return out


def tap(col='비소'):
    out = {}
    for r in read('tap2024'):
        if r['수원'].strip() == '지하수':
            k = (region(r['수도사업자'], r['소재지']), re.sub(r'\s', '', r['시설명']), village(r['소재지']))
            out[k] = max(number(r[col]) or 0, out.get(k, 0))
    return out


def again(histories, limit=LIMIT):
    """3년 안의 다음 검사: [넘은 뒤 또 넘음, 넘은 뒤 검사, 통과 뒤 넘음, 통과 뒤 검사, 넘고-통과-또 넘음, 넘고-통과 뒤 검사]"""
    c = [0] * 6
    for v in histories:
        ys = sorted(v)
        hit = [v[y] > limit for y in ys]
        for i in range(len(ys) - 1):
            if int(ys[i + 1]) - int(ys[i]) <= 3:
                j = 0 if hit[i] else 2
                c[j + 1] += 1
                c[j] += hit[i + 1]
            if i + 2 < len(ys) and int(ys[i + 2]) - int(ys[i]) <= 6 and hit[i] and not hit[i + 1]:
                c[5] += 1
                c[4] += hit[i + 2]
    return c


def passes(histories, limit=LIMIT):
    """3년 안의 다음 검사가 넘은 수 [넘음, 검사]. 마지막으로 넘은 뒤 몇 번 잇달아 통과했는지와, 방금 0으로 나온 곳이 전에 넘은 적이 있는지로 나눈다."""
    c = {k: [0, 0] for k in ('1번', '2번', '3번 이상', '넘은 적 없음', '방금 0, 넘은 적 있음', '방금 0, 넘은 적 없음')}
    for v in histories:
        ys = sorted(v)
        hit = [v[y] > limit for y in ys]
        for i in range(len(ys) - 1):
            if hit[i] or int(ys[i + 1]) - int(ys[i]) > 3:
                continue
            n = next((k for k, h in enumerate(reversed(hit[:i + 1])) if h), None)
            keys = ['넘은 적 없음' if n is None else f'{n}번' if n < 3 else '3번 이상']
            if v[ys[i]] == 0:
                keys.append('방금 0, 넘은 적 ' + ('없음' if n is None else '있음'))
            for k in keys:
                c[k][0] += hit[i + 1]
                c[k][1] += 1
    return c


def without_copies(histories, limit=LIMIT):
    """앞 검사와 값이 똑같은(0 제외) 짝을 뺀 [넘은 뒤 또 넘음, 넘은 뒤 검사]. 옮겨 적은 기록이 있는지 보려는 것"""
    c = [0, 0]
    for v in histories:
        ys = sorted(v)
        for p, q in zip(ys, ys[1:]):
            if int(q) - int(p) <= 3 and v[p] > limit and v[p] != v[q]:
                c[1] += 1
                c[0] += v[q] > limit
    return c


def within(s, limit=LIMIT):
    """같은 시군에서 같은 두 해에 검사한 곳끼리만 견준다. 시군 전체가 재거나 적는 방법이 바뀌어 생긴 되풀이인지 보려는 것.
    [넘은 뒤 검사, 또 넘음, 같은 무리의 이내였던 곳이 넘은 비율로 기대한 수]. 두 가지가 섞이지 않은 무리는 뺀다."""
    g = collections.defaultdict(lambda: [0, 0, 0, 0])
    for k, v in s.items():
        ys = sorted(v)
        for p, q in zip(ys, ys[1:]):
            if int(q) - int(p) <= 3:
                i = 0 if v[p] > limit else 2
                g[k[0], p, q][i] += 1
                g[k[0], p, q][i + 1] += v[q] > limit
    mixed = [x for x in g.values() if x[0] and x[2]]
    return [sum(x[0] for x in mixed), sum(x[1] for x in mixed), round(sum(x[0] * x[3] / x[2] for x in mixed), 1)]


def summary(s, t):
    drop = lambda f: [{y: a for y, a in v.items() if f(k, y)} for k, v in s.items()]
    reg = collections.defaultdict(lambda: {'years': {}, 'n': 0, 'ever': 0, 'twice': 0})
    for k, v in s.items():
        r, hits = reg[k[0]], sum(a > LIMIT for a in v.values())
        r['n'] += 1; r['ever'] += hits > 0; r['twice'] += hits > 1
        for y, a in v.items():
            c = r['years'].setdefault(y, [0, 0]); c[0] += 1; c[1] += a > LIMIT
    groups = {'없음': [0, 0], '있음': [0, 0]}  # 2024년까지 원수가 넘은 적: [시설, 2024년 처리한 물도 넘음]
    for k in s.keys() & t.keys():
        g = groups['있음' if any(a > LIMIT for y, a in s[k].items() if y <= '2024') else '없음']
        g[0] += 1; g[1] += t[k] > LIMIT
    return {'sites': len(s), 'tests': sum(map(len, s.values())), 'ever': sum(r['ever'] for r in reg.values()), 'twice': sum(r['twice'] for r in reg.values()),
            'again': {'전체': again(s.values()), '밀양 빼고': again(drop(lambda k, y: k[0] != '경남 밀양시')), '2015년 빼고': again(drop(lambda k, y: y != '2015')),
                      '2020년부터': again(drop(lambda k, y: y >= '2020')), '청양 2016년 빼고': again(drop(lambda k, y: (k[0], y) != ('충남 청양군', '2016')))},
            'no_copies': without_copies(s.values()), 'within': within(s),
            'passes': {'전체': passes(s.values()), '밀양 빼고': passes(drop(lambda k, y: k[0] != '경남 밀양시'))},
            'tap': {'n': len(t), 'over': sum(a > LIMIT for a in t.values()), 'by_raw': groups},
            'year': {y: [sum(r['years'].get(y, [0, 0])[i] for r in reg.values()) for i in (0, 1)] for y in YEARS},
            'region': {k: {**reg[k], 'years': dict(sorted(reg[k]['years'].items()))} for k in sorted(reg) if reg[k]['n'] >= 5}}


def fluoride(s, t):
    reg = collections.defaultdict(lambda: [0, 0, 0])  # [시설, 한 번이라도 넘은 곳, 두 해 이상 넘은 곳]
    for k, v in s.items():
        hits = sum(a > FLUORIDE for a in v.values())
        for i, x in enumerate((1, hits > 0, hits > 1)):
            reg[k[0]][i] += x
    A = lambda f, limit=FLUORIDE: again([{y: a for y, a in v.items() if f(k, y)} for k, v in s.items()], limit)
    return {'sites': len(s), 'tests': sum(map(len, s.values())), 'ever': sum(r[1] for r in reg.values()), 'twice': sum(r[2] for r in reg.values()),
            'again': {'전체': A(lambda k, y: 1), '청송 빼고': A(lambda k, y: k[0] != '경북 청송군'), '2020년부터': A(lambda k, y: y >= '2020'), '2.0으로': A(lambda k, y: 1, 2.0)},
            'no_copies': without_copies(s.values(), FLUORIDE), 'within': within(s, FLUORIDE), 'tap': {'n': len(t), 'over': sum(a > FLUORIDE for a in t.values())},
            'region': {k: reg[k] for k in sorted(reg) if reg[k][0] >= 5}}


if __name__ == '__main__':
    d = summary(sites(), tap()) | {'fluoride': fluoride(sites('불소'), tap('불소'))}
    (HERE / 'data').mkdir(exist_ok=True)
    (HERE / 'data/result.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print({k: v for k, v in d.items() if k not in ('region', 'fluoride')}, len(d['region']))
    print({k: v for k, v in d['fluoride'].items() if k != 'region'})
    for k, v in d['again'].items():
        print(k, f'{100*v[0]/v[1]:.1f}% {100*v[2]/v[3]:.2f}% {100*v[4]/v[5]:.1f}%')
    top = sorted(d['region'].items(), key=lambda x: -x[1]['twice'])[:6]; print([(k, v['n'], v['ever'], v['twice']) for k, v in top])
