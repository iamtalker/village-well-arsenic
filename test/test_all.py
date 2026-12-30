import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import build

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

    def test_copied_values(self):
        self.assertEqual(build.without_copies([{'2015': .02, '2017': .02, '2019': .03}]), [1, 1])
        a, b = D['no_copies']
        self.assertIn(f'{100*a/b:.1f}%({a}/{b})', README)
        self.assertIn(f'47%가 {100*a/b:.0f}%로', PAGE)

    def test_totals_and_no_names(self):
        self.assertEqual(sum(c[0] for c in D['year'].values()), D['tests'])
        self.assertTrue(all(re.fullmatch(r'[가-힣]+( [가-힣]+)?', k) for k in D['region']))


@unittest.skipUnless(RAW, '원자료 없음')
class Raw(unittest.TestCase):
    def test_result_is_current(self):
        d = build.summary(build.sites(), build.tap())
        self.assertEqual(json.loads(json.dumps(d)), D)

    def test_overlapping_files_agree(self):
        f = lambda n: {(r['검사년도'], r['지역'], r['소규모수도시설명'], r['측정지점주소'], build.number(r['비소'])) for r in build.read(n) if r['검사년도'] < '2022'}
        self.assertEqual(f('raw2022'), f('raw2023'))

    def test_miryang_max_2016(self):
        s = build.sites()
        self.assertEqual(max(v.get('2016', 0) for k, v in s.items() if k[0] == '경남 밀양시'), 0.159)


if __name__ == '__main__':
    unittest.main()
