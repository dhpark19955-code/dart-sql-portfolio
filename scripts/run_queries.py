"""
run_queries.py - sql/q*.sql 을 순서대로 실행하고 결과를 results/<name>.md 로 저장한다.
전체 실행일 때는 같은 결과를 엑셀 1개(results/query_results.xlsx, 쿼리마다 시트 1개)로도 저장한다.

각 결과 파일 구성:
    1. SQL 파일 상단의 주석(질문·기법·주의사항)
    2. 결과 표
    3. 실행한 SQL 전문

사용법:
    python scripts/run_queries.py            # 전체 (md + xlsx)
    python scripts/run_queries.py q2         # 파일명에 'q2'가 포함된 것만 (md 만, xlsx 는 갱신하지 않음)
"""
from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
RESULTS = ROOT / "results"
DB = ROOT / "dart_sector.db"
XLSX = RESULTS / "query_results.xlsx"


def header_comment(sql_text: str) -> str:
    lines = []
    for line in sql_text.splitlines():
        if line.startswith("--"):
            lines.append(line[2:].strip())
        elif line.strip() == "":
            continue
        else:
            break
    return "\n".join(lines)


def to_markdown(df: pd.DataFrame) -> str:
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_float_dtype(df[col]):
            df[col] = df[col].map(lambda v: "" if pd.isna(v) else f"{v:,.1f}".rstrip("0").rstrip("."))
        elif pd.api.types.is_integer_dtype(df[col]) and not col.endswith("year"):
            df[col] = df[col].map(lambda v: f"{v:,}")
    df = df.fillna("")
    return df.to_markdown(index=False)


def query_order(path: Path) -> int:
    m = re.match(r"q(\d+)", path.stem)
    return int(m.group(1)) if m else 999


def write_xlsx(runs: list[tuple[str, str, pd.DataFrame, str]]) -> None:
    """runs: (stem, header, df, sql_text). 쿼리마다 시트 1개 + 목차. 값은 쿼리 결과 그대로(파랑), 단위·열 이름도 그대로."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    face = "맑은 고딕"
    navy = PatternFill("solid", fgColor="FF0018A8")
    thin = Border(bottom=Side(style="thin", color="FFC9C6BC"))
    blue, black, gray = "FF0000FF", "FF000000", "FF6B6962"
    int_fmt, dec_fmt = "#,##0_);(#,##0);-", "#,##0.0_);(#,##0.0);-"
    code_hint = ("year", "code", "rcept", "_no", "quarter", "rank", "rn", "_dt", "date", "yr", "seq", "offset")

    def font(color=black, bold=False, italic=False, size=9, name=face):
        return Font(name=name, size=size, color=color, bold=bold, italic=italic)

    def head(ws, r, cols):
        for j, h in enumerate(cols):
            x = ws.cell(r, 2 + j, h)
            x.font = Font(name=face, size=9, bold=True, color="FFFFFFFF")
            x.fill = navy
            x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    wb = Workbook()
    toc = wb.active
    toc.title = "00_index"
    for stem, header, df, sql_text in runs:
        ws = wb.create_sheet(stem[:31])
        ws.sheet_view.showGridLines = False
        ws.column_dimensions["A"].width = 1.5
        ws["B1"] = stem
        ws["B1"].font = font(bold=True, size=11)
        r = 2
        for line in header.splitlines():
            ws.cell(r, 2, line).font = font(italic=True)
            r += 1
        ws.cell(r, 2, f"출처: sql/{stem}.sql 을 dart_sector.db 에 실행 · {len(df)}행").font = font(gray, italic=True)
        hr = r + 2
        cols = list(df.columns)
        head(ws, hr, cols)
        values = df.astype(object).where(pd.notna(df), None).values.tolist()
        for i, row in enumerate(values, start=hr + 1):
            for j, v in enumerate(row):
                if hasattr(v, "item"):
                    v = v.item()
                x = ws.cell(i, 2 + j, v)
                x.border = thin
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    x.font = font(blue)
                    is_code = any(h in str(cols[j]).lower() for h in code_hint)
                    x.number_format = ("0" if isinstance(v, int) else "0.0") if is_code else (int_fmt if isinstance(v, int) else dec_fmt)
                else:
                    x.font = font(black)
        if values:
            ws.freeze_panes = ws.cell(hr + 1, 3)
            ws.auto_filter.ref = f"B{hr}:{get_column_letter(1 + len(cols))}{hr + len(values)}"
        for j, h in enumerate(cols):
            sample = [h] + [row[j] for row in values[:300]]
            w = max(len(f"{v:,.1f}") if isinstance(v, float) else len(str(v if v is not None else "")) for v in sample)
            ws.column_dimensions[get_column_letter(2 + j)].width = max(8, min(45, w * 1.2 + 2))
        r = hr + len(values) + 3
        ws.cell(r, 2, "실행한 SQL").font = font(bold=True)
        for k, line in enumerate(sql_text.rstrip().splitlines(), start=r + 1):
            ws.cell(k, 2, ("'" + line) if line.startswith("=") else line).font = font(gray, name="Consolas")

    toc.sheet_view.showGridLines = False
    toc.column_dimensions["A"].width = 1.5
    toc["B1"] = "DART SQL 분석 결과 q1~q18 (results/*.md 와 같은 결과의 엑셀판)"
    toc["B1"].font = font(bold=True, size=11)
    toc["B2"] = "시트마다: 질문·기법·주의 → 결과 표 → 실행한 SQL. 파랑 = 쿼리 결과값. q1~q9 = 1단계 13사, q10~q13 = 200사 계층, q14~q18 = 공시 이벤트"
    toc["B2"].font = font(italic=True)
    head(toc, 4, ["쿼리", "질문 (SQL 첫 줄 주석)", "행 수"])
    for i, (stem, header, df, _) in enumerate(runs, start=5):
        for j, v in enumerate([stem, header.splitlines()[0] if header else "", len(df)]):
            x = toc.cell(i, 2 + j, v)
            x.font = font(blue if j == 2 else black)
            x.border = thin
            x.alignment = Alignment(wrap_text=(j == 1), vertical="top")
            if j == 2:
                x.number_format = int_fmt
    toc.column_dimensions["B"].width = 34
    toc.column_dimensions["C"].width = 90
    toc.column_dimensions["D"].width = 8
    toc.freeze_panes = "C5"
    wb.save(XLSX)


def main() -> None:
    pattern = sys.argv[1] if len(sys.argv) > 1 else ""
    RESULTS.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB)
    runs = []
    for path in sorted(SQL.glob("q*.sql"), key=query_order):
        if pattern and pattern not in path.name:
            continue
        sql_text = path.read_text(encoding="utf-8")
        df = pd.read_sql_query(sql_text, conn)
        out = RESULTS / f"{path.stem}.md"
        out.write_text(
            f"# {path.stem}\n\n"
            f"{header_comment(sql_text)}\n\n"
            f"## Result ({len(df)} rows)\n\n{to_markdown(df)}\n\n"
            f"## SQL\n\n```sql\n{sql_text.strip()}\n```\n",
            encoding="utf-8",
        )
        runs.append((path.stem, header_comment(sql_text), df, sql_text))
        print(f"{path.name:36s} {len(df):>4} rows -> {out.relative_to(ROOT)}")
    conn.close()
    if pattern:
        print(f"(pattern '{pattern}': {XLSX.name} 는 전체 실행 때만 갱신)")
    else:
        write_xlsx(runs)
        print(f"{len(runs)} sheets -> {XLSX.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
