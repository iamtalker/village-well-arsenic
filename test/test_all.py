import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import build
import nitrate

D = json.loads((ROOT / 'data/result.json').read_text(encoding='utf-8'))
PAGE = (ROOT / 'index.html').read_text(encoding='utf-8')
README = (ROOT / 'README.md').read_text(encoding='utf-8')
RAW = (ROOT / 'work/raw2025.csv').exists()


class Rules(unittest.TestCase):
    def test_again(self):
        # 넘음-통과-넘음, 간격이 먼 검사는 세지 않음, 0.01은 기준 안
        self.assertEqual(build.again([{'2015': .02, '2017': 0, '2019': .03}]), [0, 1, 1, 1, 1, 1])
        self.assertEqual(build.again([{'2015': .02, '2020': .02}]), [0] * 6)
        self.assertEqual(build.again([{'2015': .01, '2017': .02}]), [0, 0, 1, 1, 0, 0])
        self.assertEqual(build.again([{'2015': .02, '2016': .02, '2017': .02}]), [2, 2, 0, 0, 0, 0])

    def test_within(self):
        s = {('가', 1, ''): {'2015': .02, '2016': .02}, ('가', 2, ''): {'2015': 0, '2016': .02}, ('가', 3, ''): {'2015': 0, '2016': 0},
             ('나', 1, ''): {'2015': .02, '2016': .02}}  # '나'는 견줄 곳이 없어 빠진다
        self.assertEqual(build.within(s), [1, 1, .5])

    def test_village(self):
        self.assertEqual(build.village('강원도 삼척시 원덕읍 노경리 산 120'), '원덕읍노경리')
        self.assertEqual(build.village('부산광역시 북구 금곡동 410'), '금곡동')


class Text(unittest.TestCase):
    def test_numbers(self):
        a = D['again']
        for k in ('전체', '밀양 빼고'):
            v = a[k]
            for s in (f'{100*v[0]/v[1]:.1f}% ({v[0]}/{v[1]})', f'{100*v[2]/v[3]:.2f}% ({v[2]}/{v[3]:,})', f'{100*v[4]/v[5]:.1f}% ({v[4]}/{v[5]})'):
                self.assertIn(s, README)
        self.assertEqual([f'{100*a[k][0]/a[k][1]:.1f}' for k in ('2015년 빼고', '2020년부터', '청양 2016년 빼고')], ['47.3', '46.0', '47.4'])
        self.assertEqual((D['sites'], D['tests'], D['ever'], D['twice']), (13437, 43158, 732, 252))
        self.assertEqual(D['tap'], {'n': 8813, 'over': 50, 'by_raw': {'없음': [4239, 7], '있음': [245, 12]}})
        for s in ('13,437곳', '262번 중 55번', '8,813곳 중 50곳', '4,484곳', '245곳에서는 12곳', '4,239곳에서는 7곳'):
            self.assertIn(s, PAGE)
        m = D['region']['경남 밀양시']['years']
        self.assertEqual(m['2015'], [170, 0])
        self.assertTrue(all(17.5 <= 100 * c[1] / c[0] < 22.5 for y, c in m.items() if y != '2015'))

    def test_within_text(self):
        for w, limit in ((D['within'], 3.3), (D['fluoride']['within'], 1.3)):
            self.assertIn(f'{100*w[1]/w[0]:.0f}%({w[1]}/{w[0]})', README)
            self.assertEqual(round(100 * w[2] / w[0], 1), limit)
        self.assertIn('그래도 47%와 3%', PAGE)

    def test_copied_values(self):
        self.assertEqual(build.without_copies([{'2015': .02, '2017': .02, '2019': .03}]), [1, 1])
        a, b = D['no_copies']
        self.assertIn(f'{100*a/b:.1f}%({a}/{b})', README)
        self.assertIn(f'47%가 {100*a/b:.0f}%로', PAGE)

    def test_fluoride(self):
        F = D['fluoride']
        for k in ('전체', '청송 빼고'):
            v = F['again'][k]
            for s in (f'{100*v[0]/v[1]:.1f}% ({v[0]}/{v[1]})', f'{100*v[2]/v[3]:.2f}% ({v[2]}/{v[3]:,})', f'{100*v[4]/v[5]:.1f}% ({v[4]}/{v[5]})'):
                self.assertIn(s, README)
        a, b = F['no_copies']
        self.assertIn(f'{100*a/b:.1f}%({a}/{b})', README)
        self.assertIn(f"{F['sites']:,}곳 중 {F['ever']}곳", PAGE)
        for s in ('261번 중 111번', '112번 중 7번', '8,813곳 중 28곳', '43%가 47%가'):
            self.assertIn(s, PAGE)
        self.assertEqual(F['tap'], {'n': 8813, 'over': 28})
        # 샘물 기준 2.0으로 세어도 넘은 곳은 훨씬 자주 또 넘는다
        v = F['again']['2.0으로']
        self.assertGreater(v[0] / v[1], 30 * v[2] / v[3])

    def test_passes(self):
        c = build.passes([{'2015': .02, '2016': 0, '2017': .005, '2018': .02}, {'2015': 0, '2020': .02}, {'2015': 0, '2017': .02}])
        self.assertEqual(c, {'1번': [0, 1], '2번': [1, 1], '3번 이상': [0, 0], '넘은 적 없음': [1, 1], '방금 0, 넘은 적 있음': [0, 1], '방금 0, 넘은 적 없음': [1, 1]})
        for v in D['passes'].values():
            for k in ('1번', '2번', '3번 이상', '넘은 적 없음'):
                x, n = v[k]
                self.assertIn(f'{100*x/n:.1f}% ({x:,}/{n:,})', README)
        for x, n in (D['passes']['전체'][k] for k in ('2번', '3번 이상', '방금 0, 넘은 적 있음')):
            self.assertIn(f'{n}번 중 {x}번', PAGE)
        x, n = D['passes']['전체']['방금 0, 넘은 적 없음']
        self.assertIn(f'{100*x/n:.1f}%({x}/{n:,})', README)

    def test_totals_and_no_names(self):
        self.assertEqual(sum(c[0] for c in D['year'].values()), D['tests'])
        self.assertTrue(all(re.fullmatch(r'[가-힣]+( [가-힣]+)?', k) for k in D['region']))


