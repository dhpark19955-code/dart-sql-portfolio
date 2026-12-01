"""build_criteria_xlsx.py - 이 저장소의 기준(dim·분류·변환 규칙·쿼리 조건·품질 기준·작업 규칙)을 엑셀 1개로 모은다.

출력: docs/SQL_CRITERIA.xlsx (원본 data/dim/*.csv, sql/*.sql, CLAUDE.md 는 읽기만 한다)
사용법: python scripts/build_criteria_xlsx.py
기준을 바꿀 때는 이 엑셀이 아니라 원본(data/dim CSV, sql 파일)을 고치고 다시 실행한다.
"""
import csv
import re
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.properties import CalcProperties

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "docs" / "SQL_CRITERIA.xlsx"

F = "맑은 고딕"
NAVY = PatternFill("solid", fgColor="FF0018A8")
PALE = PatternFill("solid", fgColor="FFF1F5F7")
BLUE, BLACK, GRAY = "FF0000FF", "FF000000", "FF6B6962"
THIN = Border(bottom=Side(style="thin", color="FFC9C6BC"))

wb = Workbook()
wb.remove(wb.active)


def font(color=BLACK, bold=False, italic=False, size=9):
    return Font(name=F, size=size, color=color, bold=bold, italic=italic)


def sheet(name, title, sub):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 1.5
    ws["B1"] = title
    ws["B1"].font = font(bold=True, size=11)
    ws["B2"] = sub
    ws["B2"].font = font(italic=True)
    return ws


def table(ws, r0, cols, rows, wrap=(), fmts=None, num_blue=True, freeze=True):
    for j, h in enumerate(cols):
        x = ws.cell(r0, 2 + j, h)
        x.font = Font(name=F, size=9, bold=True, color="FFFFFFFF")
        x.fill = NAVY
        x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i, row in enumerate(rows, start=r0 + 1):
        for j, v in enumerate(row):
            if isinstance(v, str) and v.startswith("="):
                x = ws.cell(i, 2 + j, v)
                x.font = font(BLACK)
            else:
                x = ws.cell(i, 2 + j, None if v == "" else v)
                isnum = isinstance(v, (int, float)) and not isinstance(v, bool)
                x.font = font(BLUE if (isnum and num_blue) else BLACK)
                if isnum:
                    x.number_format = "#,##0"
            if fmts and j in fmts:
                x.number_format = fmts[j]
            x.border = THIN
            x.alignment = Alignment(wrap_text=(j in wrap), vertical="top")
    if freeze:
        ws.freeze_panes = ws.cell(r0 + 1, 3)
    if rows:
        ws.auto_filter.ref = f"B{r0}:{get_column_letter(1 + len(cols))}{r0 + len(rows)}"
    return r0 + len(rows)


def widths(ws, w):
    for k, v in w.items():
        ws.column_dimensions[k].width = v


def read_csv(name):
    with open(REPO / "data" / "dim" / name, encoding="utf-8-sig", newline="") as f:
        rd = csv.reader(f)
        cols = next(rd)
        return cols, [r for r in rd]


INT_COLS = {"map_id", "priority", "sign", "is_financial", "quarter", "settle_month", "filing_month", "marcap_krw"}


def dim_sheet(name, csvname, title, desc):
    cols, data = read_csv(csvname)
    rows = []
    for r in data:
        rows.append([int(v) if (cols[j] in INT_COLS and v.strip() != "") else v for j, v in enumerate(r)])
    ws = sheet(name, f"{title} - {len(rows)}행", f"원본: data\\dim\\{csvname} (원문 그대로, 텍스트 코드는 앞자리 0 보존) · {desc}")
    fm = {j: "0" for j, cn in enumerate(cols) if cn in INT_COLS and cn != "marcap_krw"}
    last = table(ws, 4, cols, rows, wrap=tuple(j for j, cn in enumerate(cols) if cn in ("note",)), fmts=fm)
    for j, cn in enumerate(cols):
        w = max([len(cn)] + [len(str(x[j])) for x in rows[:200]]) * 1.25 + 2
        ws.column_dimensions[get_column_letter(2 + j)].width = max(8, min(42, w))
    return ws, cols, last


