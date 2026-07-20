#!/usr/bin/env python3
"""
PrimerBank (Harvard PGA) crawler.

Gene Symbol / Keyword 등으로 PrimerBank를 검색해 각 primer pair의
Forward/Reverse 서열, amplicon 정보, 유전자 메타데이터, 결과 내 순위(rank)를
CSV로 저장한다.

사용 예:
    python3 primerbank_crawler.py gene.list           # 파일 내 전체 유전자, 모든 pair
    python3 primerbank_crawler.py gene.list 3          # 유전자당 상위 3개 pair만
    python3 primerbank_crawler.py gene.list 3 --species Mouse --out 03_result/mouse.xlsx
    python3 primerbank_crawler.py gene.list --type Keyword

    첫 인자 = 유전자 리스트 파일(한 줄에 하나), 둘째 인자 = 상위 primer 개수(선택).

주의: PrimerBank의 공개 웹 인터페이스는 명시적 validation 플래그(검증 Yes/No,
논문 reference)를 결과 페이지에 노출하지 않는다. 이 스크립트는 각 primer가
검색 결과 안에서 몇 번째 pair인지(rank)와 사용 가능한 모든 메타데이터를 수집한다.
"""
from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass, asdict, fields

import pandas as pd
import requests
from bs4 import BeautifulSoup

BASE = "https://pga.mgh.harvard.edu"
SEARCH_URL = f"{BASE}/cgi-bin/primerbank/new_search2.cgi"

# 검색 폼의 selectBox 값들 (사이트 표기와 정확히 일치해야 함)
SEARCH_TYPES = {
    "GenBank": "GenBank Accession",
    "Protein": "NCBI Protein Accession",
    "GeneID": "NCBI Gene ID",
    "PrimerBankID": "PrimerBank ID",
    "GeneSymbol": "NCBI Gene Symbol",
    "Keyword": "Keyword",
}
SPECIES = ("All Species", "Human", "Mouse")


@dataclass
class PrimerRecord:
    query: str
    rank: int                 # 검색 결과 내 primer pair 순위 (1 = 상위)
    primerbank_id: str
    primerbank_url: str        # PrimerBank 상세 페이지 링크
    amplicon_size: str
    forward_seq: str
    forward_len: str
    forward_tm: str
    forward_location: str
    reverse_seq: str
    reverse_len: str
    reverse_tm: str
    reverse_location: str
    gene_id: str
    genbank_accession: str
    protein_accession: str
    species: str
    coding_dna_length: str
    gene_description: str


def _cell_text(row) -> list[str]:
    """<tr>의 셀들을 공백 정리된 텍스트 리스트로."""
    cells = row.find_all(["td", "th"])
    out = []
    for c in cells:
        txt = " ".join(c.get_text(" ", strip=True).split())
        if txt:
            out.append(txt)
    return out


def parse_results(html: str, query: str) -> list[PrimerRecord]:
    """검색 결과 HTML을 파싱해 PrimerRecord 리스트로.

    결과 페이지는 [유전자 메타데이터 블록] + [Primer Pair N 블록]* 이
    반복되는 구조다. 행을 순차 훑으며 현재 유전자 컨텍스트를 유지한다.
    """
    soup = BeautifulSoup(html, "html.parser")
    rows = [_cell_text(tr) for tr in soup.find_all("tr")]
    rows = [r for r in rows if r]

    records: list[PrimerRecord] = []
    gene: dict[str, str] = {}   # 현재 유전자 메타데이터
    cur: dict | None = None     # 현재 primer pair 누적 dict

    def flush():
        nonlocal cur
        if cur is not None:
            records.append(PrimerRecord(**cur))
            cur = None

    for r in rows:
        head = r[0]

        # --- 유전자 메타데이터 ---
        if head == "NCBI GeneID":
            flush()
            gene = {"gene_id": r[1] if len(r) > 1 else ""}
        elif head == "GenBank Accession":
            gene["genbank_accession"] = r[1] if len(r) > 1 else ""
        elif head == "NCBI Protein Accession":
            gene["protein_accession"] = r[1] if len(r) > 1 else ""
        elif head == "Species":
            gene["species"] = r[1] if len(r) > 1 else ""
        elif head == "Coding DNA Length":
            gene["coding_dna_length"] = r[1] if len(r) > 1 else ""
        elif head == "Gene Description":
            gene["gene_description"] = r[1] if len(r) > 1 else ""

        # --- primer pair 시작 ---
        elif head.startswith("Primer Pair"):
            flush()
            # "Primer Pair 3 (Click here ...) :" → 3
            rank = 0
            for tok in head.split():
                if tok.isdigit():
                    rank = int(tok)
                    break
            cur = {
                "query": query,
                "rank": rank,
                "primerbank_id": "",
                "primerbank_url": "",
                "amplicon_size": "",
                "forward_seq": "", "forward_len": "", "forward_tm": "", "forward_location": "",
                "reverse_seq": "", "reverse_len": "", "reverse_tm": "", "reverse_location": "",
                "gene_id": gene.get("gene_id", ""),
                "genbank_accession": gene.get("genbank_accession", ""),
                "protein_accession": gene.get("protein_accession", ""),
                "species": gene.get("species", ""),
                "coding_dna_length": gene.get("coding_dna_length", ""),
                "gene_description": gene.get("gene_description", ""),
            }
        elif cur is not None and head == "PrimerBank ID":
            pid = r[1] if len(r) > 1 else ""
            cur["primerbank_id"] = pid
            if pid:
                cur["primerbank_url"] = (
                    f"{BASE}/cgi-bin/primerbank/new_displayDetail2.cgi?primerID={pid}"
                )
        elif cur is not None and head == "Amplicon Size":
            cur["amplicon_size"] = r[1] if len(r) > 1 else ""
        elif cur is not None and head == "Forward Primer":
            # [name, seq, len, tm, location]
            cur["forward_seq"] = r[1] if len(r) > 1 else ""
            cur["forward_len"] = r[2] if len(r) > 2 else ""
            cur["forward_tm"] = r[3] if len(r) > 3 else ""
            cur["forward_location"] = r[4] if len(r) > 4 else ""
        elif cur is not None and head == "Reverse Primer":
            cur["reverse_seq"] = r[1] if len(r) > 1 else ""
            cur["reverse_len"] = r[2] if len(r) > 2 else ""
            cur["reverse_tm"] = r[3] if len(r) > 3 else ""
            cur["reverse_location"] = r[4] if len(r) > 4 else ""

    flush()
    return records


