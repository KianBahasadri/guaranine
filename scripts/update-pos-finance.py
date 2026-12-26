#!/usr/bin/env python3
"""Publish an aggregate-only private Finance snapshot to the two POS panels."""
import base64
import html
import json
import os
import re
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "https://monitoring.tail3a78b9.ts.net"
FOLDER = "personal-operating-system"
UIDS = ("personal-os-tv", "personal-os-monitor")
PALETTE = (
    "#62c8d8", "#8ba7c9", "#b9aaef", "#a6c9c5",
    "#95a4b9", "#b7a1c7", "#a7c3e0", "#c1bfb0",
    "#8eb4bf", "#8d91c1", "#a5b4c4", "#d2c3d6",
)


def read_snapshot(stream):
    data = json.load(stream, parse_float=Decimal)
    expected = {"period_start", "period_end", "currency", "coverage", "source_as_of", "categories"}
    if not isinstance(data, dict) or set(data) != expected:
        raise ValueError("Expected aggregate snapshot fields only.")
    start = date.fromisoformat(data["period_start"])
    end = date.fromisoformat(data["period_end"])
    if end < start:
        raise ValueError("Invalid period.")
    currency = data["currency"]
    if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Expected one ISO currency.")
    if data["coverage"] not in ("partial", "complete"):
        raise ValueError("Coverage must be partial or complete.")
    source_as_of = data["source_as_of"]
    if source_as_of is not None:
        if datetime.fromisoformat(source_as_of.replace("Z", "+00:00")).tzinfo is None:
            raise ValueError("Freshness timestamp must include timezone.")
    categories = data["categories"]
    if not isinstance(categories, list) or len(categories) > len(PALETTE):
        raise ValueError("Expected at most twelve aggregate categories.")
    result = []
    seen = set()
    for row in categories:
        if not isinstance(row, dict) or set(row) != {"category", "amount"}:
            raise ValueError("Expected only category and amount.")
        name = row["category"]
        if not isinstance(name, str) or not 1 <= len(name) <= 60 or any(ord(c) < 32 for c in name):
            raise ValueError("Expected a broad, printable category label.")
        if name.casefold() in seen:
            raise ValueError("Duplicate category.")
        seen.add(name.casefold())
        amount = Decimal(str(row["amount"]))
        if not amount.is_finite() or not 0 <= amount < Decimal("1000000000000"):
            raise ValueError("Expected nonnegative aggregate amount.")
        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError("Amounts must have no fractional cents.")
        if amount:
            result.append((name, amount))
    return start, end, currency, data["coverage"], source_as_of, sorted(result, key=lambda x: -x[1])


def render(snapshot, heading, uid):
    start, end, currency, coverage, freshness, rows = snapshot
    size = 15 if uid == UIDS[0] else 14
    total = sum((amount for _, amount in rows), Decimal(0))
    money = lambda amount: f"{amount:,.2f}"
    period = f"{start:%b %d}–{end:%b %d, %Y}"
    summary = f"{html.escape(currency)} {money(total)} classified spend · {html.escape(period)}"
    if rows:
        circles = ['<circle cx="60" cy="60" r="44" fill="none" stroke="#263137" stroke-width="24"/>']
        offset = Decimal(0)
        for (_, amount), color in zip(rows, PALETTE):
            share = amount / total * 100
            circles.append(
                f'<circle cx="60" cy="60" r="44" fill="none" stroke="{color}" stroke-width="24" '
                f'pathLength="100" stroke-dasharray="{share:.8f} {100-share:.8f}" '
                f'stroke-dashoffset="{-offset:.8f}" transform="rotate(-90 60 60)"/>'
            )
            offset += share
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">' + "".join(circles) + "</svg>"
        encoded = base64.b64encode(svg.encode()).decode()
        legend = "".join(
            f'<div style="display:flex;align-items:center;gap:6px;line-height:17px">'
            f'<span style="display:inline-block;width:9px;height:9px;flex-shrink:0;background:{color}"></span>'
            f'<span style="flex:1;min-width:0;overflow-wrap:anywhere">{html.escape(name)}</span>'
            f'<span style="font-variant-numeric:tabular-nums;white-space:nowrap">{money(amount)}</span></div>'
            for (name, amount), color in zip(rows, PALETTE)
        )
        chart = (
            f'<div style="display:flex;align-items:center;gap:12px;font-size:{size}px;margin:5px 0">'
            f'<img style="width:106px;height:106px;flex-shrink:0" src="data:image/svg+xml;base64,{encoded}" '
            f'alt="Donut of positive classified spending categories"/>'
            f'<div style="flex:1">{legend}</div></div>'
        )
    else:
        summary = f"No positive classified spending observed · {html.escape(period)}"
        chart = ""
    completeness = "Partial coverage" if coverage == "partial" else "Complete source coverage"
    fresh = "Source freshness unknown" if freshness is None else f"Source as of {html.escape(freshness)}"
    return (
        heading + f'<div style="font-size:{size}px;color:#dbe3e6;font-weight:600">{summary}</div>' + chart
        + f'<div style="font-size:11px;color:#d6ad63">{completeness} · {fresh}</div>'
        + '<div style="font-size:11px;color:#849094">Posted expenses only; transfers, income and uncertain categories excluded.</div>'
    )


