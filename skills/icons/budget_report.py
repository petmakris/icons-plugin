"""What was drawn, what it cost and what was kept: the rollup the status item, `icons budget` and `icons spend` read.

All of it is worked out on read from the ledger and the audit log (design 15); nothing here is stored, and a
damaged ledger shows as `problems`, never as an error.
"""
from __future__ import annotations

import calendar
import datetime

from . import budget, common
from .budget import (as_time, counted, dollars, money, periods, row_periods, row_usd_u, usd_u)

SERIES_DAYS = 30


def _day_back(day, n):
    y, m, d = (int(x) for x in day.split("-"))
    return (datetime.date(y, m, d) - datetime.timedelta(days=n)).strftime("%Y-%m-%d")


def measured_price(rows):
    """{usd, images}: the average cost per image of the draws whose every try was measured from usage."""
    reserves = {r["request"]: r for r in rows if r.get("kind") == "reserve" and counted(r)}
    real_u = images = 0
    for r in rows:
        if r.get("kind") != "settle" or not counted(r) or not r.get("measured"):
            continue
        res = reserves.get(r.get("request"))
        if not res or not res.get("images"):
            continue
        real_u += usd_u(res.get("est_usd") or 0) + usd_u(r.get("adj_usd") or 0)
        images += int(res["images"])
    if not images:
        return None
    return {"usd": round(real_u / images / budget.MICRO, 3), "images": images}