# ---------------- 10~14 dim ----------------
ws_map, map_cols, map_last = dim_sheet("10_dim_account_map", "dim_account_map.csv", "계정 매핑: 원문 계정명·IFRS 코드 → 표준계정",
                                        "코드(account_id)가 있으면 코드로, 없으면 (재무제표, 계정명)으로 연결")
dim_sheet("12_dim_company", "dim_company.csv", "분석 대상 회사", "KOSPI 시가총액 상위 200 보통주, universe·as_of_date 열이 기준일")
dim_sheet("13_dim_industry", "dim_industry.csv", "업종: KSIC 앞 2자리 → 대·중분류", "회사 연결: dim_company.induty_code 앞 2자리 = ksic2")
dim_sheet("14_dim_period", "dim_period.csv", "기간: 보고서 코드 → 당기·전기 칸의 뜻", "DART reprt_code 4종")

# ---------------- 11 계정매핑 요약 ----------------
_, mrows = read_csv("dim_account_map.csv")
ci = {c: i for i, c in enumerate(map_cols)}
groups = {}
for r in mrows:
    s = r[ci["std_account"]]
    g = groups.setdefault(s, {"sj": set(), "names": [], "codes": []})
    if r[ci["sj_div"]]:
        g["sj"].add(r[ci["sj_div"]])
    if r[ci["account_nm"]]:
        g["names"].append(r[ci["account_nm"]])
    if r[ci["account_id"]]:
        g["codes"].append(r[ci["account_id"]])
MART = {"revenue", "op_income", "pretax_income", "net_income", "current_assets", "total_assets", "current_liab",
        "total_liab", "total_equity", "issued_capital"}
FIN = {"fvtpl_assets", "fvoci_assets", "amortised_cost_assets", "borrowings", "deposits", "derivative_assets",
       "derivative_liab", "insurance_contract_liab", "insurance_contract_assets", "financial_liab", "net_interest_income",
       "net_fee_income", "net_financial_instrument_gain", "derivative_gain"}
ws = sheet("11_계정매핑_요약", "표준계정 38개 - 어떤 원문 이름·코드가 모이나",
           "10_dim_account_map 을 표준계정별로 묶음. 행 수는 10번 시트를 세는 수식(COUNTIF). mart 열 = fin_annual_wide 에 열로 나가는 10개")
srow = []
stdcol = get_column_letter(2 + ci["std_account"])
for k, (s, g) in enumerate(groups.items()):
    srow.append([s, ", ".join(sorted(g["sj"])) or "(코드)", " / ".join(g["names"]), " / ".join(g["codes"]),
                 f"=COUNTIF('10_dim_account_map'!${stdcol}$5:${stdcol}${map_last},B{5 + k})",
                 "예" if s in MART else "아니오 (core 에만)", "금융업" if s in FIN else "공통"])
last = table(ws, 4, ["표준계정", "재무제표", "원문 계정명 (이름 기준)", "IFRS 코드 (코드 기준)", "행 수", "mart 열", "구분"],
             srow, wrap=(2, 3), fmts={4: "0"})
ws.cell(last + 2, 2, "합계").font = font(bold=True)
x = ws.cell(last + 2, 6, f"=SUM(F5:F{last})")
x.font = font(bold=True)
ws.cell(last + 3, 2, "표준계정 수").font = font()
ws.cell(last + 3, 6, f"=COUNTA(B5:B{last})").font = font()
widths(ws, {"B": 26, "C": 9, "D": 44, "E": 44, "F": 7, "G": 16, "H": 8})
wb.move_sheet(ws, offset=-(len(wb.sheetnames) - 1 - wb.sheetnames.index("10_dim_account_map") - 1))

# ---------------- 20 변환 규칙 ----------------
ws = sheet("20_변환규칙", "staging → core → mart 변환 규칙",
           "원본: sql\\04_load_layered.sql. core = fs_fact(회사 × 연도 × 계정, 원) · mart = fin_annual_wide(회사 × 연도, 계정이 열, 백만원)")
