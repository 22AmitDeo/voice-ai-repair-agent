"""State passed between the agents, and the services they use."""

from dataclasses import dataclass
from operator import add
from typing import Annotated, TypedDict

from langchain_core.runnables import Runnable

from .bookings import Bookings
from .line import Line
from .rag import KnowledgeBase
from .records import Records


class CallState(TypedDict, total=False):
    call_id: str
    visit: dict                 # id, customer_id, customer, appliance, slot
    transcript: Annotated[list[dict], add]

    # calling agent
    attempts: int
    outcome: str                # confirm, cancel, reschedule, wrong_key, no_answer, do_not_call

    # detail agent
    details: dict               # problem, landmark, slot
    asked: dict                 # how many times each detail was asked for
    slot_prompt: str | None     # follow-up when the last slot answer was full or vague
    proposed_slot: str | None   # the slot a plain "yes" would agree to
    not_home: bool              # took back a confirmation
    stop: str | None            # why the conversation ended early
    question: str | None        # waiting for the knowledge base
    unanswered: list[str]       # questions the knowledge base could not answer

    # decision agent
    decision: dict


@dataclass
class CallContext:
    """Per-run services. Kept out of the state so the state stays serialisable."""

    line: Line
    bookings: Bookings
    records: Records
    knowledge: KnowledgeBase
    extractor: Runnable


def agent(text: str) -> dict:
    return {"speaker": "agent", "text": text}


def customer(text: str | None) -> dict:
    return {"speaker": "customer", "text": text}
