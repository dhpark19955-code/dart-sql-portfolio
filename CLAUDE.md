# CLAUDE.md - dart-sql-portfolio

SQL 포트폴리오 프로젝트. 배경과 설계는 `docs/PLAN.md`, 결과 설명은 `README.md`.

## 실행 순서 (항상 이 순서)

```bash
pip install -r requirements.txt
python scripts/build_db.py        # dart_sector.db 재생성 (기존 DB 삭제 후 빌드)
python scripts/run_queries.py     # results/*.md + results/query_results.xlsx 재생성
python scripts/build_criteria_xlsx.py  # docs/SQL_CRITERIA.xlsx 재생성 (dim·sql 을 고쳤을 때)
```

SQL을 고쳤으면 `run_queries.py` 를 다시 돌려 `results/` 를 갱신하고, README의 수치가 바뀌면 README도 같이 고친다. dim CSV·04·q*.sql 주석을 고쳤으면 `build_criteria_xlsx.py` 도 다시 돌린다 (엑셀은 원본에서 생성되는 사본이라 직접 고치지 않는다).

## 규칙

- 시크릿: OpenDART 키는 환경변수 `DART_API_KEY` 로만. 코드·CSV·README에 키 원문을 쓰지 않는다. `.env` 는 gitignore 대상.
- 데이터: 공개 데이터(DART·KRX·yfinance)만 사용. 사내 자료나 포지션 정보는 넣지 않는다.
- 금액 단위: DB는 백만원(`financials_annual`), 결과 표시는 십억원(`/1000.0`). 음수는 `-` 로 표기, △ 사용 금지.
- 문장 부호: em dash(—) 대신 하이픈(-).
- SQL 스타일: 각 `sql/q*.sql` 상단에 `-- Q번호. 질문 / 기법 / 주의` 주석을 유지한다 (`run_queries.py` 가 이 주석을 결과 md 머리말로 가져간다). 0 나눗셈은 `NULLIF`. 표준 SQL 우선, SQLite 전용 함수는 주석으로 표시.
- 원천 CSV(`data/raw/dart_key_accounts_fy*.csv`)는 API 응답 형태(콤마 포함 금액 문자열, 3개년 wide)를 그대로 둔다. 정제는 `sql/02_load_clean.sql` 에서만 한다.
- 새 연도 CSV를 추가하면 `scripts/build_db.py` 의 `CSV_TO_STAGING` 에 등록해야 적재된다.
- 결과 해석을 쓸 때는 사실(표 수치) / 계산(식) / 추론(해석)을 구분해 표기한다.

## 진행 상황

완료 (2026-11-18)
- [x] 연도 확장: FY2020~2025 6개년 (`dart_key_accounts_fy2022.csv`, 키 대신 MCP 경유로 수집). 연도가 겹치지 않아 dedup 혼입 없음 확인 (78행, 결측 0)
- [x] 매출액 보충: FY2022 주요계정 API에 매출액이 없는 카카오·크래프톤·카카오게임즈는 `dart_revenue_supplement_fy2022.csv` (전체 재무제표 API '영업수익')
- [x] filings 테이블 + q7 (`filings.csv` 86건, 정정 15건은 `is_amendment=1`)
- [x] 더존비즈온 주식수 보완 (`shares_manual.csv`, `shares_outstanding.source` 컬럼). q2 NULL 은 주가가 없어 유지
- [x] README 3절 수치 재확인 (q3 기간 변경 반영, Q1 추론 문구 정정, Q7 추가)
- [x] GitHub push (dhpark19955-code/dart-sql-portfolio)
- [x] 대형화 1단계 - 분기 데이터: `financials_quarter` 156행(2023~2025), `stg_dart_key_accounts_q`, q8 품질점검·q9 분기추세, `docs/LARGE_SCALE_DESIGN.xlsx`
  - 분기 주요계정 API 스냅샷의 thstrm = 3개월값(누적 열 없음). 전기 열(frmtrm)은 전년 동기 3개월 → 손익만 UNPIVOT 해 "최신 보고서 우선"(BS 전기 열은 전년 말 잔액이라 제외)
  - 4분기 = financials_annual(최신) - 1~3분기. 처음엔 그 해 보고서 당초값으로 했다가 2024 기준 혼합 문제로 현재 방식으로 변경. 카카오게임즈 2023Q4 음수는 연중 재분류라 남김(q8 WARN)
  - 2023 분기·3Q24 카카오게임즈 결측은 `dart_key_accounts_q_supplement.csv`. fy2023·fy2024 사업보고서도 적재(2021·2022 연간값이 최신 정정으로 바뀔 수 있음 - q1~q7 결과는 불변 확인)
  - 줄바꿈: `.gitattributes` 로 LF 정규화 (run_queries 가 Windows 에서 CRLF 로 써서 전체 diff 가 나던 문제)
