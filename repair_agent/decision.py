"""Decision agent: decides each visit, then fills free slots from the waiting list.

The decisions are plain rules, not a model. Each one can be read, tested and explained
to a customer, and the same call always gives the same schedule.
"""

from langgraph.runtime import Runtime
from langsmith import traceable

from .bookings import Bookings
from .detail import SAFETY
from .models import SPOKEN, Decision
from .records import Records
from .rules import is_urgent
from .state import CallContext, CallState, agent


def decide(state: CallState) -> Decision:
    outcome, stop = state["outcome"], state.get("stop")
    details, booked = state.get("details", {}), state["visit"]["slot"]
    confirmed = outcome == "confirm" and not state.get("not_home")

    def human(action, reason, **kw):
        return Decision(action=action, route="human", reason=reason, **kw)

    if stop == "urgent":
        return human("hold", f"Safety risk reported ({details['problem']}), needs a person now.", priority="1-urgent")
    if outcome == "do_not_call" or stop == "do_not_call":
        if confirmed:
            return human("confirm", "Visit was confirmed, then the customer asked for no more calls. Do not phone.")
        return human("hold", "Customer asked for no more calls before confirming. Do not phone, review the visit.")
    if outcome == "cancel" or stop == "cancel":
        return Decision(action="release", route="auto", reason="Customer cancelled, so the slot is free.")
    if outcome == "no_answer":
        return human("hold", f"No answer after {state['attempts']} attempts, so nobody is known to be home.")
    if outcome == "wrong_key":
        return human("hold", f"No valid key after {state['attempts']} attempts, so the choice is unknown.")
    if stop == "other_day":
        return human("release", "Customer wants another day, which needs a new booking.")
    if stop == "model_error":
        return human("hold", "The reply could not be processed, so a person should check it.")
    if state.get("not_home") and not details.get("slot"):
        return human("release", "Confirmed, then said nobody will be home and gave no other time.")

    slot = details.get("slot") or (booked if confirmed else None)
    if slot is None:
        return human("hold", "Preferred time is still unclear after asking twice.")
    action = "confirm" if slot == booked else "move"
    reason = (f"Customer confirmed {SPOKEN[slot]}." if action == "confirm"
              else f"Customer chose {SPOKEN[slot]} and a technician is free.")
    if state.get("unanswered"):
        return human(action, f"{reason} Asked \"{state['unanswered'][0]}\", which is not in our FAQ.", slot=slot)
    missing = [f for f in ("problem", "landmark") if not details.get(f)]
    if missing:
        return human(action, f"{reason} Still missing: {' and '.join(missing)}.", slot=slot)
    return Decision(action=action, route="auto", slot=slot, reason=reason)


def _closing(state: CallState, decision: Decision) -> str | None:
    if state["outcome"] in ("no_answer", "cancel", "do_not_call"):
        return None  # the calling agent already closed the call
    stop = state.get("stop")
    if stop == "urgent":
        return SAFETY
    if stop == "do_not_call":
        return "Understood. We will not call you again."
    if stop == "cancel":
        return "Your visit is cancelled. Thank you for telling us."
    if decision.action in ("confirm", "move"):
        extra = " A colleague will follow up on the rest." if decision.route == "human" else ""
        return f"All set. A technician will visit tomorrow, {SPOKEN[decision.slot]}.{extra}"
    if decision.action == "release":
        return "I have released tomorrow's slot. A colleague will contact you to arrange a new visit."
    return "I will ask a colleague to contact you and settle this."


def decision_agent(state: CallState, runtime: Runtime[CallContext]) -> dict:
    ctx, visit = runtime.context, state["visit"]
    details = state.get("details", {})
    decision = decide(state)

    if decision.action == "move" and not ctx.bookings.move(visit["id"], decision.slot, decision.reason):
        decision = Decision(action="hold", route="human",
                            reason=f"{SPOKEN[decision.slot]} was taken while we were on the call.")
    if decision.action == "confirm":
        ctx.bookings.set_schedule_status(visit["id"], "confirmed", decision.reason)
    elif decision.action == "hold":
        ctx.bookings.set_schedule_status(visit["id"], "held", decision.reason)
    elif decision.action == "release":
        ctx.bookings.release(visit["id"])

    status = {"confirm": "confirmed", "move": "rescheduled", "hold": "needs_human",
              "release": "needs_human" if decision.route == "human" else "cancelled"}[decision.action]
    ctx.bookings.set_visit_status(visit["id"], status)
    ctx.bookings.save_details(visit, details.get("problem"), details.get("landmark"))
    if "do_not_call" in (state["outcome"], state.get("stop")):
        ctx.bookings.set_do_not_call(visit["customer_id"])

    turns = []
    if closing := _closing(state, decision):
        ctx.line.say(closing)
        turns.append(agent(closing))
    ctx.records.save_transcript(state["call_id"], visit, state["transcript"] + turns)
    if decision.route == "auto":
        ctx.records.save_decision(visit["id"], visit["customer"], decision.model_dump(), call_id=state["call_id"])
    return {"decision": decision.model_dump(), "transcript": turns}


def human_handoff(state: CallState, runtime: Runtime[CallContext]) -> dict:
    """Open a case with everything the person needs, so the customer is not asked twice."""
    visit = state["visit"]
    runtime.context.records.save_decision(
        visit["id"], visit["customer"], state["decision"], call_id=state["call_id"],
        details=state.get("details", {}), unanswered=state.get("unanswered", []))
    return {}


def after_decision(state: CallState) -> str:
    return "human_handoff" if state["decision"]["route"] == "human" else "__end__"


@traceable(name="fill_from_waiting_list", run_type="chain",
           process_inputs=lambda _: {}, process_outputs=lambda out: {"results": out})
def fill_from_waiting_list(bookings: Bookings, records: Records) -> list[dict]:
    """Runs after every call, so booked customers get first pick of the freed slots."""
    results = []
    for entry in bookings.waiting():
        if is_urgent(entry["problem"]):
            decision = Decision(action="hold", route="human", priority="1-urgent",
                                reason=f"Safety risk reported ({entry['problem']}), needs a person now.")
            bookings.set_waiting_status(entry["id"], "needs_human")
        else:
            for slot in entry["available_slots"]:
                reason = f"Longest-waiting customer who is home {SPOKEN[slot]}, a free slot."
                if bookings.book_waiting(entry["id"], slot, reason):
                    decision = Decision(action="confirm", route="auto", slot=slot, reason=reason)
                    bookings.set_waiting_status(entry["id"], "scheduled")
                    break
            else:
                wanted = " or ".join(SPOKEN[s] for s in entry["available_slots"])
                decision = Decision(action="hold", route="auto",
                                    reason=f"Only home {wanted}, which is full, so stays on the waiting list.")
        records.save_decision(entry["id"], entry["customer"], decision.model_dump())
        results.append({"id": entry["id"], "customer": entry["customer"], **decision.model_dump()})
    return results
