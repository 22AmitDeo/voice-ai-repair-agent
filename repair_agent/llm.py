"""LangChain model calls: prompts and structured output."""

from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable, RunnableLambda

from . import config
from .models import CustomerReply, GroundedAnswer
from .rules import extract_offline

EXTRACT_SYSTEM = """You turn one reply from a phone call into JSON for an appliance repair service.
Customers speak Hindi, English or a mix of both. Speech may be transcribed imperfectly.

Visits are tomorrow in one of four slots: 09-11, 11-13, 14-16, 16-18.
- Record only what the customer said in this reply. Leave out anything you would have to guess.
- "After lunch" fits 14-16 and 16-18, so return both. "3 pm" fits only 14-16.
- "After" a clock time means the slot that starts then: "after 11 am" is 11-13, "after 4" is 16-18.
- Agreeing with the proposed slot sets accepts_proposed_slot. Naming a time sets preferred_slots.
- Asking to come at a certain time is a preference, not a question."""

EXTRACT_PROMPT = ChatPromptTemplate.from_messages([
    ("system", EXTRACT_SYSTEM),
    ("human", "Appliance: {appliance}\nProposed slot: {proposed_slot}\nWe asked for: {asked_for}\nCustomer replied: {reply}"),
])

ANSWER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You answer customer questions for an appliance repair service, using only the context.
Reply in the customer's language. If the context does not state the answer, set answerable to false.
A repair that is not on the price list has no known price: the visit charge is not the repair cost.

Context:
{context}"""),
    ("human", "{question}"),
])


def _structured(prompt: ChatPromptTemplate, schema: type) -> Runnable:
    model = init_chat_model(config.LLM_MODEL, max_tokens=8000)
    # json_schema uses the provider's native structured output instead of forcing a
    # tool call, which current Claude models reject.
    return (prompt | model.with_structured_output(schema, method="json_schema")).with_retry(stop_after_attempt=2)


def make_extractor() -> Runnable:
    """{appliance, proposed_slot, asked_for, reply} -> CustomerReply"""
    if config.LLM_MODEL:
        return _structured(EXTRACT_PROMPT, CustomerReply).with_config(run_name="extract_reply")
    return RunnableLambda(extract_offline, name="extract_reply_offline")


def make_answerer() -> Runnable | None:
    """{context, question} -> GroundedAnswer, or None in offline mode"""
    if config.LLM_MODEL:
        return _structured(ANSWER_PROMPT, GroundedAnswer).with_config(run_name="answer_question")
    return None
