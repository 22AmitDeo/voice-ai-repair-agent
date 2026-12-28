from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from repair_agent import config
from repair_agent.bookings import Bookings
from repair_agent.decision import fill_from_waiting_list


def test_database_rejects_a_double_booking(ctx):
    with pytest.raises(psycopg.errors.UniqueViolation):
        ctx.bookings.db.execute(
            "INSERT INTO schedule (visit_date, slot, technician_id, waiting_id, status, reason)"
            " VALUES (%s, '09-11', 'T1', 'W01', 'confirmed', 'clash')", (config.tomorrow(),))


def test_two_processes_racing_for_the_last_place(ctx, monkeypatch):
    """Both see the same free technician. Only the constraint can stop the second one."""
    monkeypatch.setattr(Bookings, "free_technicians", lambda self, slot: ["T3"])
    with ThreadPoolExecutor(2) as pool:
        won = list(pool.map(lambda w: Bookings().book_waiting(w, "11-13", "race"), ["W01", "W03"]))
    assert sorted(won) == [False, True]


def test_moving_to_a_full_slot_keeps_the_old_one(ctx):
    assert ctx.bookings.move("V05", "14-16", "full") is False
    slot = ctx.bookings.db.execute("SELECT slot FROM schedule WHERE visit_id = 'V05'").fetchone()["slot"]
    assert slot == "11-13"


def test_cancelled_slot_goes_to_the_waiting_list(ctx, call):
    call("V06", ["2"])  # frees 14-16, the only time W04 is home
    results = {r["id"]: r for r in fill_from_waiting_list(ctx.bookings, ctx.records)}
    assert results["W04"]["slot"] == "14-16"
    assert results["W02"]["priority"] == "1-urgent"
    assert all(r["reason"] and "\n" not in r["reason"] for r in results.values())


def test_waiting_customer_stays_when_nothing_fits(ctx):
    fill_from_waiting_list(ctx.bookings, ctx.records)
    assert [w["id"] for w in ctx.bookings.waiting()] == ["W04"]
