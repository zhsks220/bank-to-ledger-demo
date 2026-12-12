"""분류가 끝난 거래를 회계 프로그램에 입력하는 어댑터.

입력 방식은 대상 시스템에 따라 바꿔 끼운다.
- ApiEntry       : 일괄 등록 API/업로드가 있는 경우(데모에서는 모의 서버 JSON API). 테스트로 검증함.
- BrowserEntry   : 화면 입력만 가능한 경우의 브라우저 자동화 골격(Playwright).
                   실제 화면의 입력 칸 위치는 착수 후 분석해 SELECTORS 만 바꾼다.
                   이 저장소의 CI 환경에는 브라우저가 없어 이 클래스는 자동 테스트하지 않았다.

공통 원칙
- '자동'(규칙으로 분류) 또는 '승인'(사람이 확인) 상태만 입력한다. '검토 필요', '확인 필요'는 넘기지 않는다.
- 같은 key 가 이미 있으면 건너뛰고 '중복'으로 기록한다.
- 로그인과 인증서는 담당자가 직접 한다. 비밀번호·인증서는 이 프로그램에 저장하지 않는다.
"""
from __future__ import annotations

from dataclasses import dataclass

import httpx

from .classify import Classified
from .dedupe import tx_key

ENTERABLE = {"자동", "승인"}


@dataclass
class EntryResult:
    key: str
    status: str   # 입력 / 중복 / 보류 / 실패
    detail: str = ""


def _payload(c: Classified) -> dict:
    t = c.tx
    return {"key": tx_key(t), "date": t.date, "direction": t.direction, "account": c.account,
            "amount": t.amount, "memo": t.memo, "counterparty": t.counterparty}


class ApiEntry:
    def __init__(self, base_url: str = "http://127.0.0.1:8765", client: httpx.Client | None = None):
        self.client = client or httpx.Client(base_url=base_url, timeout=10)

    def enter(self, items: list[Classified]) -> list[EntryResult]:
        results = []
        for c in items:
            p = _payload(c)
            if c.status not in ENTERABLE:
                results.append(EntryResult(p["key"], "보류", c.status))
                continue
            r = self.client.post("/api/entries", json=p)
            if r.status_code == 201:
                results.append(EntryResult(p["key"], "입력"))
            elif r.status_code == 409:
                results.append(EntryResult(p["key"], "중복", "이미 입력된 거래"))
            else:
                results.append(EntryResult(p["key"], "실패", f"HTTP {r.status_code}"))
        return results


class BrowserEntry:
    """화면 자동 입력 골격. 담당자가 로그인한 브라우저 화면에서 한 건씩 입력한다."""

    SELECTORS = {  # 모의 화면 기준. 실제 시스템 분석 후 교체
        "key": "#f-key", "date": "#f-date", "direction": "#f-direction", "account": "#f-account",
        "amount": "#f-amount", "counterparty": "#f-counterparty", "memo": "#f-memo",
        "save": "#f-save", "result": "#result",
    }

    def __init__(self, page, form_url: str):
        self.page, self.form_url = page, form_url

    def enter(self, items: list[Classified]) -> list[EntryResult]:
        s, results = self.SELECTORS, []
        for c in items:
            p = _payload(c)
            if c.status not in ENTERABLE:
                results.append(EntryResult(p["key"], "보류", c.status))
                continue
            self.page.goto(self.form_url)
            for field in ("key", "date", "account", "amount", "counterparty", "memo"):
                self.page.fill(s[field], str(p[field]))
            self.page.select_option(s["direction"], p["direction"])
            self.page.click(s["save"])
            msg = self.page.text_content(s["result"]) or ""
            results.append(EntryResult(p["key"], "중복" if "이미" in msg else "입력", msg))
        return results
