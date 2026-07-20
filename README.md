# PrimerBank Crawler

[PrimerBank (Harvard PGA)](https://pga.mgh.harvard.edu/primerbank/) 를 Gene Symbol /
키워드 등으로 검색해 각 primer pair의 **Forward/Reverse 서열, amplicon 정보,
유전자 메타데이터, 결과 내 순위(rank), 상세 페이지 링크**를 Excel(.xlsx) 또는
CSV로 저장하는 크롤러.

## 설치

```bash
pip install -r requirements.txt
```

## 사용법

유전자 리스트 파일(한 줄에 하나)을 만들고 실행한다.

```bash
# gene.list 예시
GAPDH
ACTB
TP53
```

```bash
# 파일 내 전체 유전자, 모든 primer pair
python 02_script/primerbank_crawler.py gene.list

# 유전자당 상위 3개 pair만
python 02_script/primerbank_crawler.py gene.list 3

# 출력 경로/종 지정
python 02_script/primerbank_crawler.py gene.list 3 --species Mouse --out 03_result/mouse.xlsx
python 02_script/primerbank_crawler.py gene.list 3 --out 03_result/primers.csv
```

- **첫 인자**: 유전자 리스트 파일 (중복 자동 제거)
- **둘째 인자**(선택): 유전자당 상위 primer 최대 개수 (rank 기준, 생략/0 = 전체)

### 옵션

| 옵션 | 기본값 | 설명 |
|------|--------|------|
| `--type` | `GeneSymbol` | 검색 종류: `GeneSymbol` / `Keyword` / `GeneID` / `GenBank` / `Protein` / `PrimerBankID` |
| `--species` | `Human` | `Human` / `Mouse` / `All Species` |
| `--out` | `primerbank_results.xlsx` | 출력 경로. `.xlsx`=Excel, `.csv`=CSV |
| `--delay` | `1.5` | 요청 간 대기(초) |

## 출력 컬럼

`query, rank, primerbank_id, primerbank_url, amplicon_size,
forward_seq/len/tm/location, reverse_seq/len/tm/location,
gene_id, genbank_accession, protein_accession, species, coding_dna_length, gene_description`

> 참고: PrimerBank 공개 웹 인터페이스는 명시적 validation 플래그(검증 Yes/No,
> 논문 reference)를 노출하지 않는다. 대신 각 primer의 `primerbank_url`(상세 페이지)
> 에서 cDNA/amplicon 서열 등을 직접 확인할 수 있다.

## 프로젝트 구조

```
02_PrimerBank/
├── 02_script/primerbank_crawler.py   # 크롤러
├── requirements.txt
└── README.md
```
