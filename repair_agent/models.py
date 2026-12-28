"""The structured output shared by the prompts, the agents and the training data."""

from typing import Literal

from pydantic import BaseModel, Field

Slot = Literal["09-11", "11-13", "14-16", "16-18"]
SLOTS: tuple[str, ...] = ("09-11", "11-13", "14-16", "16-18")
SPOKEN = {"09-11": "9 to 11 am", "11-13": "11 am to 1 pm", "14-16": "2 to 4 pm", "16-18": "4 to 6 pm"}


class CustomerReply(BaseModel):
    """What one customer reply, in Hindi, English or a mix, actually said."""

    language: Literal["en", "hi"] = Field(description="hi for Hindi in any script, including Hinglish")
    intent: Literal["details", "question", "not_home", "cancel", "do_not_call", "unclear"] = Field(
        description="not_home: they will be away at the booked time. unclear: nothing usable was said."
    )
    appliance_problem: str | None = Field(description="The fault, in short English. Null if not mentioned.")
    landmark: str | None = Field(description="Address landmark, in English. Null if not mentioned.")
    preferred_slots: list[Slot] = Field(
        description="One slot if they named a clock time, even as 'after 11'. Several only if vague, such as"
                    " 'afternoon'. Empty if no time was mentioned."
    )
    accepts_proposed_slot: bool = Field(description="True only if they agree to the slot we proposed.")
    other_day: bool = Field(description="True if they want a day other than tomorrow.")
    urgent: bool = Field(description="True for any safety risk: burning smell, smoke, sparks, shock, fire, gas.")
    question: str | None = Field(description="A question they want answered, in their words. Null if none.")


class GroundedAnswer(BaseModel):
    """An answer that is only allowed to come from the retrieved text."""

    answerable: bool = Field(description="True only if the context states the answer outright.")
    answer: str = Field(description="One or two spoken sentences. Empty if not answerable.")
    source: str | None = Field(description="Heading of the section used. Null if not answerable.")


class Decision(BaseModel):
    action: Literal["confirm", "move", "release", "hold"]
    route: Literal["auto", "human"]
    priority: Literal["1-urgent", "2-normal"] = "2-normal"
    slot: Slot | None = None
    reason: str
