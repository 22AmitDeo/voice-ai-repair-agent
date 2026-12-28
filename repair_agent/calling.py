"""Calling agent: plays the menu and records what came back."""

from langgraph.runtime import Runtime

from .rules import wants_no_calls
from .state import CallContext, CallState, agent, customer

MAX_ATTEMPTS = {"no_answer": 2, "wrong_key": 3}
MENU = "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
KEYS = {"1": "confirm", "2": "cancel", "3": "reschedule"}
REPLIES = {
    "confirm": "Thank you, your visit is confirmed. I just need a few details for the technician.",
    "cancel": "Your visit is cancelled. Thank you for telling us.",
    "reschedule": "No problem, let us find another time. I need a few details first.",
    "wrong_key": "Sorry, that is not one of the options.",
    "do_not_call": "Understood. We will not call you again. Sorry for the trouble.",
    "no_answer": None,
}


def calling_agent(state: CallState, runtime: Runtime[CallContext]) -> dict:
    ctx, visit = runtime.context, state["visit"]
    attempt = state.get("attempts", 0) + 1
    prompt = MENU if attempt > 1 else f"Hello {visit['customer']}, this is the repair service. {MENU}"

    ctx.line.say(prompt)
    raw = ctx.line.menu()
    if raw is None:
        outcome = "no_answer"
    elif wants_no_calls(raw):
        outcome = "do_not_call"
    else:
        outcome = KEYS.get(raw.strip(), "wrong_key")

    ctx.bookings.save_response(state["call_id"], visit["id"], attempt, raw, outcome)
    turns = [agent(prompt), customer(raw)]
    if message := REPLIES[outcome]:
        ctx.line.say(message)
        turns.append(agent(message))
    return {"attempts": attempt, "outcome": outcome, "transcript": turns}


def after_calling(state: CallState) -> str:
    outcome = state["outcome"]
    if outcome in ("confirm", "reschedule"):
        return "detail_agent"
    if state["attempts"] < MAX_ATTEMPTS.get(outcome, 0):
        return "calling_agent"
    return "decision_agent"
