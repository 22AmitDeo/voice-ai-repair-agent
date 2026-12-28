"""PostgreSQL: bookings, call responses and the schedule."""

import json

import psycopg
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row

from . import config
from .models import SLOTS


class Bookings:
    def __init__(self, url: str = config.POSTGRES_URL):
        self.db = psycopg.connect(url, autocommit=True, row_factory=dict_row, connect_timeout=5)

    def reset(self) -> None:
        """Recreate the tables and load the mock data for tomorrow."""
        seed = json.loads((config.ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
        day = config.tomorrow()
        with self.db.transaction():
            self.db.execute((config.ROOT / "db" / "schema.sql").read_text(encoding="utf-8"))
            for t in seed["technicians"]:
                self.db.execute("INSERT INTO technicians VALUES (%s, %s)", (t["id"], t["name"]))
            for n, row in enumerate(seed["visits"] + seed["waiting_list"], start=1):
                row["customer_id"] = f"C{n:02d}"
                self.db.execute(
                    "INSERT INTO customers (id, name, phone) VALUES (%s, %s, %s)",
                    (row["customer_id"], row["customer"], f"+91-00000-{n:05d}"))  # not dialable
            for v in seed["visits"]:
                self.db.execute(
                    "INSERT INTO visits (id, customer_id, visit_date, appliance) VALUES (%s, %s, %s, %s)",
                    (v["id"], v["customer_id"], day, v["appliance"]))
                self.db.execute(
                    "INSERT INTO schedule (visit_date, slot, technician_id, visit_id, status, reason)"
                    " VALUES (%s, %s, %s, %s, 'held', 'Booked, not confirmed yet')",
                    (day, v["slot"], v["technician"], v["id"]))
            for n, w in enumerate(seed["waiting_list"]):
                self.db.execute(
                    "INSERT INTO waiting_list (id, customer_id, appliance, problem, available_slots, added_at)"
                    " VALUES (%s, %s, %s, %s, %s, now() - interval '1 day' + %s * interval '1 hour')",
                    (w["id"], w["customer_id"], w["appliance"], w["problem"], w["available_slots"], n))

    # --- calls ---

    def visits_to_call(self) -> list[dict]:
        return self.db.execute(
            """SELECT v.id, v.customer_id, c.name AS customer, v.appliance, s.slot
               FROM visits v JOIN customers c ON c.id = v.customer_id JOIN schedule s ON s.visit_id = v.id
               WHERE v.visit_date = %s AND v.status = 'booked' AND NOT c.do_not_call
               ORDER BY v.id""", (config.tomorrow(),)).fetchall()

    def save_response(self, call_id: str, visit_id: str, attempt: int, raw_input: str | None, outcome: str) -> None:
        self.db.execute(
            "INSERT INTO call_responses (call_id, visit_id, attempt, raw_input, outcome) VALUES (%s, %s, %s, %s, %s)",
            (call_id, visit_id, attempt, raw_input, outcome))

    def set_do_not_call(self, customer_id: str) -> None:
        self.db.execute("UPDATE customers SET do_not_call = TRUE WHERE id = %s", (customer_id,))

    def save_details(self, visit: dict, problem: str | None, landmark: str | None) -> None:
        with self.db.transaction():
            self.db.execute("UPDATE visits SET problem = COALESCE(%s, problem) WHERE id = %s", (problem, visit["id"]))
            self.db.execute("UPDATE customers SET landmark = COALESCE(%s, landmark) WHERE id = %s",
                            (landmark, visit["customer_id"]))

    def set_visit_status(self, visit_id: str, status: str) -> None:
        self.db.execute("UPDATE visits SET status = %s WHERE id = %s", (status, visit_id))

    # --- schedule ---

    def free_technicians(self, slot: str) -> list[str]:
        rows = self.db.execute(
            """SELECT t.id FROM technicians t
               WHERE NOT EXISTS (SELECT 1 FROM schedule s
                                 WHERE s.technician_id = t.id AND s.visit_date = %s AND s.slot = %s)
               ORDER BY t.id""", (config.tomorrow(), slot)).fetchall()
        return [r["id"] for r in rows]

    def open_slots(self) -> list[str]:
        return [s for s in SLOTS if self.free_technicians(s)]

    def set_schedule_status(self, visit_id: str, status: str, reason: str) -> None:
        self.db.execute("UPDATE schedule SET status = %s, reason = %s WHERE visit_id = %s", (status, reason, visit_id))

    def release(self, visit_id: str) -> None:
        self.db.execute("DELETE FROM schedule WHERE visit_id = %s", (visit_id,))

    def move(self, visit_id: str, slot: str, reason: str) -> bool:
        """Move a visit to a free technician in another slot. False if the slot is full."""
        return self._claim(
            slot,
            "UPDATE schedule SET slot = %(slot)s, technician_id = %(tech)s, status = 'confirmed', reason = %(reason)s"
            " WHERE visit_id = %(id)s",
            {"id": visit_id, "reason": reason})

    def book_waiting(self, waiting_id: str, slot: str, reason: str) -> bool:
        return self._claim(
            slot,
            "INSERT INTO schedule (visit_date, slot, technician_id, waiting_id, status, reason)"
            " VALUES (%(day)s, %(slot)s, %(tech)s, %(id)s, 'confirmed', %(reason)s)",
            {"id": waiting_id, "reason": reason, "day": config.tomorrow()})

    def _claim(self, slot: str, sql: str, params: dict) -> bool:
        """Try each free technician. The UNIQUE constraint, not this check, prevents double booking:
        if another process takes the slot first, we get UniqueViolation and try the next one."""
        for tech in self.free_technicians(slot):
            try:
                with self.db.transaction():
                    return self.db.execute(sql, {**params, "slot": slot, "tech": tech}).rowcount == 1
            except UniqueViolation:
                continue
        return False

    def waiting(self) -> list[dict]:
        return self.db.execute(
            """SELECT w.*, c.name AS customer, c.do_not_call FROM waiting_list w JOIN customers c ON c.id = w.customer_id
               WHERE w.status = 'waiting' ORDER BY w.added_at""").fetchall()

    def set_waiting_status(self, waiting_id: str, status: str) -> None:
        self.db.execute("UPDATE waiting_list SET status = %s WHERE id = %s", (status, waiting_id))

    def schedule(self) -> list[dict]:
        sql = (config.ROOT / "db" / "schedule_by_technician.sql").read_text(encoding="utf-8")
        return self.db.execute(sql).fetchall()
