"""회계 프로그램 입력 화면을 흉내 낸 모의 서버.

실제 희망이음과는 무관한 연습용 화면이다. 실제 연동은 착수 후 실제 화면과 양식을 분석해
entry.py 의 어댑터만 바꿔 끼우는 구조로 만든다.

- GET  /              : 입력 폼과 입력된 전표 목록(사람이 보는 화면, 브라우저 자동화 대상)
- POST /entries/form  : 폼 제출
- POST /api/entries   : JSON 입력(같은 key 는 409로 거부)
- GET  /api/entries   : 입력된 전표 목록
"""
from __future__ import annotations

import html
import sqlite3
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel


class Entry(BaseModel):
    key: str
    date: str
    direction: str
    account: str
    amount: int
    memo: str = ""
    counterparty: str = ""


def create_app(db_path: str | Path = ":memory:") -> FastAPI:
    app = FastAPI(title="모의 회계 입력 화면")
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.execute("""CREATE TABLE IF NOT EXISTS entries(
        key TEXT PRIMARY KEY, date TEXT, direction TEXT, account TEXT,
        amount INTEGER, memo TEXT, counterparty TEXT)""")

    def insert(e: Entry) -> None:
        try:
            conn.execute("INSERT INTO entries VALUES (?,?,?,?,?,?,?)",
                         (e.key, e.date, e.direction, e.account, e.amount, e.memo, e.counterparty))
            conn.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="이미 입력된 거래입니다")

    @app.post("/api/entries", status_code=201)
    def api_create(e: Entry):
        insert(e)
        return {"ok": True, "key": e.key}

    @app.get("/api/entries")
    def api_list():
        rows = conn.execute("SELECT key,date,direction,account,amount,memo,counterparty FROM entries ORDER BY date").fetchall()
        cols = ["key", "date", "direction", "account", "amount", "memo", "counterparty"]
        return [dict(zip(cols, r)) for r in rows]

    @app.post("/entries/form")
    def form_create(key: str = Form(...), date: str = Form(...), direction: str = Form(...),
                    account: str = Form(...), amount: int = Form(...),
                    memo: str = Form(""), counterparty: str = Form("")):
        try:
            insert(Entry(key=key, date=date, direction=direction, account=account,
                         amount=amount, memo=memo, counterparty=counterparty))
            return RedirectResponse("/?result=saved", status_code=303)
        except HTTPException:
            return RedirectResponse("/?result=duplicate", status_code=303)

    @app.get("/", response_class=HTMLResponse)
    def index(result: str = ""):
        rows = api_list()
        trs = "".join(
            f"<tr><td>{html.escape(r['date'])}</td><td>{r['direction']}</td><td>{html.escape(r['account'])}</td>"
            f"<td style='text-align:right'>{r['amount']:,}</td><td>{html.escape(r['counterparty'])}</td>"
            f"<td>{html.escape(r['memo'])}</td></tr>" for r in rows)
        msg = {"saved": "저장했습니다.", "duplicate": "이미 입력된 거래라 저장하지 않았습니다."}.get(result, "")
        return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><title>모의 회계 입력</title>
<body style="font-family:sans-serif;max-width:960px;margin:24px auto">
<h1>모의 회계 입력 화면 <small style="color:#888">(연습용, 실제 시스템 아님)</small></h1>
<p id="result">{msg}</p>
<form method="post" action="/entries/form">
 <label>키 <input name="key" id="f-key"></label>
 <label>일시 <input name="date" id="f-date"></label>
 <label>구분 <select name="direction" id="f-direction"><option>입금</option><option>출금</option></select></label>
 <label>과목 <input name="account" id="f-account" size="30"></label>
 <label>금액 <input name="amount" id="f-amount" type="number"></label>
 <label>거래처 <input name="counterparty" id="f-counterparty"></label>
 <label>적요 <input name="memo" id="f-memo"></label>
 <button id="f-save">저장</button>
</form>
<h2>입력된 전표 {len(rows)}건</h2>
<table border="1" cellpadding="4" style="border-collapse:collapse;width:100%">
<tr><th>일시</th><th>구분</th><th>과목</th><th>금액</th><th>거래처</th><th>적요</th></tr>{trs}</table>
</body></html>"""

    return app