class Nitrate(unittest.TestCase):
    N = json.loads((ROOT / 'data/nitrate.json').read_text(encoding='utf-8'))
    P = (ROOT / 'nitrate.html').read_text(encoding='utf-8')

    def test_edges(self):
        self.assertEqual(nitrate.around([9, 9.1, 10, 10.1, 11, 11.1], 10, 1), [2, 2])
        self.assertEqual(nitrate.around([.009, .01, .011], .01, .001), [1, 1])
        b = nitrate.bins([0, 1, 1.1, 10, 10.1, 16, 16.1, 54])
        self.assertEqual((b[0], b[1], b[9], b[10], b[15], b[16], sum(b)), (2, 1, 1, 1, 1, 2, 8))

    def test_numbers(self):
        n = self.N
        self.assertEqual((n['n'], sum(n['bins']), sum(n['bins'][10:]), n['near'], sum(n['bins'][8:10])), (8814, 8814, 67, 320, 320))
        for c, x in n['over'].items():
            self.assertIn(f"| {c} | {x} | {n['around'][c][0]} | {n['around'][c][1]} |", README)
        self.assertEqual(n['raw_arsenic'], {'2015~2023': [201, 76], '2024': [19, 8]})
        drop = [1 - b / a for a, b in zip(n['bins'][:9], n['bins'][1:10])]
        self.assertEqual((round(100 * max(drop)), round(100 * (1 - n['bins'][10] / n['bins'][9]))), (37, 94))
        for s in ('67곳', '50곳', '28곳', '15곳', '147곳에서 9곳', '57곳과 2곳', '36곳과 5곳', '12곳과 0곳', '19곳과 8곳', '320곳', '37%', '94%'):
            self.assertIn(s, self.P)

    def test_later(self):
        w = {('가', '암반'): {2020: 9, 2022: 11, 2024: 5}, ('나', '충적'): {2020: 5, 2024: 20}, ('다', '충적'): {2022: 5, 2024: 10}}
        got = nitrate.later(w, 50)
        self.assertEqual({k: v[:2] for k, v in got.items()}, {'8~10': [1, 1], '10 넘음': [0, 1], '5 이하': [0, 1]})
        L = self.N['later']
        self.assertEqual({k: v[:2] for k, v in L.items()}, {'5 이하': [17, 2075], '5~8': [16, 217], '8~10': [21, 68], '10 넘음': [95, 140]})
        self.assertEqual(L['8~10'][2], [19, 43])
        self.assertGreater(L['8~10'][2][0], L['5 이하'][2][1])   # 세기 전에 정한 기준
        for x, n, _ in L.values():
            self.assertIn(f'{n:,}번 중 {x}번', self.P)
            self.assertIn(f'({x}/{n:,}', README)
        for k, s in (('5~8', '7%'), ('8~10', '31%'), ('10 넘음', '68%')):
            self.assertEqual(f'{100 * L[k][0] / L[k][1]:.0f}%', s)

    def test_cut_is_not_natural(self):
        self.assertEqual(nitrate.edge([(1, 8), (1, 8.1), (2, 10), (2, 10.1), (3, 12), (3, 12.1)], times=50)[:2], [2, 2])
        self.assertEqual(nitrate.edge([(1, .008), (1, .009), (2, .01), (2, .011), (3, .012), (3, .013)], .01, 50)[:2], [2, 2])
        r, w = self.N['edge']['원수 비소'], self.N['edge']['측정망 비소']
        self.assertEqual((r, w), ([579, 182, [.26, .37]], [109, 83, [.55, 1.06]]))
        self.assertLess(r[2][1], w[2][0])   # 세기 전에 정한 기준
        for t in (PAGE, README):
            for s in ('579번', '182번', '109번과 83번', '0.31배', '0.76배'):
                self.assertIn(s, t)
        a, b = self.N['edge']['마을 수도'], self.N['edge']['측정망']
        self.assertEqual((a[:2], b), ([320, 22], [244, 141, [.44, .76]]))
        self.assertTrue(b[1] / b[0] > .4 and b[2][0] > .2 and a[2][1] < b[2][0])   # 세기 전에 정한 기준
        self.assertEqual(self.N['net'][0], 734)
        for s in ('<td>320</td><td>22</td><td>0.07</td>', '<td>244</td><td>141</td><td>0.58</td>', '0.44~0.76', '734곳'):
            self.assertIn(s, self.P)

    def test_no_names(self):
        self.assertTrue(all(re.fullmatch(r'[가-힣]+( [가-힣]+)?', k) for k in self.N['region']))


