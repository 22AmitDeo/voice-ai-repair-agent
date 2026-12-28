"""MongoDB: transcripts, extracted JSON and decision logs."""

from datetime import datetime, timezone

from pymongo import MongoClient

from . import config


class Records:
    def __init__(self, url: str = config.MONGO_URL, name: str = config.MONGO_DB):
        self.db = MongoClient(url, serverSelectionTimeoutMS=5000)[name]

    def reset(self) -> None:
        for name in ("transcripts", "extractions", "decisions"):
            self.db[name].delete_many({})
        self.db.decisions.create_index([("route", 1), ("status", 1), ("priority", 1)])

    def save_transcript(self, call_id: str, visit: dict, turns: list[dict]) -> None:
        self.db.transcripts.insert_one({
            "call_id": call_id, "visit_id": visit["id"], "customer": visit["customer"],
            "turns": turns, "created_at": datetime.now(timezone.utc)})

    def save_extraction(self, call_id: str, visit_id: str, reply: str, extracted: dict) -> None:
        self.db.extractions.insert_one({
            "call_id": call_id, "visit_id": visit_id, "reply": reply, "extracted": extracted,
            "created_at": datetime.now(timezone.utc)})

    def save_decision(self, case_id: str, customer: str, decision: dict, **extra) -> None:
        """case_id is a visit or waiting-list id. Human cases stay open until someone closes them."""
        self.db.decisions.insert_one({
            "case_id": case_id, "customer": customer, **decision, **extra,
            "status": "open" if decision["route"] == "human" else "closed",
            "created_at": datetime.now(timezone.utc)})

    def human_cases(self) -> list[dict]:
        """Same query as db/human_cases.js."""
        return list(self.db.decisions.find({"route": "human", "status": "open"}, {"_id": 0})
                    .sort([("priority", 1), ("created_at", 1)]))
