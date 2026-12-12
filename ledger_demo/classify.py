"""거래를 세입·세출 과목으로 분류한다.

1) 규칙표(rules/accounts.csv)로 먼저 분류한다. 규칙은 위에서 아래로 보고 처음 맞는 것을 쓴다.
2) 규칙에 없는 거래는 '검토 필요'로 남긴다. 사람이 확인한 결과를 learn() 으로 규칙표에 더하면
   다음 달부터 같은 거래처는 자동으로 분류된다.
3) AI 제안은 suggester 로 꽂을 수 있게만 열어 두었다(데모에는 네트워크 호출 없음).
   AI 제안도 '확인 필요' 상태로만 들어가고, 사람이 승인해야 입력 단계로 넘어간다.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from .normalize import Transaction

REVIEW = "검토 필요"


@dataclass
class Rule:
    direction: str      # 입금/출금/* (모두)
    field: str          # counterparty / memo
    keyword: str
    account: str        # 예: 세출 > 운영비 > 공공요금
    counterparty_group: str = ""  # 거래처 구분(예: 한국전력)


@dataclass
class Classified:
    tx: Transaction
    account: str
    status: str         # 자동 / 확인 필요 / 검토 필요 / 승인
    reason: str
    counterparty_group: str = ""


def load_rules(path: str | Path) -> list[Rule]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [Rule(r["direction"], r["field"], r["keyword"], r["account"], r.get("counterparty_group", ""))
                for r in csv.DictReader(f) if r.get("keyword")]


def classify(tx: Transaction, rules: list[Rule],
             suggester: Optional[Callable[[Transaction], Optional[str]]] = None) -> Classified:
    for rule in rules:
        if rule.direction not in ("*", tx.direction):
            continue
        text = tx.counterparty if rule.field == "counterparty" else tx.memo
        if rule.keyword and rule.keyword in text:
            return Classified(tx, rule.account, "자동",
                              f"규칙: {rule.field}에 '{rule.keyword}' 포함", rule.counterparty_group)
    if suggester:
        guess = suggester(tx)
        if guess:
            return Classified(tx, guess, "확인 필요", "AI 제안(사람 확인 전)")
    return Classified(tx, REVIEW, "검토 필요", "맞는 규칙 없음")


def classify_all(txs: list[Transaction], rules: list[Rule], suggester=None) -> list[Classified]:
    return [classify(t, rules, suggester) for t in txs]


def learn(path: str | Path, tx: Transaction, account: str, counterparty_group: str = "") -> Rule:
    """사람이 확정한 분류를 규칙표 끝에 더한다. 거래처명이 있으면 거래처, 없으면 적요로 규칙을 만든다."""
    field, keyword = ("counterparty", tx.counterparty) if tx.counterparty else ("memo", tx.memo)
    rule = Rule(tx.direction, field, keyword, account, counterparty_group or keyword)
    with open(path, "a", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow([rule.direction, rule.field, rule.keyword, rule.account, rule.counterparty_group])
    return rule