- [x] 대형화 2단계 - KOSPI 시총 상위 200사 계층 파이프라인: `sql/03_schema_layered.sql`, `sql/04_load_layered.sql`, `data/dim/*.csv`, `data/raw/layered/*.csv`, q10~q13. build_db.py 가 `data/dim/dim_company.csv` 가 있으면 자동 실행
  - 유니버스 = FinanceDataReader KOSPI 시총 상위 200 보통주(pykrx 지수구성은 KRX 로그인 필요). corp_code 는 dart_search_corp 종목코드 조회, 업종·결산월은 dart_company_info (helper 에이전트 400회)
  - 주요계정 API 함정: 금융업은 2023 사업보고서부터만, 은행 단독·인프라펀드·에코프로머티는 전 연도 없음. 금융 계정 14개는 1차 빌드 미매핑(4.7%)으로 드러나 매핑 추가
  - 핵심 규칙 변경: "한 회사·연도 = 한 보고서(최신)". 계정별 최신 보고서를 고르면 자산·부채(올해 보고서)와 자본(작년 보고서)이 섞여 항등식 실패(금호석유화학·한화 2021)
  - 남은 플래그: SK텔레콤 2022 항등식 -30백만원(API 원값), 한화비전·달바글로벌·한전기술 일부 연도 매출 NULL
  - 결측 보충은 안 함(2단계는 모니터링까지)
- [x] 3단계 - 대체 수집·증분 적재·DuckDB (11-18): `stg_fs_full`(전체 재무제표 API, account_id 매핑, `fs_fact.source`), `v_fin_annual`(CFS 우선·없으면 OFS), `build_db.py --incremental`(etl_log.raw_ref + incr_scope), `scripts/run_duckdb.py` → `docs/ENGINE_PARITY.md`
  - 전체 재무제표 API 도 금융업 2021~2022 와 펀드(맥쿼리인프라·KB발해인프라)는 0행. 은행 단독 법인은 CFS 없음 → OFS
  - 두 엔진 공통 SQL 을 위해 피한 것 7가지는 ENGINE_PARITY.md. SQLite 가 허용하는 '집계 밖 열'·'별칭 뒤 *'·'상관 서브쿼리 ORDER BY 외부 참조' 는 DuckDB/SQLite 중 한쪽에서 깨짐
  - 증분 검증법: raw 파일 하나 빼고 전체 빌드 → 넣고 --incremental → 체크섬(행 수·합계) 비교
- [x] 4단계 - 공시 이벤트 결합 (11-18): 200사 주요사항보고서 778건(`data/raw/layered_filings`, helper 전사·6사 56건 대조), `filings_universe` 유형 분류, q14·q15
  - 공시 본문 파싱(금액·대상)은 미구현
- [x] q7 확장 (11-18): `scripts/fetch_prices_universe.py`(yfinance 198사 139,982행) → `stg_prices_u` → `prices_universe`(trade_seq) + `v_universe_index`(등가중, EXP/LN 누적) → q16 연간 공시 x 주가, q17 이벤트 윈도우(+1·+5·+20 거래일 초과수익)
  - UNION 결과에 ORDER BY 식을 쓰려면 바깥 SELECT 로 감쌀 것(SQLite). v_universe_index 는 뷰라 참조마다 재계산 - 행마다 상관 서브쿼리로 뷰를 부르면 매우 느림(점검 쿼리에서 10분 초과). 대량 참조면 테이블화
- [x] 공시 본문 파싱 (11-19): 정정 제외 자금조달·구조변경 72건 원문을 `data/raw/layered_docs/<rcept_no>.txt` 로(worker 2명이 dart_get_document 결과를 전사, max_chars 5,000/9,000), `scripts/parse_filing_docs.py` → `layered_docs_parsed/filing_details.csv` → `stg_filing_details` → `filing_details`, q18
  - 원문 형식: " | 라벨 | \n | 값 | ". 파서는 라벨 → 다음 토큰. 합병비율은 값이 줄바꿈으로 쪼개져 토큰 3개를 붙여 정규식, 무증자 합병은 "1.0000000 : 0.0000000" → 0. 자기전환사채 취득은 "8. 취득금액" 다음 "금액(원)" 라벨이 한 번 더 옴
  - Write 도구가 줄 끝 공백을 지워 worker 가 보정함(글자 수 일치 확인). 수치 검증은 내가 직접 받은 4건과만 대조
  - 영구전환사채 = 전환사채 공시 + 자본인정채무증권 공시 2건(같은 날·같은 금액) → q18 에서 NOT EXISTS 로 사채 쪽만

