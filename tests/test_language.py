import json

import pytest

from repair_agent import config
from repair_agent.llm import EXTRACT_PROMPT, EXTRACT_SYSTEM
from repair_agent.models import CustomerReply
from repair_agent.rag import KnowledgeBase
from repair_agent.rules import parse_slots


@pytest.mark.parametrize("text, slots", [
    ("between 2 and 4 pm", ["14-16"]),
    ("3 pm", ["14-16"]),
    ("4 baje", ["16-18"]),
    ("सुबह 11 बजे के बाद", ["11-13"]),
    ("after lunch", ["14-16", "16-18"]),
    ("शाम को", ["16-18"]),
    ("Opposite Metro Pillar 42", []),
])
def test_parse_slots(text, slots):
    assert parse_slots(text) == slots


@pytest.mark.parametrize("question, source", [
    ("Is there a visit charge?", "Visit charge"),
    ("How much is an AC gas refill?", "AC gas refill"),
    ("क्या रिपेयर पर वारंटी मिलती है?", "Is there a warranty on the repair?"),
    ("How much will the repair cost?", None),
    ("Do you repair laptops?", None),
    ("TV screen replacement cost?", None),
])
def test_answers_come_from_the_knowledge_base_or_not_at_all(question, source):
    result = KnowledgeBase(answerer=None).answer(question)
    assert (result.source, result.answerable) == (source, source is not None)


def test_training_data_matches_the_live_prompt_and_schema():
    lines = (config.ROOT / "data" / "training_examples.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 10
    languages = set()
    for line in lines:
        system, user, answer = json.loads(line)["messages"]
        assert system["content"] == EXTRACT_SYSTEM
        assert [part.split(":")[0] for part in user["content"].split("\n")] == [
            part.split(":")[0] for part in EXTRACT_PROMPT.messages[1].prompt.template.split("\n")]
        reply = CustomerReply.model_validate_json(answer["content"])
        assert set(json.loads(answer["content"])) == set(CustomerReply.model_fields)
        languages.add(reply.language)
    assert languages == {"en", "hi"}
