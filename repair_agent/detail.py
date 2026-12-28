"""Detail agent: collects the problem, landmark and slot, one question at a time."""

import logging

from langgraph.runtime import Runtime

from .models import SPOKEN
from .rules import is_urgent, wants_no_calls
from .state import CallContext, CallState, agent, customer

log = logging.getLogger(__name__)
MAX_ASKS = 2
MAX_QUESTIONS = 3
FIELDS = ("problem", "landmark", "slot")
SAFETY = ("Please switch the appliance off at the mains and do not use it. "
          "I am passing this to a colleague right now, who will contact you.")


def next_field(state: CallState) -> str | None:
    if state.get("not_home") and not state["details"].get("slot"):
        return "slot"  # no point asking about the fault until there is a visit
    return next((f for f in FIELDS if not state["details"].get(f)), None)


def _prompt(field: str, state: CallState) -> str:
    visit = state["visit"]
    if field == "problem":
        return f"What is wrong with your {visit['appliance']}?"
    if field == "landmark":
        return "What is a landmark near your address?"
    if state.get("slot_prompt"):
        return state["slot_prompt"]
    if state["outcome"] == "confirm":
        return f"Your visit is booked for {SPOKEN[visit['slot']]}. Does that still suit you?"
    return "What time tomorrow would you prefer?"


def _options(slots: list[str]) -> str:
    *first, last = [SPOKEN[s] for s in slots]
    return f"{', '.join(first)} or {last}" if first else last


def _settle_slot(state: CallState, reply, open_slots: list[str]) -> dict:
    """Agree a slot, or prepare the follow-up question."""
    booked, proposed = state["visit"]["slot"], state.get("proposed_slot")
    wanted = reply.preferred_slots or ([proposed] if reply.accepts_proposed_slot and proposed else [])
    if not wanted:
        return {}

    # The customer's own slot counts as available, unless they said they will be away.
    available = [s for s in SPOKEN if (not state.get("not_home") if s == booked else s in open_slots)]
    matching = [s for s in wanted if s in available]
    if len(wanted) == 1 and matching:
        return {"slot": matching[0]}

    offer = matching or available
    apology = "" if matching else f"Sorry, {_options(wanted)} is full tomorrow. "
    if not offer:
        return {"slot_prompt": f"{apology}Nothing else is free. Shall a colleague call you?", "proposed_slot": None}
    if len(offer) == 1:
        return {"slot_prompt": f"{apology}I have {_options(offer)} free. Shall I book that?", "proposed_slot": offer[0]}
    return {"slot_prompt": f"{apology}I can offer {_options(offer)}. Which one suits you?", "proposed_slot": None}


def detail_agent(state: CallState, runtime: Runtime[CallContext]) -> dict:
    ctx, visit = runtime.context, state["visit"]
    state = {**state, "details": dict(state.get("details", {}))}
    if "proposed_slot" not in state:
        state["proposed_slot"] = visit["slot"] if state["outcome"] == "confirm" else None
    asked = dict(state.get("asked", {}))
    field = next_field(state)
    asked[field] = asked.get(field, 0) + 1

    prompt = _prompt(field, state)
    ctx.line.say(prompt)
    text = ctx.line.listen()
    update = {"details": state["details"], "asked": asked, "question": None,
              "proposed_slot": state["proposed_slot"], "transcript": [agent(prompt), customer(text)]}
    if text is None:
        return update

    # Safety and consent come first and never wait for the model.
    details = update["details"]
    if is_urgent(text):
        update["stop"] = "urgent"
        details["problem"] = details.get("problem") or text
    elif wants_no_calls(text):
        update["stop"] = "do_not_call"
    try:
        reply = ctx.extractor.invoke({
            "appliance": visit["appliance"], "proposed_slot": state["proposed_slot"] or "none",
            "asked_for": field, "reply": text})
        if reply is None:
            raise ValueError("the model returned no structured output")
    except Exception as error:  # any provider or parsing failure ends with a person, not a dropped call
        log.warning("Could not read the reply for %s: %s", visit["id"], error)
        update.setdefault("stop", "model_error")
        return update

    ctx.records.save_extraction(state["call_id"], visit["id"], text, reply.model_dump())
    details["problem"] = details.get("problem") or reply.appliance_problem
    details["landmark"] = details.get("landmark") or reply.landmark
    if update.get("stop") is None:
        if reply.urgent:
            update["stop"] = "urgent"
            details["problem"] = details["problem"] or text
        elif reply.intent in ("do_not_call", "cancel"):
            update["stop"] = reply.intent
        elif reply.other_day:
            update["stop"] = "other_day"
    if update.get("stop"):
        return update

    if reply.intent == "not_home":
        update["not_home"] = state["not_home"] = True
        details["slot"] = None
        update["proposed_slot"] = state["proposed_slot"] = None
        update["slot_prompt"] = "Thanks for telling me. Is there another time tomorrow that suits you?"
    settled = _settle_slot(state, reply, ctx.bookings.open_slots())
    if "slot" in settled:
        details["slot"] = settled.pop("slot")
    update.update(settled)
    update["question"] = reply.question
    if reply.intent == "question" and asked.get("questions", 0) < MAX_QUESTIONS:
        asked["questions"] = asked.get("questions", 0) + 1
        asked[field] -= 1  # asking something is not a failed answer
    return update


def faq(state: CallState, runtime: Runtime[CallContext]) -> dict:
    """Answer from the knowledge base, or say we do not know and leave it for a human."""
    question = state["question"]
    try:
        result = runtime.context.knowledge.answer(question)
        text = result.answer if result.answerable else None
    except Exception as error:
        log.warning("Could not answer a question for %s: %s", state["visit"]["id"], error)
        text = None
    spoken = text or "I do not have that information. I will ask a colleague to get back to you on it."
    runtime.context.line.say(spoken)
    update = {"question": None, "transcript": [agent(spoken)]}
    if text is None:
        update["unanswered"] = state.get("unanswered", []) + [question]
    return update


def after_detail(state: CallState) -> str:
    if state.get("stop"):
        return "decision_agent"
    if state.get("question"):
        return "faq"
    field = next_field(state)
    limit = 1 if state.get("not_home") and field == "slot" and state["asked"].get("slot") else MAX_ASKS
    if field is None or state["asked"].get(field, 0) >= limit:
        return "decision_agent"
    return "detail_agent"
