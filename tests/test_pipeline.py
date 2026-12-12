import shutil

from fastapi.testclient import TestClient

from ledger_demo.classify import REVIEW, classify_all, learn, load_rules
from ledger_demo.dedupe import tx_key
from ledger_demo.entry import ApiEntry
from ledger_demo.mock_server import create_app
from ledger_demo.normalize import normalize_file

RULES = "rules/accounts.csv"


def test_three_bank_formats_normalize(samples):
    a = normalize_file(samples / "A은행_202611.xlsx")
    b = normalize_file(samples / "B은행_202611.xlsx")
    c = normalize_file(samples / "C은행_202611.csv")
    assert (len(a), len(b), len(c)) == (7, 6, 4)          # 안내 문구·합계 줄은 빠짐
    assert a[0].date == "2026-11-03 09:12" and a[0].direction == "입금" and a[0].amount == 12_000_000
    assert b[1].direction == "출금" and b[1].amount == 640_000   # 부호 있는 한 열
    assert c[1].amount == 87_600 and c[1].date == "2026-11-11 00:00"  # CP949, 쉼표 금액, YYYYMMDD


def test_rules_then_review(samples):
    txs = normalize_file(samples / "A은행_202611.xlsx")
    items = classify_all(txs, load_rules(RULES))
    by_cp = {c.tx.counterparty: c for c in items}
    assert by_cp["한국전력공사"].account == "세출 > 운영비 > 공공요금"
    assert by_cp["김OO"].status == "검토 필요" and by_cp["김OO"].account == REVIEW


def test_learn_makes_next_month_automatic(samples, tmp_path):
    rules_copy = tmp_path / "rules.csv"
    shutil.copy(RULES, rules_copy)
    tx = next(t for t in normalize_file(samples / "C은행_202611.csv") if t.counterparty == "OO철물")
    assert classify_all([tx], load_rules(rules_copy))[0].status == "검토 필요"
    learn(rules_copy, tx, "세출 > 운영비 > 수용비 및 수수료")
    assert classify_all([tx], load_rules(rules_copy))[0].status == "자동"


def test_key_is_stable_across_reupload(samples):
    first = [tx_key(t) for t in normalize_file(samples / "B은행_202611.xlsx")]
    again = [tx_key(t) for t in normalize_file(samples / "B은행_202611.xlsx")]
    assert first == again and len(set(first)) == len(first)


def test_entry_skips_review_and_blocks_duplicates(samples):
    txs = normalize_file(samples / "A은행_202611.xlsx")
    items = classify_all(txs, load_rules(RULES))
    client = TestClient(create_app(":memory:"))
    entry = ApiEntry(client=client)
    first = entry.enter(items)
    assert [r.status for r in first].count("입력") == 6
    assert [r.status for r in first].count("보류") == 1          # 검토 필요 1건은 넘기지 않음
    second = entry.enter(items)                                   # 같은 파일을 다시 올려도
    assert [r.status for r in second].count("중복") == 6          # 두 번 입력되지 않음
    assert len(client.get("/api/entries").json()) == 6


def test_mock_form_screen(samples):
    client = TestClient(create_app(":memory:"))
    form = {"key": "k1", "date": "2026-11-05 10:00", "direction": "출금", "account": "세출 > 운영비 > 공공요금",
            "amount": "412300", "counterparty": "한국전력공사", "memo": "자동이체"}
    r1 = client.post("/entries/form", data=form)
    r2 = client.post("/entries/form", data=form)
    assert "저장했습니다" in r1.text
    assert "이미 입력된" in r2.text
    assert "412,300" in client.get("/").text