rows = [
    ["core", "1. 합치기", "주요계정 API 원문 + 전체 재무제표 API 원문을 UNION ALL. 둘 다 있으면 주요계정 우선(source_rank 0)", "source 열로 출처 남김"],
    ["core", "2. 세로로 세우기", "한 줄의 당기·전기·전전기 → 사업연도, -1, -2 의 3행 (period_offset 0·1·2)", "보고서 1건에 3개년이 옆으로"],
    ["core", "3. 숫자로 바꾸기", "쉼표 제거 후 정수, \"-\"·빈칸은 NULL. dim_company 200사만", "변환은 이 한 곳에서만"],
    ["core", "4. 보고서 고르기", "회사·연결/별도·연도마다 접수번호가 가장 큰 보고서 1건. 모든 계정을 그 보고서에서", "계정마다 따로 고르면 항등식이 깨짐 (1차 빌드 금호석유화학·한화 2021)"],
    ["core", "5. 중복 정리", "같은 보고서에 같은 계정명이 두 번이면 ROW_NUMBER 로 1건", "예: 삼성전자 당기순이익(손실) 2줄"],
    ["core", "6. 계정 매핑", "dim_account_map LEFT JOIN. 코드 우선, 없으면 (재무제표, 계정명). CIS 는 IS 로 봄. 안 맞으면 std_account NULL", "NULL 로 남겨야 미매핑 목록이 보임"],
    ["mart", "1. 대표 계정", "같은 표준계정에 원문이 여럿이면 priority 가 작은 것 1개", "한 칸에 숫자 하나"],
    ["mart", "2. 펼치기", "표준계정 10개를 열로, 원 → 백만원 버림(TRUNC)", "한 줄에서 비율 계산"],
    ["mart", "3. 품질 열", "n_mapped, n_unmapped, source(혼합이면 mixed)", "숫자의 신뢰도 같이 표시"],
    ["mart", "4. 항등식", "|자산 - (부채 + 자본)| ≤ 2백만원이면 qc_identity_ok = 1", "깨진 행은 지우지 않고 표시 (SK텔레콤 2022 -30백만원)"],
    ["view", "v_fin_annual", "회사·연도에 연결(CFS)이 있으면 연결, 없으면 별도(OFS)", "분석 쿼리 q10~ 는 이 뷰를 읽음"],
    ["1단계", "02_load_clean.sql", "13사 전용. 매핑이 SQL 안 CASE WHEN (매출액·영업이익·당기순이익% 등)", "2단계에서 dim 표로 분리"],
]
table(ws, 4, ["층", "단계", "규칙", "이유·사례"], rows, wrap=(2, 3))
widths(ws, {"B": 8, "C": 18, "D": 70, "E": 50})

# ---------------- 30 공시 분류 ----------------
ws = sheet("30_공시분류", "공시 이벤트 분류 기준 - 공시 제목 키워드",
           "원본: sql\\04_load_layered.sql 151~160행 (filings_universe.event_type, is_amendment). 위에서부터 먼저 맞는 것으로 분류")
rows = [
    [1, "treasury (자사주)", "자기주식", "자기주식취득결정, 자기주식처분결정 등"],
    [2, "financing (자금조달)", "사채 · 증자 · 채무증권 · 자본증권", "전환사채권발행결정, 유상증자결정 등"],
    [3, "restructure (구조변경)", "합병 · 분할 · 양수 · 양도 · 감자 · 타법인 · 주식교환", "회사합병결정, 타법인주식및출자증권취득결정 등"],
    [4, "other", "위에 해당 없음", ""],
    ["정정", "is_amendment = 1", "제목이 \"[\" 로 시작 (예: [기재정정])", "q14 등 집계에서는 정정 제외(is_amendment = 0)"],
]
table(ws, 4, ["순서", "분류", "제목에 들어 있으면", "예시"], rows, wrap=(2, 3), fmts={0: "0"})
r = 11
ws.cell(r, 2, "공시 본문 파싱 기준 (scripts\\parse_filing_docs.py)").font = font(bold=True)
rows = [
    ["방식", "본문 \" | 라벨 | 값 | \" 에서 항목명(라벨)을 찾고 그다음 비어 있지 않은 칸을 값으로 읽음"],
    ["대상", "정정 제외 자금조달·구조변경 72건"],
    ["유형별 함수", "parse_bond(사채) · parse_capital_security(자본증권) · parse_rights_issue(유상증자) · parse_bonus_issue(무상증자) · parse_reduction(감자) · parse_merger(합병) · parse_split(분할)"],
    ["함정", "합병비율은 값이 줄바꿈으로 쪼개져 토큰 3개를 붙여 읽음, 무증자 합병 \"1.0000000 : 0.0000000\" → 0"],
]
table(ws, r + 1, ["항목", "내용"], rows, wrap=(1,), freeze=False)
widths(ws, {"B": 14, "C": 26, "D": 50, "E": 46})

