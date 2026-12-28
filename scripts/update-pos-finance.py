#!/usr/bin/env python3
"""Publish an aggregate-only private Finance snapshot to the two POS panels."""
import base64
import csv
import html
import io
import json
import os
import re
import sys
import time
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "https://monitoring.tail3a78b9.ts.net"
UIDS = ("personal-os-tv", "personal-os-monitor")
DATASOURCE = {"uid": "pos-inline-csv", "type": "grafana-testdata-datasource"}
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


def panel_models(snapshot, uid):
    start, end, currency, coverage, freshness, rows = snapshot
    total = sum((amount for _, amount in rows), Decimal(0))
    period = f"{start:%b %d}–{end:%b %d, %Y}"
    completeness = "Partial coverage" if coverage == "partial" else "Complete source coverage"
    fresh = "Source freshness unknown" if freshness is None else f"Source as of {html.escape(freshness)}"
    size = 15 if uid == UIDS[0] else 14
    description = (
        "Private aggregate posted net expenses only. This is a dated snapshot, not a live bank feed. "
        "Transfers, income and uncertain categories excluded."
    )
    footer = {
        "id": 17, "type": "text", "title": "", "transparent": True,
        "options": {
            "mode": "html",
            "content": (
                f'<div style="font-size:{size}px;color:#d6ad63;line-height:20px">'
                f'{html.escape(period)} · {completeness} · {fresh}</div>'
                f'<div style="font-size:{size}px;color:#849094;line-height:20px">'
                'Posted expenses only; transfers, income and uncertain categories excluded.</div>'
            ),
        },
        "description": description,
    }
    if not rows:
        finance = {
            "id": 12, "type": "text", "title": "Finance", "transparent": True,
            "options": {"mode": "html", "content": '<p style="color:#849094">No positive classified spending observed.</p>'},
            "description": description,
        }
        return finance, footer

    # One wide row gives native pie slices the exact category names without transformations.
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow([name for name, _ in rows])
    writer.writerow([format(amount, ".2f") for _, amount in rows])
    finance = {
        "id": 12, "type": "piechart", "transparent": True,
        "title": f"Finance · {currency} {total:,.2f} classified net spend",
        "description": description,
        "datasource": DATASOURCE.copy(),
        "targets": [{
            "refId": "A", "datasource": DATASOURCE.copy(), "scenarioId": "csv_content",
            "csvContent": stream.getvalue(),
        }],
        "fieldConfig": {
            "defaults": {
                "unit": "suffix: " + currency,
                "decimals": 2,
                "color": {"mode": "palette-classic"},
                "custom": {"hideFrom": {"legend": False, "tooltip": False, "viz": False}},
            },
            "overrides": [
                {"matcher": {"id": "byName", "options": name},
                 "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": color}}]}
                for (name, _), color in zip(rows, PALETTE)
            ],
        },
        "options": {
            "pieType": "donut",
            "displayLabels": [],
            "reduceOptions": {"values": False, "calcs": ["lastNotNull"], "fields": ""},
            "sort": "desc",
            "legend": {
                "showLegend": True, "displayMode": "table", "placement": "right",
                "values": ["value", "percent"], "width": 310 if uid == UIDS[0] else 275,
            },
            "tooltip": {"mode": "single", "sort": "none", "hideZeros": True},
        },
    }
    return finance, footer


