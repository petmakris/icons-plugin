"""The worker's `status` and `stats` items are what the Budget tab reads, and every budget change reaches them
(design 7.1, 12, 15, ruling R14). The page side of the same shape: `contract/samples/worker-*.json`, rendered by
`icons_page.test.mjs`."""
import json
import os

import pytest

pytest.importorskip("numpy")
pytest.importorskip("PIL.Image")

from skills.icons import cli, common, worker  # noqa: E402
from skills.icons.library import Library  # noqa: E402
from skills.icons.tests.budget_kit import pin_now, put_rows, reserve_row  # noqa: E402
from skills.icons.tests.kit import add_styles, fake_image, fake_text, git_init, run  # noqa: E402

SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "contract", "samples")


@pytest.fixture(autouse=True)
def paid(env, monkeypatch):
    monkeypatch.setenv("ICONS_DRAW", "gemini")


def make(env):
    add_styles(env["lib"])
    if not os.path.isdir(os.path.join(env["lib"], ".git")):
        git_init(env["tmp"] / "library")
    return worker.Worker(Library(env["lib"]), image=fake_image(), text=fake_text(), key="test-key")


def switch_on(env):
    return env["daemon"].get("status")["budget"]["switch"]["on"]


def test_guard_a_resume_at_a_terminal_reaches_the_status_while_the_worker_runs(env, monkeypatch):
    w = make(env)
    monkeypatch.setattr(worker, "alive", lambda: 4242)
    monkeypatch.setattr(common, "has_tty", lambda: True)
    monkeypatch.setattr(cli, "_ask", lambda prompt: True)            # the person says y
    w.write_status()
    assert run(["budget", "pause", "final live check"])[0] == 0
    w.control_pass()                       # what the worker's control thread does when an ans- item changes
    assert switch_on(env) is False
    assert run(["budget", "resume"])[0] == 0
    w.control_pass()
    assert switch_on(env) is True


def test_a_terminal_change_with_no_worker_running_writes_the_status_itself(env, monkeypatch):
    make(env)
    monkeypatch.setattr(worker, "alive", lambda: None)
    monkeypatch.setattr(common, "has_tty", lambda: True)
    assert run(["budget", "pause", "final live check"])[0] == 0
    status = env["daemon"].get("status")
    assert status["worker"] is False and status["budget"]["switch"]["on"] is False
    assert run(["budget", "set", "day.images", "30"])[0] == 0
    assert [l["cap"] for l in env["daemon"].get("status")["budget"]["limits"] if l["key"] == "day.images"] == [30]


def test_the_worker_writes_a_stats_item_beside_the_status_and_no_stats_inside_it(env):
    w = make(env)
    status = w.write_status()
    assert "stats" not in status and env["daemon"].get("stats")["today_date"]
    sample = json.load(open(os.path.join(SAMPLES, "worker-stats.json")))
    assert set(env["daemon"].get("stats")) == set(sample)


def test_each_limit_row_carries_the_level_the_decision_gives_so_the_page_works_out_none(env, monkeypatch):
    pin_now(monkeypatch, "2026-12-17T12:52:00Z")
    put_rows(env, [reserve_row("r-%04x" % i, "2026-12-17T0%d:00:00Z" % i, 4) for i in range(1, 6)])   # 20 of 40 today
    w = make(env)
    block = w.write_status()["budget"]
    rows = {l["key"]: l for l in block["limits"]}
    assert [l["key"] for l in block["limits"]] == ["burst.images", "day.images", "day.usd", "month.images", "month.usd",
                                                   "source:session"]
    day = rows["day.images"]
    assert (day["used"], day["cap"], day["after"], day["pct"], day["pct_after"], day["left"]) == (20, 40, 24, 50, 60, 20)
    assert day["level"] == "warn" and block["state"] == "warn" == rows["day.usd"]["level"]
    assert rows["burst.images"]["rolling"] == "15 min" and rows["month.usd"]["resets"] == block["resets"]["month"]
    assert rows["day.usd"]["unit"] == "usd" and rows["day.usd"]["used"] == 1.38
    assert {r["limit"] for r in block["reasons"]} <= {k.replace(".images", "") if k == "burst.images" else k
                                                      for k, l in rows.items() if l["level"] == block["state"]}
