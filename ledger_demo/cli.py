"""명령줄 실행.

  python -m ledger_demo run samples/*.xlsx samples/*.csv --rules rules/accounts.csv --out out
  python -m ledger_demo serve --port 8765            # 모의 입력 화면 띄우기
  python -m ledger_demo enter out/review.json --base-url http://127.0.0.1:8765
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .classify import Classified, classify_all, load_rules
from .entry import ApiEntry
from .normalize import Transaction, normalize_file
from .report import write_html


def cmd_run(a) -> None:
    rules = load_rules(a.rules)
    txs: list[Transaction] = []
    for f in a.files:
        got = normalize_file(f)
        print(f"{Path(f).name}: {len(got)}건 읽음")
        txs.extend(got)
    items = classify_all(sorted(txs, key=lambda t: t.date), rules)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "review.json").write_text(json.dumps(
        [{"tx": c.tx.to_dict(), "account": c.account, "status": c.status, "reason": c.reason,
          "counterparty_group": c.counterparty_group} for c in items], ensure_ascii=False, indent=1), encoding="utf-8")
    write_html(items, out / "review.html")
    auto = sum(c.status == "자동" for c in items)
    print(f"분류: 전체 {len(items)}건, 자동 {auto}건, 검토 필요 {len(items) - auto}건 -> {out}/review.html")


def load_review(path: str) -> list[Classified]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Classified(Transaction(**d["tx"]), d["account"], d["status"], d["reason"],
                       d.get("counterparty_group", "")) for d in data]


def cmd_enter(a) -> None:
    results = ApiEntry(a.base_url).enter(load_review(a.review))
    from collections import Counter
    print("입력 결과:", dict(Counter(r.status for r in results)))


def cmd_serve(a) -> None:
    import uvicorn
    from .mock_server import create_app
    Path("out").mkdir(exist_ok=True)
    uvicorn.run(create_app(a.db), host="127.0.0.1", port=a.port)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="ledger_demo")
    sub = p.add_subparsers(required=True)
    r = sub.add_parser("run"); r.add_argument("files", nargs="+"); r.add_argument("--rules", default="rules/accounts.csv")
    r.add_argument("--out", default="out"); r.set_defaults(fn=cmd_run)
    e = sub.add_parser("enter"); e.add_argument("review"); e.add_argument("--base-url", default="http://127.0.0.1:8765")
    e.set_defaults(fn=cmd_enter)
    s = sub.add_parser("serve"); s.add_argument("--port", type=int, default=8765); s.add_argument("--db", default="out/mock.db")
    s.set_defaults(fn=cmd_serve)
    a = p.parse_args(argv)
    a.fn(a)