def search(session: requests.Session, query: str, search_type: str,
           species: str, retries: int = 3, timeout: int = 40) -> list[PrimerRecord]:
    payload = {
        "selectBox": SEARCH_TYPES[search_type],
        "species": species,
        "searchBox": query,
        "Submit": "Submit",
    }
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            resp = session.post(SEARCH_URL, data=payload, timeout=timeout)
            resp.raise_for_status()
            return parse_results(resp.text, query)
        except requests.RequestException as e:
            last_err = e
            wait = 2 * attempt
            print(f"  ! '{query}' 시도 {attempt}/{retries} 실패: {e} (재시도 {wait}s)",
                  file=sys.stderr)
            time.sleep(wait)
    print(f"  x '{query}' 최종 실패: {last_err}", file=sys.stderr)
    return []


def main():
    ap = argparse.ArgumentParser(
        description="PrimerBank 크롤러",
        epilog="예: python primerbank_crawler.py gene.list 3",
    )
    ap.add_argument("genefile", help="유전자 리스트 파일 (한 줄에 하나)")
    ap.add_argument("top", nargs="?", type=int, default=0,
                    help="유전자당 상위 primer 최대 개수 (rank 기준, 생략/0 = 전체)")
    ap.add_argument("--type", default="GeneSymbol", choices=SEARCH_TYPES.keys(),
                    help="검색 종류 (기본: GeneSymbol)")
    ap.add_argument("--species", default="Human", choices=SPECIES,
                    help="종 (기본: Human)")
    ap.add_argument("--out", default="primerbank_results.xlsx",
                    help="출력 경로 (.xlsx=Excel[기본], .csv=CSV)")
    ap.add_argument("--delay", type=float, default=1.5,
                    help="요청 간 대기(초), 서버 예의상 (기본 1.5)")
    args = ap.parse_args()

    if args.top < 0:
        ap.error("상위 primer 개수(top)는 0 이상이어야 합니다.")

    try:
        with open(args.genefile, encoding="utf-8") as f:
            queries = [ln.strip() for ln in f if ln.strip()]
    except OSError as e:
        ap.error(f"유전자 리스트 파일을 열 수 없습니다: {e}")
    # 중복 제거(순서 유지)
    queries = list(dict.fromkeys(queries))
    if not queries:
        ap.error(f"'{args.genefile}' 에서 유전자를 찾지 못했습니다.")

    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0 (PrimerBank-crawler)"})

    all_records: list[PrimerRecord] = []
    for i, q in enumerate(queries, 1):
        print(f"[{i}/{len(queries)}] '{q}' 검색 ({args.type}, {args.species}) ...")
        recs = search(session, q, args.type, args.species)
        if args.top > 0:
            kept = [r for r in recs if r.rank <= args.top]
            print(f"    → primer pair {len(recs)}개 중 상위 {len(kept)}개 사용")
            recs = kept
        else:
            print(f"    → primer pair {len(recs)}개")
        all_records.extend(recs)
        if i < len(queries):
            time.sleep(args.delay)

    header = [f.name for f in fields(PrimerRecord)]
    df = pd.DataFrame([asdict(r) for r in all_records], columns=header)
    if args.out.lower().endswith(".csv"):
        df.to_csv(args.out, index=False, encoding="utf-8-sig")
    else:
        df.to_excel(args.out, index=False, sheet_name="PrimerBank")

    print(f"\n완료: {len(all_records)}개 primer pair → {args.out}")


if __name__ == "__main__":
    main()
