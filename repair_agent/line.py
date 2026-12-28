"""The phone line. Swap these for a telephony adapter to place real calls."""

from typing import Protocol


class Line(Protocol):
    def say(self, text: str) -> None: ...
    def menu(self) -> str | None: ...    # key pressed (or words spoken); None if nobody answered
    def listen(self) -> str | None: ...  # free text; None if they stayed silent


class ScriptedLine:
    """Plays a customer from data/scenarios.json."""

    def __init__(self, scenario: dict):
        self._menu = iter(scenario["menu"])
        self._replies = iter(scenario["replies"])

    def say(self, text: str) -> None:
        pass

    def menu(self) -> str | None:
        return next(self._menu, None)

    def listen(self) -> str | None:
        return next(self._replies, None)


class ConsoleLine:
    """You play the customer. Press Enter on an empty line to stay silent."""

    def say(self, text: str) -> None:
        print(f"  Agent: {text}")

    def menu(self) -> str | None:
        return input("  You (key): ").strip() or None

    def listen(self) -> str | None:
        return input("  You: ").strip() or None
