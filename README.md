# 은행 거래내역 → 과목 분류 → 회계 프로그램 입력 (데모)

> 직접 제작한 데모/샘플 프로젝트입니다. 샘플 거래내역은 모두 가상 데이터이고, 입력 대상은 연습용 **모의 회계 입력 화면**입니다. 실제 희망이음 등 공공 시스템과 연결되어 있지 않습니다.

사회복지시설처럼 통장 거래내역을 회계 프로그램에 한 줄씩 손으로 옮겨 적는 업무를 자동화하는 흐름을 작게 구현했습니다.

```
은행별 엑셀/CSV ──▶ ① 표준 형식으로 변환 ──▶ ② 과목 분류(규칙표 → 미분류는 검토 필요) ──▶ ③ 검토 화면
                                                                                      │
                                    ⑤ 같은 거래 두 번 입력 방지(고정 키) ◀── ④ 승인된 거래만 입력
```

## 무엇을 보여 주나

| 단계 | 구현 | 파일 |
|---|---|---|
| ① 은행별 양식 변환 | 머리글 위치·열 이름·금액 표기(입금/출금 두 열, 부호 있는 한 열)·날짜 형식·CP949 CSV가 다른 3개 양식을 같은 형식으로 변환. 안내 문구·합계 줄은 자동 제외 | `ledger_demo/normalize.py` |
| ② 과목 분류 | 거래처·적요 규칙표로 세입·세출 과목 분류. 맞는 규칙이 없으면 `검토 필요`. 담당자가 정한 과목은 `learn()` 으로 규칙표에 쌓여 다음 달부터 자동 분류 | `ledger_demo/classify.py`, `rules/accounts.csv` |
| AI 제안(선택) | 규칙에 없는 거래만 AI가 과목을 제안하도록 꽂는 자리(`suggester`)만 열어 둠. 제안은 `확인 필요` 상태로만 들어가고 사람이 승인해야 입력됨. 데모에는 외부 API 호출 없음 | `classify.py` |
| ③ 검토 화면 | 상태별 색으로 구분한 HTML 한 장 | `ledger_demo/report.py` |
| ④ 입력 | `자동`·`승인` 상태만 입력, `검토 필요`는 보류. 일괄 등록 API형(`ApiEntry`, 테스트 완료)과 화면 자동 입력형(`BrowserEntry`, Playwright 골격) 두 가지 어댑터 | `ledger_demo/entry.py` |
| ⑤ 중복 방지 | 일시·금액·잔액·적요·거래처로 만든 고정 키. 같은 파일을 다시 올려도 두 번 입력되지 않음 | `ledger_demo/dedupe.py` |

샘플 실행 결과: [docs/sample-output.md](docs/sample-output.md) (17건 중 자동 15건, 검토 필요 2건)

## 실행

```bash
pip install -r requirements.txt
python scripts/make_samples.py                       # 가상 샘플 3개 생성
python -m ledger_demo run samples/A은행_202611.xlsx samples/B은행_202611.xlsx samples/C은행_202611.csv
# -> out/review.html (검토 화면), out/review.json

python -m ledger_demo serve --port 8765              # 모의 회계 입력 화면 (http://127.0.0.1:8765)
python -m ledger_demo enter out/review.json          # 입력 결과: {'입력': 15, '보류': 2}
python -m ledger_demo enter out/review.json          # 다시 실행: {'중복': 15, '보류': 2}

pytest -q                                            # 6 passed
```

## 실제 도입 시 달라지는 부분

- **입력 방식**: 대상 시스템에 공식 연계(일괄 등록·업로드)가 있으면 그 양식에 맞춰 `ApiEntry` 자리에 붙이고, 화면 입력만 가능하면 `BrowserEntry`의 입력 칸 위치(`SELECTORS`)를 실제 화면 분석 후 교체합니다. 이 저장소의 실행 환경에는 브라우저가 없어 `BrowserEntry`는 자동 테스트하지 않았습니다.
- **로그인·인증서**: 담당자가 직접 합니다. 비밀번호와 인증서는 프로그램에 저장하지 않습니다.
- **과목표**: `rules/accounts.csv`의 과목은 예시입니다. 기관에서 쓰는 세입·세출 예산과목표로 바꿉니다.
- **은행 양식**: 실제 기관의 은행별 파일을 받아 `COLUMN_ALIASES`에 열 이름을 더하고, 양식마다 테스트 파일을 추가합니다.

## 기술

Python 3.11+, pandas, openpyxl, FastAPI(모의 화면), httpx, pytest, (선택) Playwright
