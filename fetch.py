"""공공데이터포털에서 소규모 수도 지하수 원수(15093996), 2024년 먹는물(15093949), 국가지하수관리측정망(15006195) 검사 파일을 work/에 받는다."""
import json
import urllib.parse
import urllib.request
from pathlib import Path

WORK = Path(__file__).parent / 'work'
SITE = 'https://www.data.go.kr'
FILES = {'raw2022': ('15093996', 'ac303504-a483-4606-965a-a34a2ee770e0'), 'raw2023': ('15093996', '07ed42f7-7358-4861-8b37-da70f8fcc67e'),
         'raw2024': ('15093996', '243adcda-b93c-4b93-98a0-ae0ed0968ebc'), 'raw2025': ('15093996', '56bb5cc3-9b15-4a72-b8e9-cf542ae60461'),
         'tap2024': ('15093949', 'e54df24a-ce4e-4bce-b63d-e091179cff3f'),
         # 국가지하수관리측정망: 마시는 물과 견줄 짝
         'net2020': ('15006195', '180d8608-30a0-44ac-8d55-89b493b5e381'), 'net2022': ('15006195', 'a524855c-8af4-40c6-b8a6-cbeb976b90e0'), 'net2024': ('15006195', '65aa73cf-495c-4693-9757-caec99d40257')}


def get(path, **q):
    r = urllib.request.Request(f'{SITE}{path}?{urllib.parse.urlencode(q)}', headers={'User-Agent': 'Mozilla/5.0', 'Referer': SITE + '/'})
    return urllib.request.urlopen(r, timeout=90).read()


if __name__ == '__main__':
    WORK.mkdir(exist_ok=True)
    for name, (pk, uddi) in FILES.items():
        j = json.loads(get('/tcs/dss/selectFileDataDownload.do', publicDataPk=pk, publicDataDetailPk='uddi:' + uddi))
        b = get('/cmm/cmm/fileDownload.do', atchFileId=j['atchFileId'], fileDetailSn=j['fileDetailSn'], dataNm=j['dataSetFileDetailInfo']['dataNm'])
        (WORK / f'{name}.csv').write_bytes(b)
        print(name, len(b))