남은 작업
1. **GitHub 배포 (새 public 레포 `dart-sql-portfolio`)**: 사용자가 2026-11-18 "새 레포로 push" 승인. 대상 계정 = `dhpark19955-code`(사용자 지정).
   **2026-11-18 push 완료**: https://github.com/dhpark19955-code/dart-sql-portfolio (public, main). 작성자 = 이 계정 noreply(로컬 설정만), origin 에 계정명 포함. 이후 수정분은 `git push` 만 하면 된다(자격증명은 Git Credential Manager 에 저장됨).
   아래 gh 경로는 더 이상 필요 없음(참고용).
   다음 세션 절차:
   - 사용자가 직접: `winget install --id GitHub.cli -e` → 새 터미널에서 `gh auth login` (브라우저 로그인은 사용자 몫, Claude 가 대신 하지 않는다)
   - 그다음 이 폴더에서:

```bash
powershell -ExecutionPolicy Bypass -File .\publish_github.ps1 -DryRun
```

```bash
powershell -ExecutionPolicy Bypass -File .\publish_github.ps1
```

   - `publish_github.ps1` 이 하는 일: gh 로그인 확인 → 이 레포에만 커밋 작성자를 GitHub noreply 주소로 설정(전역 git 설정은 건드리지 않음) → 스테이징 파일에서 키 원문 검사(걸리면 중단) → 첫 커밋 → `gh repo create dart-sql-portfolio --public --source . --push`. 이름 충돌 시 `-Name 다른이름`, 비공개는 `-Visibility private`
   - 스크립트 자체는 `.gitignore` 로 레포에서 제외. `.git` 은 이미 init·스테이징만 된 상태(커밋 없음)
   - 2026-11-18 가짜 gh 로 사본에서 시험 완료(정상 경로·origin 기존 경로·키 원문 차단). 실제 GitHub 생성·push 는 미검증

2. (선택) 이벤트 윈도우에 베타 조정·실적발표일 제외. 공시 본문을 72건 이상(자기주식 457건)으로 넓히기 - 자기주식 취득·처분 금액 파싱
3. (선택) PostgreSQL 호환성: q7 의 `PARTITION BY yr, range_pct IS NULL`, `SUBSTR` 등은 Postgres 에서도 동작하지만 실제 검증은 안 함.

## 파일 역할 요약

| 경로 | 역할 |
|---|---|
| `scripts/fetch_dart.py` | OpenDART 다중회사 주요계정 → raw CSV (키 필요, 매출액 계정명이 다른 회사는 보충 CSV 필요) |
| `scripts/fetch_prices.py` | yfinance 일별 주가 + KRX 주식수 → raw CSV |
| `scripts/build_db.py` | raw CSV → SQLite staging → 정제 테이블 |
| `scripts/run_queries.py` | `sql/q*.sql` 실행 → `results/*.md` + 전체 실행 시 `results/query_results.xlsx` (쿼리별 시트) |
| `scripts/build_criteria_xlsx.py` | dim CSV·04·q*.sql 주석·CLAUDE.md 규칙 → `docs/SQL_CRITERIA.xlsx` (기준 찾아보기, 원본 위치 표시) |
| `sql/01_schema.sql` | 테이블 정의 |
| `sql/02_load_clean.sql` | UNPIVOT·형변환·PIVOT·중복제거·단위통일 |
| `sql/03_schema_layered.sql` | 2단계 계층 테이블(dim_*, stg_fs_line, fs_fact, fin_annual_wide, etl_log) |
| `sql/04_load_layered.sql` | 2단계 staging → core → mart + 품질점검 뷰 |
| `data/dim/*.csv` | 사람이 관리하는 보조테이블 원본 (매핑 추가는 여기에 행 추가 → 재빌드) |
| `scripts/run_duckdb.py` | 같은 03/04/q10~q15 를 DuckDB 로 실행해 SQLite 와 대조 → docs/ENGINE_PARITY.md |
| `scripts/fetch_prices_universe.py` | yfinance 200사 일별 주가 → data/raw/layered_prices |
| `scripts/parse_filing_docs.py` | 공시 본문 72건 → filing_details.csv (라벨 기준 파서) |
| `sql/q1~q18` | 분석 쿼리 (q8 분기 품질, q9 분기 추세, q10 유니버스 모니터, q11 교차검증, q12 업종, q13 스크리닝, q14 공시x재무, q15 공시→이듬해, q16 공시x연간주가, q17 이벤트 윈도우, q18 본문 금액) |