def update_panel(dashboard, snapshot, uid):
    panels = dashboard["panels"]
    finance = next(p for p in panels if p["id"] == 12 and p["type"] == "text")
    if not re.search(r">Finance</strong>", finance["options"]["content"]):
        raise ValueError("Finance panel identity changed.")
    heading = finance["options"]["content"].split("</div>", 1)[0] + "</div>"
    finance["options"]["content"] = render(snapshot, heading, uid)
    finance["description"] = "Private aggregate-only snapshot, not a live feed. Currency, coverage and source freshness shown; no raw records or shared datasource."
    grid = finance["gridPos"]
    bottom = grid["y"] + grid["h"]
    required = max(7, 3 + (len(snapshot[-1]) + 1) // 2)
    delta = max(0, required - grid["h"])
    grid["h"] += delta
    for panel in panels:
        if panel is not finance and panel["gridPos"]["y"] >= bottom:
            panel["gridPos"]["y"] += delta
    for i, a in enumerate(panels):
        ga = a["gridPos"]
        for b in panels[i + 1:]:
            gb = b["gridPos"]
            if not (ga["x"] + ga["w"] <= gb["x"] or gb["x"] + gb["w"] <= ga["x"]
                    or ga["y"] + ga["h"] <= gb["y"] or gb["y"] + gb["h"] <= ga["y"]):
                raise ValueError("Finance panel would overlap another panel.")


def main():
    snapshot = read_snapshot(sys.stdin)
    state = Path(os.environ.get("GUARANINE_OPERATOR_DIR", Path.home() / ".local/state/guaranine-kairos"))
    admin = (state / "monitoring/admin-password").read_text().strip()
    pi = (state / "kiosk/viewer-password").read_text().strip()

    def api(path, payload=None, *, user="admin", password=admin):
        headers = {"Content-Type": "application/json"}
        if user is not None:
            headers["Authorization"] = "Basic " + base64.b64encode((user + ":" + password).encode()).decode()
        req = Request(BASE + path, None if payload is None else json.dumps(payload).encode(), headers=headers)
        with urlopen(req, timeout=30) as res:
            return json.load(res)

    def expect_denied(path, status, **kwargs):
        try:
            api(path, **kwargs)
        except HTTPError as error:
            if error.code == status:
                return
            raise
        raise RuntimeError("Unexpected access to private dashboard.")

    # Fail closed. No shared datasource is needed because the snapshot is embedded in the
    # dashboard document itself. Recheck the actual permission boundary on every publish.
    users = api("/api/org/users")
    assert sorted((u["login"], u["role"]) for u in users) == [("admin", "Admin"), ("grafana-pi", "Viewer")]
    owner = next(u["userId"] for u in users if u["login"] == "admin")
    viewer = next(u["userId"] for u in users if u["login"] == "grafana-pi")
    assert all(u["login"] in {"admin", "grafana-pi"} for u in api("/api/users"))
    assert not api("/api/serviceaccounts/search?perpage=100").get("serviceAccounts")
    assert not api("/api/teams/search?perpage=100").get("teams")
    acl = api(f"/api/folders/{FOLDER}/permissions")
    assert sorted((x["userId"], x["permission"]) for x in acl) == [(owner, 4), (viewer, 1)]
    prepared = []
    for uid in UIDS:
        path = f"/api/dashboards/uid/{uid}"
        live = api(path)
        assert live["meta"]["folderUid"] == FOLDER
        assert not api(path + "/permissions")
        expect_denied(path, 401, user=None)
        expect_denied(path + "/public-dashboards", 404)
        view = api(path, user="grafana-pi", password=pi)
        assert not view["meta"]["canEdit"]
        dashboard = live["dashboard"]
        update_panel(dashboard, snapshot, uid)
        prepared.append((path, uid, dashboard))
    for path, uid, dashboard in prepared:
        saved = api("/api/dashboards/db", {"dashboard": dashboard, "folderUid": FOLDER,
                                          "overwrite": False, "message": "Refresh private Finance snapshot"})
        assert saved["status"] == "success"
        assert api(path)["dashboard"]["panels"] == dashboard["panels"]
        assert api(path, user="grafana-pi", password=pi)["dashboard"]["panels"] == dashboard["panels"]
        expect_denied(path, 401, user=None)
        expect_denied(path + "/public-dashboards", 404)
        print(f"{uid}: private Finance snapshot saved and verified", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, HTTPError, OSError, ValueError, KeyError, TypeError, InvalidOperation, RuntimeError):
        # Never emit private values or exception payloads.
        sys.exit("Finance snapshot not fully published; inspect dashboard state before retrying.")