def rollup(now_=None, cfg=None):
    from . import drawing

    now_ = now_ or budget._now()
    tz = budget.tz_name()
    rows, problems = drawing.ledger()
    events = budget.read_events()
    today, month = periods(now_, tz)
    yesterday = _day_back(today, 1)
    real = [r for r in rows if counted(r)]

    def slot():
        return {"images": 0, "usd_u": 0}

    day_t, yest_t, month_t = slot(), slot(), slot()
    by_source, by_app, by_model, by_style = {}, {}, {}, {}
    today_src = {}
    extras_u = 0
    series = {}
    cohorts = {}
    for r in real:
        d, m = row_periods(r, tz)
        imgs, usd = int(r.get("images") or 0), row_usd_u(r)
        s = series.setdefault(d, {"images": 0, "usd_u": 0, "kept": 0, "failed": 0})
        s["images"] += imgs
        s["usd_u"] += usd
        s["failed"] += int(r.get("blocked") or 0)
        c = cohorts.setdefault(m, {"images": 0, "usd_u": 0, "kept": 0})
        c["images"] += imgs
        c["usd_u"] += usd
        if d == today:
            day_t["images"] += imgs
            day_t["usd_u"] += usd
            today_src[r.get("from") or "?"] = today_src.get(r.get("from") or "?", 0) + imgs
        if d == yesterday:
            yest_t["images"] += imgs
            yest_t["usd_u"] += usd
        if m == month:
            month_t["images"] += imgs
            month_t["usd_u"] += usd
            if r.get("kind") == "reserve":
                est = usd_u(r.get("est_usd") or 0)
                for table, key in ((by_source, r.get("from") or "?"), (by_app, r.get("app") or "-"),
                                   (by_model, r.get("model") or "-"), (by_style, r.get("style") or "-")):
                    t = table.setdefault(key, {"images": 0, "usd_u": 0, "kept": 0, "refused": 0})
                    t["images"] += imgs
                    t["usd_u"] += est
            else:
                extras_u += usd
    kept_month = 0
    for e in events:
        if e.get("kind") == "keep":
            c = cohorts.setdefault(e.get("cohort") or month, {"images": 0, "usd_u": 0, "kept": 0})
            c["kept"] += 1
            if e.get("cohort") == month:
                kept_month += 1
                by_source.setdefault(e.get("from") or "?", {"images": 0, "usd_u": 0, "kept": 0, "refused": 0})["kept"] += 1
            k_day = periods(e.get("ts"), tz)[0]
            if k_day in series:
                series[k_day]["kept"] += 1
        elif e.get("kind") == "refuse" and periods(e.get("ts"), tz)[1] == month:
            by_source.setdefault(e.get("from") or "?", {"images": 0, "usd_u": 0, "kept": 0, "refused": 0})["refused"] += 1

    def out_table(table, with_kept=False):
        res = {}
        for k, t in sorted(table.items()):
            row = {"images": t["images"], "usd": dollars(t["usd_u"])}
            if with_kept:
                row.update(kept=t["kept"], refused=t["refused"],
                           per_kept=dollars(t["usd_u"] // t["kept"]) if t["kept"] else None)
            res[k] = row
        return res

    avg = month_t["usd_u"] / month_t["images"] if month_t["images"] else 0
    kept_u = int(round(avg * kept_month))
    days_in = calendar.monthrange(int(month[:4]), int(month[5:]))[1]
    dom = int(today[8:])
    pace_u = int(round(month_t["usd_u"] * days_in / dom)) if dom else month_t["usd_u"]
    days = [_day_back(today, i) for i in range(SERIES_DAYS - 1, -1, -1)]
    last = max((as_time(r.get("ts")) for r in real if r.get("kind") == "reserve" and as_time(r.get("ts"))), default=None)
    return {
        "today": {"images": day_t["images"], "usd": dollars(day_t["usd_u"]), "by_source": today_src},
        "yesterday": {"images": yest_t["images"], "usd": dollars(yest_t["usd_u"])},
        "month": {"month": month, "images": month_t["images"], "usd": dollars(month_t["usd_u"]), "kept": kept_month,
                  "per_kept": dollars(month_t["usd_u"] // kept_month) if kept_month else None,
                  "kept_usd": dollars(kept_u), "not_kept_usd": dollars(month_t["usd_u"] - kept_u),
                  "retries_naming_usd": dollars(extras_u)},
        "cohorts": {m: {"images": c["images"], "usd": dollars(c["usd_u"]), "kept": c["kept"],
                        "per_kept": dollars(c["usd_u"] // c["kept"]) if c["kept"] else None}
                    for m, c in sorted(cohorts.items())},
        "by_source": out_table(by_source, True), "by_app": out_table(by_app), "by_model": out_table(by_model),
        "by_style": out_table(by_style),
        "series": [{"day": d, "images": series.get(d, {}).get("images", 0), "usd": dollars(series.get(d, {}).get("usd_u", 0)),
                    "kept": series.get(d, {}).get("kept", 0), "failed": series.get(d, {}).get("failed", 0)} for d in days],
        "pace": {"usd": dollars(pace_u), "guess": True},
        "price": measured_price(rows),
        "last_draw": budget.stamp(last) if last else None,
        "problems": ["spend.jsonl line %d: %s" % (p["line"], p["kind"]) for p in problems],
    }


# --- the page's `stats` item ---------------------------------------------------------------------------
#
# The Budget tab (design 12) draws these numbers and works out none of them. The shape is pinned by
# `contract/samples/worker-stats.json`, which `make_samples` writes from a real worker and the page's tests load.

APPS = {"page": "Picker", "session": "Claude", "cli": "Terminal", "tty": "Terminal"}
RECENT = 12
LOG = 30
LOG_KINDS = {"pause": "pause", "resume": "resume", "change": "change", "refuse": "refuse", "push": "push",
             "trueup": "trueup", "repair": "repair", "seeded": "repair"}
SETTINGS = {"day.images": "Day images", "day.usd": "Day dollars", "month.images": "Month images",
            "month.usd": "Month dollars", "burst.images": "Burst", "burst.minutes": "Burst minutes",
            "per-request": "Per request", "warn": "Warn percent", "confirm": "Confirm percent", "notify": "Notify",
            "confirm_every_draw": "Ask every time", "extension": "Today's raise"}


def app_of(source):
    """The app behind a source: `mealy-admin` is Mealy, the page is the Picker, a session is Claude."""
    if source in APPS:
        return APPS[source]
    if source.endswith("-admin"):
        return source[:-6].capitalize()
    return source


def _day_label(day):
    return "%d %s" % (int(day[8:]), budget.MONTHS[int(day[5:7]) - 1])


def _local(ts, tz):
    t = as_time(ts)
    return budget.iso_local(t, tz) if t else None


def _log_row(e, tz):
    """One row of the Budget tab's Log: {at, kind, tone, text, by}."""
    kind = e.get("kind")
    by = e.get("by") or e.get("from") or "worker"
    tone = ""
    if kind == "pause":
        until = (", until %s" % budget.fmt_local(as_time(e["until"]), tz)) if e.get("until") else ""
        text, tone = "Paused: %s%s." % (e.get("reason") or "no reason given", until), "bad"
    elif kind == "resume":
        text = "Resumed."
    elif kind == "change":
        key = e.get("key")
        text = "%s %s to %s." % (SETTINGS.get(key, str(key).split("|")[0]), _plain(e.get("old")), _plain(e.get("new")))
    elif kind == "refuse":
        text, tone = "Refused: %s images (%s)." % (e.get("n"), ", ".join(e.get("reasons") or []) or e.get("code")), "bad"
    elif kind == "push":
        sent = e.get("sent")
        text, tone = ("Push sent: " if sent else "Push failed: ") + str(e.get("text")), "" if sent else "warn"
    elif kind == "trueup":
        text = "%s reconciled with Google: drift %s%%." % (e.get("month"), e.get("drift_pct"))
    elif kind == "seeded":
        text = "Budget file written from the defaults."
    elif kind == "repair":
        text = "Repaired: %s." % "; ".join(e.get("did") or []) if e.get("did") else "Repaired."
    else:
        text = "%s: %s" % (kind, ", ".join("%s %s" % (k, v) for k, v in e.items() if k not in ("ts", "kind", "by", "from")))
        tone = "bad" if kind in ("torn-line", "recover-billed", "settle-lost", "settle-over", "effect-failed") else ""
    return {"at": _local(e.get("ts"), tz), "kind": LOG_KINDS.get(kind, "other"), "tone": tone, "text": text, "by": by}


def _plain(v):
    if isinstance(v, dict):
        return "on" if v.get("on") else "off"
    if isinstance(v, bool):
        return "on" if v else "off"
    return "-" if v is None else str(v)


def _burst_peak(times, minutes):
    """The most images reserved inside any window of `minutes`: times is [(datetime, images)] sorted."""
    best, lo, total = 0, 0, 0
    for i, (t, n) in enumerate(times):
        total += n
        while times[lo][0] <= t - datetime.timedelta(minutes=minutes):
            total -= times[lo][1]
            lo += 1
        best = max(best, total)
    return best


def page_stats(block, limits, cfg=None, requests=None, thumb_of=None, now_=None):
    """The `stats` item the worker writes beside `status` (design 7.1, 12, 15): every number of the Budget tab
    that is not a limit. `block` is the status's budget block, `limits` its rows (`budget.limits_of`),
    `requests` the request items by id and `thumb_of(ref)` a kept picture's file in the library, or None."""
    from . import drawing

    now_ = now_ or budget._now()
    roll = rollup(now_, cfg)
    tz = budget.tz_name()
    rows, _ = drawing.ledger()
    events = budget.read_events()
    b, _ = budget.try_load()
    base = b or budget.deep_merge(budget.DEFAULT_BUDGET, {})
    reqs = requests or {}
    today, month = periods(now_, tz)
    caps = block.get("caps") or {}

    def is_test(r):
        return r.get("kind") == "reserve" and not counted(r)

    test_today = sum(int(r.get("images") or 0) for r in rows if is_test(r) and row_periods(r, tz)[0] == today)
    test_month = sum(int(r.get("images") or 0) for r in rows if is_test(r) and row_periods(r, tz)[1] == month)

    m = roll["month"]
    pace = roll["pace"]["usd"]
    month_out = {"images": m["images"], "usd": m["usd"], "pace_usd": pace,
                 "over_cap": bool(caps.get("month_usd") is not None and pace > caps["month_usd"]),
                 "kept": m["kept"], "kept_pct": int(round(m["kept"] * 100.0 / m["images"])) if m["images"] else 0,
                 "per_kept_usd": m["per_kept"]}

    history = []
    for d in roll["series"]:
        imgs, usd = d["images"], d["usd"]
        kept, failed = min(d["kept"], imgs), min(d["failed"], imgs)
        failed = min(failed, imgs - kept)
        not_kept = imgs - kept - failed
        each = usd / imgs if imgs else 0
        history.append({"day": d["day"], "images": imgs, "kept": kept, "not_kept": not_kept, "failed": failed,
                        "usd": usd, "usd_kept": round(kept * each, 2), "usd_not_kept": round(not_kept * each, 2),
                        "usd_failed": round(failed * each, 2)})

    month_rows = [r for r in rows if counted(r) and row_periods(r, tz)[1] == month]
    refusals = [e for e in events if e.get("kind") == "refuse" and periods(e.get("ts"), tz)[1] == month]
    failed_images = sum(int(r.get("blocked") or 0) for r in month_rows if r.get("kind") == "settle")
    failed_requests = len({r.get("request") for r in month_rows if r.get("kind") == "settle" and r.get("blocked")})
    drawn = m["images"] - failed_images
    outcomes = {"asked": len({r.get("request") for r in month_rows if r.get("kind") == "reserve"}) + len(refusals),
                "drawn": drawn, "kept": m["kept"], "not_kept": max(0, drawn - m["kept"]),
                "not_kept_usd": m["not_kept_usd"], "failed": failed_requests + len(refusals),
                "retries_usd": m["retries_naming_usd"], "test": test_month}

    capped = {l["key"][7:]: l["cap"] for l in limits if l["key"].startswith("source:")}
    today_src = roll["today"]["by_source"]
    names = set(roll["by_source"]) | set(today_src)
    sources = []
    for name in names:
        t = roll["by_source"].get(name) or {"images": 0, "usd": 0, "kept": 0, "refused": 0, "per_kept": None}
        sources.append({"source": name, "app": app_of(name), "images": t["images"], "usd": t["usd"],
                        "kept": t["kept"], "per_kept_usd": t["per_kept"], "refused": t["refused"],
                        "today": today_src.get(name, 0), "cap": capped.get(name)})
    sources.sort(key=lambda x: (-x["images"], x["source"]))
    totals = {"images": m["images"], "usd": m["usd"], "kept": m["kept"], "per_kept_usd": m["per_kept"],
              "refused": sum(x["refused"] for x in sources)}

    keeps = {e.get("request") for e in events if e.get("kind") == "keep"}
    extra_u, naming_u = {}, {}
    for r in rows:
        rid = r.get("request")
        if r.get("kind") == "settle":
            extra_u[rid] = extra_u.get(rid, 0) + usd_u(r.get("adj_usd") or 0)
        elif r.get("kind") == "text":
            naming_u[rid] = naming_u.get(rid, 0) + row_usd_u(r)
    reserves = [r for r in rows if r.get("kind") == "reserve"]
    # The month dollars a draw reached when it was admitted, against today's cap ("Level at admit").
    month_cap_u = usd_u(caps.get("month_usd") or 0)
    reached, running = {}, {}
    for r in sorted((r for r in rows if counted(r)), key=lambda r: r.get("ts") or ""):
        mm = row_periods(r, tz)[1]
        running[mm] = running.get(mm, 0) + row_usd_u(r)
        if r.get("kind") == "reserve":
            reached[id(r)] = running[mm]
    recent = []
    for r in sorted(reserves, key=lambda r: r.get("ts") or "", reverse=True)[:RECENT]:
        rid = r.get("request")
        item = reqs.get(rid) or {}
        state = item.get("state")
        outcome = "kept" if (state == "kept" or rid in keeps) else ("failed" if state == "failed" else "not-kept")
        kept_ref = (item.get("kept") or {}).get("ref")
        thumb = thumb_of(kept_ref) if (kept_ref and thumb_of) else None
        if not thumb:
            thumb = next((c["file"] for c in item.get("candidates") or [] if c.get("file")), None)
        draw_u = usd_u(r.get("est_usd") or 0)
        more_u, name_u = extra_u.get(rid, 0), naming_u.get(rid, 0)
        recent.append({"id": rid, "at": _local(r.get("ts"), tz), "subject": item.get("text") or rid or "", "source": r.get("from") or "?",
                       "style": r.get("style") or "", "n": int(r.get("images") or 0), "usd": dollars(max(0, draw_u + more_u + name_u)),
                       "usd_draw": dollars(draw_u), "usd_retries": dollars(max(0, more_u)), "usd_naming": dollars(name_u),
                       "outcome": outcome, "kept_n": 1 if outcome == "kept" else None, "thumb": thumb,
                       "level": r.get("level") or "", "test": not counted(r),
                       "month_pct": budget._pct(reached[id(r)], month_cap_u) if (id(r) in reached and month_cap_u) else None})

    log = [_log_row(e, tz) for e in reversed(events) if e.get("kind") != "keep"][:LOG]
    last = max(reserves, key=lambda r: r.get("ts") or "", default=None)
    last_draw = {"at": _local(last.get("ts"), tz), "by": last.get("from") or "?"} if last else None
    prev = _day_back(today[:8] + "01", 1)[:7]
    cohort = roll["cohorts"].get(prev)
    last_month = {"name": budget.MONTHS[int(prev[5:]) - 1], "usd": cohort["usd"]} if cohort else None

    minutes = base["limits"]["burst"]["minutes"]
    week = [_day_back(today, i) for i in range(7)]
    per_day = {d: {"images": 0, "usd_u": 0, "times": [], "src": {}} for d in week}
    for r in rows:
        if not counted(r):
            continue
        d = row_periods(r, tz)[0]
        if d not in per_day:
            continue
        slot = per_day[d]
        imgs = int(r.get("images") or 0)
        slot["images"] += imgs
        slot["usd_u"] += row_usd_u(r)
        if r.get("kind") == "reserve" and imgs and as_time(r.get("ts")):
            slot["times"].append((as_time(r.get("ts")), imgs))
            slot["src"][r.get("from") or "?"] = slot["src"].get(r.get("from") or "?", 0) + imgs
    cap_of = {l["key"]: l["cap"] for l in limits}
    lh = {"burst.images": {"title": "Peak in %d min" % minutes, "rows": [
              {"label": _day_label(d), "used": _burst_peak(sorted(per_day[d]["times"]), minutes),
               "cap": cap_of.get("burst.images")} for d in week]},
          "day.images": {"title": "Last 7 days", "rows": [
              {"label": _day_label(d), "used": per_day[d]["images"], "cap": cap_of.get("day.images")} for d in week]},
          "day.usd": {"title": "Last 7 days", "rows": [
              {"label": _day_label(d), "used": dollars(per_day[d]["usd_u"]), "cap": cap_of.get("day.usd")} for d in week]}}
    months = [month] + [mm for mm in sorted(roll["cohorts"], reverse=True) if mm < month][:2]
    for key, field in (("month.images", "images"), ("month.usd", "usd")):
        lh[key] = {"title": "Months", "rows": [
            {"label": budget.MONTHS[int(mm[5:]) - 1] + (" so far" if mm == month else ""),
             "used": (roll["cohorts"].get(mm) or {}).get(field, 0), "cap": cap_of.get(key)} for mm in months]}
    for name in capped:
        lh["source:" + name] = {"title": "Last 7 days", "rows": [
            {"label": _day_label(d), "used": per_day[d]["src"].get(name, 0), "cap": capped[name]} for d in week]}

    measured = roll["price"]
    prices = []
    for model, sizes in sorted((base.get("price") or {}).get("models", {}).items()):
        for size, entry in sorted(sizes.items()):
            mine = measured if (measured and model == budget.IMAGE_MODEL and size == "1K") else None
            prices.append({"model": model, "size": size, "usd": entry.get("fallback_usd"),
                           "measured": mine["usd"] if mine else None})
    note = None
    if measured:
        note = "Measured $%.3f over %d images; the set price is $%.3f." % (
            measured["usd"], measured["images"], (block.get("price") or {}).get("image_usd") or 0)
    rules = {"warn_pct": base["warn_pct"], "confirm_pct": base["confirm_pct"], "per_request": base["per_request_images"],
             "notify": bool((base.get("notify") or {}).get("on", True)), "prices": prices, "measured_note": note}

    return {"month_name": calendar.month_name[int(month[5:])], "today_date": today, "test_today": test_today,
            "today": {"images": roll["today"]["images"], "usd": roll["today"]["usd"],
                      "yesterday_images": roll["yesterday"]["images"], "yesterday_usd": roll["yesterday"]["usd"]},
            "month": month_out, "history": history, "outcomes": outcomes, "sources": sources,
            "retries_usd": m["retries_naming_usd"], "totals": totals, "recent": recent, "log": log,
            "last_draw": last_draw, "last_month": last_month, "limit_history": lh, "rules": rules,
            "problems": roll["problems"]}


# --- `icons budget` and `icons spend` -------------------------------------------------------------------

def show_lines(block, roll, cfg, now_):
    """`icons budget` as text, in the layout of design section 10."""
    tz = budget.tz_name()
    if not block["switch"]["on"]:
        state = "PAUSED"
    elif block["state"] in ("blocked", "unreadable", "unpriced"):
        state = "STOPPED"
    else:
        state = "DRAWING ON"
    backend = "fake (test)" if block["backend"] == "fake" else "gemini (real)"
    n = block["request"]["n"]
    when = budget.fmt_local(now_, tz)
    lines = ["Icons budget        %s        %s        %s" % (state, backend, when), ""]
    lines.append("  %-17s%-9s%-9s%-9s%-21s%s" % ("Limit", "Used", "Cap", "Left", "After %d images" % n, "Level"))
    by_limit = {r["limit"]: r for r in block["reasons"]}
    di = block["caps"]
    price_u = usd_u(block["price"]["image_usd"])
    minutes = _burst_minutes()
    rows = [("Burst %d min" % minutes, "burst", block["used"]["burst_images"], di["burst_images"], block["left"]["burst_images"], False),
            ("Day images", "day.images", block["used"]["day_images"], di["day_images"], block["left"]["day_images"], False),
            ("Day dollars", "day.usd", block["used"]["day_usd"], di["day_usd"], block["left"]["day_usd"], True),
            ("Month images", "month.images", block["used"]["month_images"], di["month_images"], block["left"]["month_images"], False),
            ("Month dollars", "month.usd", block["used"]["month_usd"], di["month_usd"], block["left"]["month_usd"], True)]
    warn, confirm = _pcts()
    for label, key, used, cap, left, is_usd in rows:
        after = (usd_u(used) + n * price_u) if is_usd else used + n
        cap_u = usd_u(cap) if is_usd else cap
        pct = budget._pct(after, cap_u)
        level = "blocked" if (after > cap_u and key != "burst") else ("confirm" if pct >= confirm else ("warn" if pct >= warn else "ok"))
        shown_used, shown_cap, shown_left = (money(usd_u(used)), money(usd_u(cap)), money(usd_u(left))) if is_usd else \
            (str(used), str(cap), str(left))
        after_text = money(after) if is_usd else "%d of %d" % (after, cap)
        lines.append("  %-17s%-9s%-9s%-9s%-13s%-8s%s" % (label, shown_used, shown_cap, shown_left, after_text, "%d%%" % pct, level))
    lines.append("")
    src = roll["today"]["by_source"]
    if src:
        order = sorted(src.items(), key=lambda kv: -kv[1])
        lines.append("  %-17s%s   (a stop only for session)" % ("Today by source", "   ".join("%s %d" % kv for kv in order)))
    y = roll["yesterday"]
    lines.append("  %-17s%d images   %s" % ("Yesterday", y["images"], money(usd_u(y["usd"]))))
    m = roll["month"]
    kept = ("   %d kept   about %s per kept icon" % (m["kept"], money(usd_u(m["per_kept"])))) if m["kept"] else ""
    lines.append("  %-17s%d images   %s%s" % ("This month", m["images"], money(usd_u(m["usd"])), kept))
    lines.append("  %-17sabout %s by month end; the cap is %s" % ("Pace", money(usd_u(roll["pace"]["usd"])), money(usd_u(di["month_usd"]))))
    pr = roll["price"]
    price_line = "%s set" % ("$%.3f" % block["price"]["image_usd"])
    if pr:
        price_line += ", $%.3f measured over %d images" % (pr["usd"], pr["images"])
    lines.append("  %-17s%s (list price)" % ("Price", price_line))
    lines.append("  %-17s%s" % ("Google", _google_line(block, cfg)))
    return lines


def _burst_minutes():
    b, _ = budget.try_load()
    return b["limits"]["burst"]["minutes"] if b else 15


def _pcts():
    b, _ = budget.try_load()
    return (b["warn_pct"], b["confirm_pct"]) if b else (50, 70)


def _google_line(block, cfg):
    g = cfg.get("google") or {}
    if not block["google"]["isolated"]:
        return "no backstop yet: this key shares a project with Mealy; ceilings held at the defaults"
    verified = g.get("quota_verified_at")
    quota = "quota verified %s" % _short_date(verified) if verified else "quota not verified"
    text = "own project %s, %s" % (g.get("project") or "?", quota)
    last = None
    for row in budget._jsonl(budget.reconcile_path()):
        last = row
    if last:
        text += "; %s: ledger %s, Google %s %.2f, drift %d%%" % (
            budget.MONTHS[int(last["month"][5:]) - 1], money(usd_u(last["ledger_usd"])), last["currency"],
            last["amount"], last["drift_pct"])
    return text


def _short_date(iso):
    try:
        y, m, d = (int(x) for x in iso[:10].split("-"))
        return "%d %s" % (d, budget.MONTHS[m - 1])
    except (ValueError, AttributeError, IndexError):
        return str(iso)


def spend_table(by="source", day=None, month=None, now_=None):
    """Totals per source, day, style or request for a day or a month: {rows, total, ...} in dollars.

    A row's dollars are what its images were reserved at; retries and naming are one line of their own, so the
    rows add up to the month's images and the total adds the extras."""
    from . import drawing

    now_ = now_ or budget._now()
    tz = budget.tz_name()
    rows, _ = drawing.ledger()
    today, this_month = periods(now_, tz)
    month = month or (day[:7] if day else this_month)
    key_of = {"source": "from", "from": "from", "style": "style", "request": "request", "day": "day"}[by]
    out = {}
    extras_u = 0
    for r in rows:
        if not counted(r):
            continue
        d, m = row_periods(r, tz)
        if (day and d != day) or (not day and m != month):
            continue
        usd = row_usd_u(r)
        if r.get("kind") != "reserve":
            extras_u += usd
            continue
        k = {"day": d}.get(key_of) or r.get(key_of) or "?"
        t = out.setdefault(k, {"images": 0, "retries": 0, "text_calls": 0, "usd_u": 0, "kept": 0, "refused": 0})
        t["images"] += int(r.get("images") or 0)
        t["usd_u"] += usd_u(r.get("est_usd") or 0)
    for r in rows:
        if counted(r) and r.get("kind") == "settle" and key_of == "from" or False:
            pass
    for e in budget.read_events():
        k = e.get("from") if key_of == "from" else None
        if e.get("kind") == "keep" and e.get("cohort") == month and key_of == "from":
            out.setdefault(k or "?", {"images": 0, "retries": 0, "text_calls": 0, "usd_u": 0, "kept": 0, "refused": 0})["kept"] += 1
        if e.get("kind") == "refuse" and periods(e.get("ts"), tz)[1] == month and key_of == "from":
            out.setdefault(k or "?", {"images": 0, "retries": 0, "text_calls": 0, "usd_u": 0, "kept": 0, "refused": 0})["refused"] += 1
    total = {"images": sum(t["images"] for t in out.values()), "usd_u": sum(t["usd_u"] for t in out.values()) + extras_u,
             "kept": sum(t["kept"] for t in out.values()), "refused": sum(t["refused"] for t in out.values())}
    fakes = sum(int(r.get("images") or 0) for r in rows if r.get("backend") == "fake" and row_periods(r, tz)[1] == month)
    return {"month": month, "day": day, "by": by, "rows": out, "extras_u": extras_u, "total": total, "fakes": fakes}


def spend_lines(tbl):
    head = {"source": "Source", "from": "Source", "style": "Style", "request": "Request", "day": "Day"}[tbl["by"]]
    lines = ["%-14s%7s%10s%7s%11s%9s" % (head, "Images", "Dollars", "Kept", "Per kept", "Refused")]
    for k, t in sorted(tbl["rows"].items()):
        per = money(t["usd_u"] // t["kept"]) if t["kept"] else "-"
        lines.append("%-14s%7d%10s%7d%11s%9d" % (k, t["images"], money(t["usd_u"]), t["kept"], per, t["refused"]))
    lines.append("%-14s%7s%10s" % ("retries, naming", "", money(tbl["extras_u"])))
    tot = tbl["total"]
    per = money(tot["usd_u"] // tot["kept"]) if tot["kept"] else "-"
    lines.append("%-14s%7d%10s%7d%11s" % ("Total", tot["images"], money(tot["usd_u"]), tot["kept"], per))
    return lines


def log_lines(days=1, now_=None, limit=200):
    """`icons budget log`: the audit rows of the last `days`, newest first, one line each."""
    now_ = now_ or budget._now()
    tz = budget.tz_name()
    since = now_ - datetime.timedelta(days=days)
    rows = [e for e in budget.read_events() if (as_time(e.get("ts")) or now_) >= since]
    verbs = {"pause": "paused", "resume": "resumed", "refuse": "refused", "cross": "crossed", "change": "changed",
             "push": "push", "keep": "kept", "seeded": "seeded", "repair": "repaired", "trueup": "reconciled"}
    lines = []
    for e in reversed(rows[-limit:]):
        at = budget.fmt_local(as_time(e["ts"]), tz)
        kind = e.get("kind")
        who = e.get("by") or e.get("from") or "-"
        if kind == "pause":
            what = "%s%s" % (e.get("reason") or "", (", until %s" % budget.fmt_local(as_time(e["until"]), tz)) if e.get("until") else "")
        elif kind == "refuse":
            what = "%s images   %s   %s" % (e.get("n"), ", ".join(e.get("reasons") or []), e.get("code"))
        elif kind == "change":
            what = "%s %s -> %s" % (e.get("key"), e.get("old"), e.get("new"))
        elif kind == "push":
            what = ("push failed: " if not e.get("sent") else "push: ") + str(e.get("text"))
        else:
            what = " ".join("%s=%s" % (k, v) for k, v in e.items() if k not in ("ts", "kind", "by", "from"))
        lines.append("%-17s %-9s %-12s %s" % (at, verbs.get(kind, kind), who, what))
    return lines
