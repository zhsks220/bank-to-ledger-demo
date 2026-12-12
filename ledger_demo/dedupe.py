"""같은 거래가 두 번 입력되지 않게 거래마다 고정 키를 만든다.

같은 파일을 다시 올리거나, 기간이 겹치는 파일을 올려도 같은 키가 나오도록
원본 파일 이름은 빼고 거래 자체의 값(일시, 방향, 금액, 잔액, 적요, 거래처)만 쓴다.
"""
from __future__ import annotations

import hashlib

from .normalize import Transaction


def tx_key(tx: Transaction, account_alias: str = "") -> str:
    parts = [account_alias, tx.date, tx.direction, str(tx.amount),
             "" if tx.balance is None else str(tx.balance), tx.memo, tx.counterparty]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]