@unittest.skipUnless(RAW, '원자료 없음')
class Raw(unittest.TestCase):
    def test_nitrate_is_current(self):
        self.assertEqual(json.loads(json.dumps(nitrate.main())), json.loads((ROOT / 'data/nitrate.json').read_text(encoding='utf-8')))

    def test_result_is_current(self):
        d = build.summary(build.sites(), build.tap()) | {'fluoride': build.fluoride(build.sites('불소'), build.tap('불소'))}
        self.assertEqual(json.loads(json.dumps(d)), D)

    def test_overlapping_files_agree(self):
        f = lambda n: {(r['검사년도'], r['지역'], r['소규모수도시설명'], r['측정지점주소'], build.number(r['비소'])) for r in build.read(n) if r['검사년도'] < '2022'}
        self.assertEqual(f('raw2022'), f('raw2023'))

    def test_fluoride_gaps(self):
        self.assertTrue(all(build.number(r['불소']) in (0, None) for r in build.read('raw2025')))
        a, s = build.sites(), build.sites('불소')
        self.assertEqual(sum(max(v.values()) > 1.5 and max(a.get(k, {0: 0}).values()) > .01 for k, v in s.items()), 64)
        c = {y: [v[y] > 1.5 for k, v in s.items() if k[0] == '경북 청송군' and y in v] for y in ('2016', '2018', '2020')}
        self.assertEqual([(sum(v), len(v)) for v in c.values()], [(0, 96), (21, 104), (1, 103)])

    def test_miryang_max_2016(self):
        s = build.sites()
        self.assertEqual(max(v.get('2016', 0) for k, v in s.items() if k[0] == '경남 밀양시'), 0.159)


if __name__ == '__main__':
    unittest.main()
