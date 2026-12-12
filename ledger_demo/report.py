"""담당자가 보는 검토 화면(정적 HTML 한 장)을 만든다."""
from __future__ import annotations

import html
from collections import Counter
from pathlib import Path

from .classify import Classified
from .dedupe import tx_key

COLORS = {"자동": "#e6f4ea", "승인": "#e6f4ea", "확인 필요": "#fff4ce", "검토 필요": "#fde2e1"}


def write_html(items: list[Classified], path: str | Path) -> Path:
    path = Path(path)
    cnt = Counter(c.status for c in items)
    rows = []
    for c in items:
        t = c.tx
        rows.append(
            f"<tr style='background:{COLORS.get(c.status, '#fff')}'>"
            f"<td>{html.escape(t.source)}:{t.row}</td><td>{t.date}</td><td>{t.direction}</td>"
            f"<td style='text-align:right'>{t.amount:,}</td><td>{html.escape(t.counterparty)}</td>"
            f"<td>{html.escape(t.memo)}</td><td>{html.escape(c.account)}</td>"
            f"<td>{c.status}</td><td>{html.escape(c.reason)}</td><td><code>{tx_key(t)}</code></td></tr>")
    summary = " · ".join(f"{k} {v}건" for k, v in cnt.most_common())
    path.write_text(f"""<!doctype html><html lang="ko"><meta charset="utf-8"><title>거래 분류 검토</title>
<body style="font-family:sans-serif;margin:24px">
<h1>거래 분류 검토 (데모)</h1>
<p>전체 {len(items)}건 · {summary}</p>
<p>초록: 규칙으로 분류되어 바로 입력 가능 · 노랑: AI 제안, 확인 후 입력 · 빨강: 담당자가 과목을 정해야 함</p>
<table border="1" cellpadding="4" style="border-collapse:collapse;font-size:13px">
<tr><th>원본</th><th>일시</th><th>구분</th><th>금액</th><th>거래처</th><th>적요</th><th>과목</th><th>상태</th><th>근거</th><th>중복 방지 키</th></tr>
{''.join(rows)}</table></body></html>""", encoding="utf-8")
    return path