# ---------------- 40 쿼리별 조건 ----------------
ws = sheet("40_쿼리별_조건", "분석 쿼리 q1~q18 - 질문·기법·주의 (= 각 쿼리의 조건·임계값)",
           "원본: sql\\q*.sql 맨 위 주석 (run_queries.py 가 결과 머리말로 쓰는 부분). 스크리닝 조건 등 숫자 기준은 여기")
rows = []
for p in sorted((REPO / "sql").glob("q*.sql"), key=lambda p: int(re.match(r"q(\d+)", p.stem).group(1))):
    hc = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.startswith("--"):
            hc.append(line[2:].strip())
        elif line.strip() == "":
            continue
        else:
            break
    stage = int(re.match(r"q(\d+)", p.stem).group(1))
    grp = "1단계 13사" if stage <= 9 else ("2단계 200사" if stage <= 13 else "4단계 공시")
    rows.append([p.stem, grp, hc[0] if hc else "", "\n".join(hc[1:])])
table(ws, 4, ["쿼리", "단계", "질문", "기법·조건·주의"], rows, wrap=(2, 3))
widths(ws, {"B": 32, "C": 11, "D": 50, "E": 90})

# ---------------- 50 품질 기준 ----------------
ws = sheet("50_품질기준", "품질 점검 기준", "원본: docs\\LARGE_SCALE_PLAN.md 4-5절 · sql\\04_load_layered.sql · q6 · q8 · q10")
rows = [
    ["회계 항등식", "|자산 - (부채 + 자본)| ≤ 2백만원", "04 (qc_identity_ok), q6", "반올림 오차 허용. 넘으면 지우지 않고 플래그"],
    ["미매핑", "std_account 가 NULL 인 행 수·회사별 비율", "04 v_qc_unmapped_accounts, q10", "1차 빌드 4.7% → 금융 계정 14행 추가"],
    ["커버리지", "회사별로 연도·계정이 얼마나 채워졌나", "04 v_qc_company_coverage, q10", "금융업 2021~2022 주요계정 API 없음"],
    ["분기 합계", "분기 3개월값 4개 합 = 연간값", "q8 (1단계)", "4분기 = 연간 - 1~3분기"],
    ["결측", "매출·자산총계 NULL", "q8, q10", "보충하지 않고 표시 (2단계는 모니터링까지)"],
    ["이상치", "전년 대비 10배 이상 변동", "docs\\LARGE_SCALE_PLAN.md 4-5", "기획 기준"],
    ["교차 검증", "1단계 13사 값 = 2단계 계층 값", "q11", "두 파이프라인 결과 대조"],
    ["엔진 대조", "SQLite 결과 = DuckDB 결과", "scripts\\run_duckdb.py → docs\\ENGINE_PARITY.md", "SQL 이 특정 엔진에 기대지 않는지"],
]
table(ws, 4, ["점검", "기준", "위치", "비고"], rows, wrap=(1, 2, 3))
widths(ws, {"B": 12, "C": 40, "D": 36, "E": 40})

# ---------------- 60 작업 규칙 ----------------
ws = sheet("60_작업규칙", "작업 규칙 (CLAUDE.md '규칙' 절)", "원본: CLAUDE.md")
txt = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
m = re.search(r"## 규칙\n(.*?)\n## ", txt, re.S)
rules = [l[2:].strip() for l in m.group(1).splitlines() if l.startswith("- ")]
rows = []
for l in rules:
    k, _, v = l.partition(":")
    rows.append([k.strip(), v.strip()] if v else ["", l])
