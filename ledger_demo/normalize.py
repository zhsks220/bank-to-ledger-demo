"""은행별 거래내역 파일(xlsx/csv)을 하나의 표준 형식으로 바꾼다.

은행마다 머리글 위치, 열 이름, 금액 표기(입금/출금 두 열 또는 부호 있는 한 열)가 다르다.
여기서는 열 이름 사전으로 머리글 행을 찾아 표준 열로 맞춘다.
새 은행 양식은 COLUMN_ALIASES 에 열 이름을 더하면 된다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

import pandas as pd

# 표준 열 -> 은행 파일에서 쓰이는 열 이름 후보
COLUMN_ALIASES: dict[str, list[str]] = {
    "date": ["거래일시", "거래일자", "거래일", "일자", "거래 일시", "날짜"],
    "memo": ["적요", "거래내용", "내용", "거래구분", "구분"],
    "counterparty": ["기재내용", "받는분/보낸분", "상대방", "거래처", "의뢰인/수취인", "상대계좌예금주명", "메모"],
    "deposit": ["입금", "입금액", "맡기신금액", "입금금액", "들어온돈"],
    "withdrawal": ["출금", "출금액", "찾으신금액", "출금금액", "나간돈"],
    "amount": ["거래금액", "금액"],
    "balance": ["잔액", "거래후잔액", "거래 후 잔액"],
}

REQUIRED = ("date",)


@dataclass
class Transaction:
    source: str          # 원본 파일 이름
    row: int             # 원본 행 번호(1부터, 엑셀 기준)
    date: str            # YYYY-MM-DD HH:MM
    direction: str       # "입금" 또는 "출금"
    amount: int          # 원 단위, 양수
    balance: int | None
    memo: str
    counterparty: str

    def to_dict(self) -> dict:
        return asdict(self)


def _clean(s) -> str:
    return re.sub(r"\s+", "", str(s)) if s is not None else ""


def _find_header(raw: pd.DataFrame, max_scan: int = 15) -> tuple[int, dict[str, int]]:
    """앞쪽 행을 훑어 표준 열 이름이 가장 많이 맞는 행을 머리글로 본다."""
    alias_lookup = {_clean(a): key for key, names in COLUMN_ALIASES.items() for a in names}
    best: tuple[int, dict[str, int]] = (-1, {})
    for i in range(min(max_scan, len(raw))):
        found: dict[str, int] = {}
        for j, cell in enumerate(raw.iloc[i].tolist()):
            key = alias_lookup.get(_clean(cell))
            if key and key not in found:
                found[key] = j
        if len(found) > len(best[1]):
            best = (i, found)
    header_row, cols = best
    if header_row < 0 or not all(k in cols for k in REQUIRED):
        raise ValueError("머리글 행을 찾지 못했습니다. COLUMN_ALIASES 에 이 은행의 열 이름을 추가해 주세요.")
    if not ("amount" in cols or "deposit" in cols or "withdrawal" in cols):
        raise ValueError("금액 열(입금/출금 또는 거래금액)을 찾지 못했습니다.")
    return header_row, cols


def _to_int(v) -> int:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return 0
    s = str(v).replace(",", "").replace("원", "").strip()
    if s in ("", "-", "nan"):
        return 0
    return int(round(float(s)))


def _to_date(v) -> str:
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.strftime("%Y-%m-%d %H:%M")
    s = str(v).strip().replace(".", "-").replace("/", "-")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d %H:%M")
        except ValueError:
            continue
    raise ValueError(f"날짜 형식을 읽지 못했습니다: {v!r}")


def read_raw(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        for enc in ("utf-8-sig", "cp949"):
            try:
                return pd.read_csv(path, header=None, dtype=object, encoding=enc)
            except UnicodeDecodeError:
                continue
        raise ValueError(f"인코딩을 알 수 없습니다: {path}")
    return pd.read_excel(path, header=None, dtype=object)


def normalize_file(path: str | Path) -> list[Transaction]:
    path = Path(path)
    raw = read_raw(path)
    header_row, cols = _find_header(raw)
    out: list[Transaction] = []
    for i in range(header_row + 1, len(raw)):
        r = raw.iloc[i].tolist()
        date_cell = r[cols["date"]]
        if date_cell is None or (isinstance(date_cell, float) and pd.isna(date_cell)) or str(date_cell).strip() == "":
            continue  # 빈 줄, 합계 줄 등
        try:
            date = _to_date(date_cell)
        except ValueError:
            continue  # "합계" 같은 꼬리 행
        if "amount" in cols:
            amt = _to_int(r[cols["amount"]])
            direction = "입금" if amt >= 0 else "출금"
            amount = abs(amt)
        else:
            dep = _to_int(r[cols["deposit"]]) if "deposit" in cols else 0
            wd = _to_int(r[cols["withdrawal"]]) if "withdrawal" in cols else 0
            direction, amount = ("입금", dep) if dep else ("출금", wd)
        if amount == 0:
            continue
        bal = _to_int(r[cols["balance"]]) if "balance" in cols else None
        memo = str(r[cols["memo"]]).strip() if "memo" in cols and r[cols["memo"]] is not None else ""
        cp = str(r[cols["counterparty"]]).strip() if "counterparty" in cols and r[cols["counterparty"]] is not None else ""
        memo = "" if memo == "nan" else memo
        cp = "" if cp == "nan" else cp
        out.append(Transaction(path.name, i + 1, date, direction, amount, bal, memo, cp))
    return out