def update_panel(dashboard, snapshot, uid):
    panels = dashboard["panels"]
    existing = next(p for p in panels if p["id"] == 12)
    if not (
        existing["type"] == "text" and (
            existing.get("title") == "Finance" or re.search(r">Finance</strong>", existing["options"]["content"])
        ) or existing["type"] == "piechart" and existing.get("title", "").startswith("Finance · ")
    ):
        raise ValueError("Finance panel identity changed.")
    footer_existing = next((p for p in panels if p["id"] == 17), None)
    if footer_existing is not None and (
        footer_existing["type"] != "text" or "Private aggregate posted net expenses only" not in footer_existing.get("description", "")
    ):
        raise ValueError("Finance footer ID already in use.")

    # Leave the operational top row intact. Finance occupies the left half;
    # the remaining six areas form two columns of three compact panels.
    areas = [10, 11, 13, 14, 15, 16]
    operational = [p for p in panels if p["id"] not in (*areas, 12, 17)]
    top = max(p["gridPos"]["y"] + p["gridPos"]["h"] for p in operational)
    area_height = max(4, (len(snapshot[-1]) + 4) // 3)
    finance, footer = panel_models(snapshot, uid)
    finance["gridPos"] = {"x": 0, "y": top, "w": 12, "h": area_height * 3 - 2}
    footer["gridPos"] = {"x": 0, "y": top + area_height * 3 - 2, "w": 12, "h": 2}
    dashboard["panels"] = panels = [p for p in panels if p["id"] not in (12, 17)]
    panels.extend([finance, footer])
    for index, number in enumerate(areas):
        item = next(p for p in panels if p["id"] == number)
        item["gridPos"] = {
            "x": 12 + (index % 2) * 6, "y": top + (index // 2) * area_height,
            "w": 6, "h": area_height,
        }
    panels.sort(key=lambda p: (p["gridPos"]["y"], p["gridPos"]["x"]))
    for i, a in enumerate(panels):
        ga = a["gridPos"]
        for b in panels[i + 1:]:
            gb = b["gridPos"]
            if not (ga["x"] + ga["w"] <= gb["x"] or gb["x"] + gb["w"] <= ga["x"]
                    or ga["y"] + ga["h"] <= gb["y"] or gb["y"] + gb["h"] <= ga["y"]):
                raise ValueError("Finance layout would overlap another panel.")
    return finance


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
    ds = api("/api/datasources/uid/" + DATASOURCE["uid"])
    assert ds["type"] == DATASOURCE["type"] and ds["uid"] == DATASOURCE["uid"]
    assert not ds.get("jsonData") and not ds.get("secureJsonFields") and not ds.get("isDefault")
    settings = api("/api/admin/settings")
    assert settings["dataproxy"]["logging"] == "false" and settings["log"]["level"] != "debug"
    prepared = []
    for uid in UIDS:
        path = f"/api/dashboards/uid/{uid}"
        live = api(path)
        assert not live["meta"].get("folderUid")
        acl = api(path + "/permissions")
        assert sorted(
            (x.get("userId"), x.get("role"), x.get("permission"), x.get("inherited")) for x in acl
        ) == sorted([(owner, None, 4, False), (viewer, None, 1, False)])
        expect_denied(path, 401, user=None)
        expect_denied(path + "/public-dashboards", 404)
        view = api(path, user="grafana-pi", password=pi)
        assert not view["meta"]["canEdit"]
        dashboard = live["dashboard"]
        panel = update_panel(dashboard, snapshot, uid)
        if panel["type"] == "piechart":
            now = int(time.time() * 1000)
            query = {"queries": panel["targets"], "from": str(now - 300000), "to": str(now)}
            for user, password in (("admin", admin), ("grafana-pi", pi)):
                result = api("/api/ds/query", query, user=user, password=password)["results"]["A"]
                assert result.get("status", 200) == 200
                assert len(result["frames"]) == 1
                frame = result["frames"][0]
                assert [f["name"] for f in frame["schema"]["fields"]] == [name for name, _ in snapshot[-1]]
                assert [f["type"] for f in frame["schema"]["fields"]] == ["number"] * len(snapshot[-1])
                assert [Decimal(str(v[0])) for v in frame["data"]["values"]] == [amount for _, amount in snapshot[-1]]
        prepared.append((path, uid, dashboard))
    for path, uid, dashboard in prepared:
        saved = api("/api/dashboards/db", {"dashboard": dashboard, "folderId": 0, "folderUid": "",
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