rows.append(["실행 순서", "pip install -r requirements.txt → python scripts/build_db.py → python scripts/run_queries.py"])
rows.append(["기준 바꾸기", "dim: data/dim CSV 수정 → build_db.py · 변환: sql/04 수정 → build_db.py → run_queries.py · 분석 조건: sql/q*.sql 수정 → run_queries.py"])
table(ws, 4, ["항목", "규칙"], rows, wrap=(1,))
widths(ws, {"B": 16, "C": 110})

# ---------------- 00 색인 ----------------
ws = wb.create_sheet("00_기준_색인", 0)
ws.sheet_view.showGridLines = False
ws.column_dimensions["A"].width = 1.5
ws["B1"] = "dart-sql-portfolio 기준 찾아보기"
ws["B1"].font = font(bold=True, size=11)
ws["B2"] = "출처: 이 저장소의 data/dim, sql, docs, CLAUDE.md 에서 생성 (scripts/build_criteria_xlsx.py). 기준을 바꾸려면 이 엑셀이 아니라 원본을 고치고 다시 실행"
ws["B2"].font = font(italic=True)
rows = [
    ["분석 대상", "KOSPI 시총 상위 200사, 2026-11-18 기준", "data\\dim\\dim_company.csv", "12_dim_company"],
    ["계정 통일", "원문 계정명·IFRS 코드 68행 → 표준계정 38개, priority", "data\\dim\\dim_account_map.csv", "10_dim_account_map · 11_계정매핑_요약"],
    ["업종", "KSIC 앞 2자리 → 대·중분류, 금융업 여부", "data\\dim\\dim_industry.csv", "13_dim_industry"],
    ["기간 해석", "보고서 코드별 당기·전기 칸이 뜻하는 기간", "data\\dim\\dim_period.csv", "14_dim_period"],
    ["변환 규칙", "숫자 변환, 연도마다 보고서 1건, 중복 정리, 매핑, 백만원, 연결 우선", "sql\\04_load_layered.sql", "20_변환규칙"],
    ["공시 분류", "제목 키워드 → 자사주·자금조달·구조변경, \"[\" = 정정", "sql\\04_load_layered.sql 151~160행", "30_공시분류"],
    ["본문 파싱", "라벨 → 값", "scripts\\parse_filing_docs.py", "30_공시분류"],
    ["분석 조건", "스크리닝 임계값 등 쿼리별 조건", "sql\\q1~q18 맨 위 주석", "40_쿼리별_조건"],
    ["품질 기준", "항등식 ≤ 2백만원, 미매핑, 분기 합, 엔진 대조", "sql\\04 · q6 · q8 · q10 · q11 · docs", "50_품질기준"],
    ["작업 규칙", "단위·표기·원문 불변·키 취급·실행 순서", "CLAUDE.md", "60_작업규칙"],
    ["설계 근거", "계층 설계, 정정공시 우선, 분기 → 3개월, 증분", "docs\\LARGE_SCALE_PLAN.md · LARGE_SCALE_DESIGN.xlsx · SQL_STRUCTURE.md", "(원문 문서)"],
    ["dim 추가 근거", "첫 빌드 미매핑 목록 (금융사 → 14행 추가)", "docs\\qc_snapshots\\q10_first_run_before_mapping_20261118.md", "(원문 문서)"],
]
table(ws, 4, ["기준 종류", "정한 내용", "원본 위치", "이 파일 시트"], rows, wrap=(1, 2), freeze=False)
r = 4 + len(rows) + 2
ws.cell(r, 2, "정리: 분류(무엇을 무엇으로) = data\\dim · 규칙(어떻게 바꾸나) = sql\\04 · 조건(무엇을 고르나) = sql\\q*").font = font(bold=True)
ws.cell(r + 1, 2, "색: 파랑 = 원본에서 옮긴 숫자 · 검정 = 수식(11번 시트 행 수)").font = font(color=GRAY, italic=True)
widths(ws, {"B": 14, "C": 52, "D": 52, "E": 32})

wb.calculation = CalcProperties(fullCalcOnLoad=True)
wb.save(OUT)
print("saved", OUT.name, [w.title for w in wb.worksheets], "std", len(groups), "map rows", len(mrows))
