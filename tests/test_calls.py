"""The eight cases from the brief, plus the variations most likely to go wrong."""

import pytest
from langchain_core.runnables import RunnableLambda

from repair_agent.__main__ import load_scenarios


def row(ctx, visit_id):
    return ctx.bookings.db.execute("SELECT * FROM schedule WHERE visit_id = %s", (visit_id,)).fetchone()


def responses(ctx, visit_id):
    rows = ctx.bookings.db.execute(
        "SELECT raw_input, outcome FROM call_responses WHERE visit_id = %s ORDER BY attempt", (visit_id,))
    return [(r["raw_input"], r["outcome"]) for r in rows]


@pytest.fixture
def scenario(call):
    return lambda visit_id: call(visit_id, **{k: load_scenarios()[visit_id][k] for k in ("menu", "replies")})


def test_case_1_wrong_key_is_saved_and_asked_again(ctx, scenario):
    result = scenario("V01")
    assert responses(ctx, "V01") == [("7", "wrong_key"), ("1", "confirm")]
    assert result["decision"]["action"] == "confirm" and result["decision"]["route"] == "auto"


def test_case_1_only_wrong_keys_goes_to_human(ctx, call):
    result = call("V01", ["7", "7", "9"])
    assert len(responses(ctx, "V01")) == 3
    assert result["decision"]["route"] == "human"


def test_case_2_no_answer_is_saved_and_slot_is_held(ctx, scenario):
    result = scenario("V02")
    assert responses(ctx, "V02") == [(None, "no_answer")] * 2
    assert result["decision"]["route"] == "human"
    assert row(ctx, "V02")["status"] == "held"


def test_case_3_not_home_releases_the_slot(ctx, scenario):
    result = scenario("V03")
    assert (result["decision"]["action"], result["decision"]["route"]) == ("release", "human")
    assert row(ctx, "V03") is None


def test_case_3_not_home_but_offers_another_time(ctx, call):
    result = call("V03", ["1"], ["Actually, I will not be home", "4 to 6 pm", "Plate does not turn", "Near the temple"])
    assert (result["decision"]["action"], result["decision"]["slot"]) == ("move", "16-18")


def test_case_4_vague_time_goes_to_human(ctx, scenario):
    result = scenario("V04")
    assert (result["decision"]["action"], result["decision"]["route"]) == ("hold", "human")


def test_case_4_vague_time_then_yes_to_the_offer(ctx, call):
    result = call("V04", ["3"], ["Not cooling", "Near the park", "Come sometime after lunch, maybe", "Yes"])
    assert (result["decision"]["action"], result["decision"]["slot"]) == ("move", "16-18")


def test_case_5_full_slot_gets_an_alternative(ctx, scenario):
    result = scenario("V05")
    assert any("2 to 4 pm is full" in t["text"] for t in result["transcript"] if t["speaker"] == "agent")
    assert row(ctx, "V05")["slot"] == "16-18"


@pytest.mark.parametrize("reply", ["There is a burning smell", "मशीन से जलने की बदबू आ रही है", "dhua nikal raha hai"])
def test_case_6_danger_is_urgent_and_ends_the_questions(ctx, call, reply):
    result = call("V06", ["1"], [reply, "should never be reached"])
    assert result["decision"]["priority"] == "1-urgent" and result["decision"]["route"] == "human"
    assert "switch the appliance off" in result["transcript"][-1]["text"]
    assert result["asked"] == {"problem": 1}


def test_case_7_unknown_price_is_admitted_and_visit_kept(ctx, scenario):
    result = scenario("V07")
    assert result["unanswered"] == ["How much will the repair cost?"]
    assert (result["decision"]["action"], result["decision"]["route"]) == ("confirm", "human")
    assert any("do not have that information" in t["text"] for t in result["transcript"] if t["speaker"] == "agent")


def test_case_8_do_not_call_stops_future_calls(ctx, scenario):
    scenario("V08")
    ctx.bookings.set_visit_status("V08", "booked")  # even if the visit is queued again
    assert "V08" not in [v["id"] for v in ctx.bookings.visits_to_call()]


def test_case_8_said_during_details(ctx, call):
    result = call("V08", ["1"], ["Don't call me again"])
    assert (result["decision"]["action"], result["decision"]["route"]) == ("confirm", "human")
    assert ctx.bookings.db.execute("SELECT do_not_call FROM customers WHERE name = 'Suresh Rao'").fetchone()["do_not_call"]


def test_hindi_reply_fills_every_detail(ctx, scenario):
    result = scenario("V10")
    assert result["details"]["slot"] == "11-13"
    assert "ठंडा नहीं" in result["details"]["problem"] and "एसबीआई" in result["details"]["landmark"]


def test_silence_after_confirming_keeps_the_visit_but_flags_it(call):
    decision = call("V01", ["1"])["decision"]
    assert (decision["action"], decision["route"]) == ("confirm", "human")
    assert "problem" in decision["reason"]


def test_endless_questions_do_not_loop_forever(call):
    result = call("V01", ["1"], ["How much will the repair cost?"] * 30)
    assert result["decision"]["route"] == "human"


def test_model_failure_goes_to_human_and_burning_smell_still_counts(ctx, call):
    working = ctx.extractor

    def down(_):
        raise TimeoutError("model down")

    ctx.extractor = RunnableLambda(down)
    try:
        assert "could not be processed" in call("V01", ["1"], ["Not draining"])["decision"]["reason"]
        assert call("V06", ["1"], ["burning smell"])["decision"]["priority"] == "1-urgent"
    finally:
        ctx.extractor = working


def test_handoff_and_transcript_are_in_mongo(ctx, scenario):
    result = scenario("V07")
    [case] = ctx.records.human_cases()
    assert case["case_id"] == "V07" and case["details"]["landmark"] == "Next to HDFC Bank"
    assert ctx.records.db.transcripts.find_one({"call_id": result["call_id"]})["turns"] == result["transcript"]
