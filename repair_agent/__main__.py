"""Command line: python -m repair_agent {demo,play,show,trace,graph}"""

import argparse
import json
import sys

from langchain_core.runnables import RunnableLambda

from . import config
from .bookings import Bookings
from .decision import fill_from_waiting_list
from .graph import build_graph, run_call
from .line import ConsoleLine, ScriptedLine
from .llm import make_answerer, make_extractor
from .rag import KnowledgeBase
from .records import Records
from .state import CallContext


def load_scenarios() -> dict:
    return json.loads((config.ROOT / "data" / "scenarios.json").read_text(encoding="utf-8"))


def make_context(line=None) -> CallContext:
    return CallContext(line=line, bookings=Bookings(), records=Records(),
                       knowledge=KnowledgeBase(make_answerer()), extractor=make_extractor())


def reset(ctx: CallContext) -> None:
    ctx.bookings.reset()
    ctx.records.reset()


def print_call(title: str, result: dict) -> None:
    print(f"\n{result['visit']['id']}  {result['visit']['customer']}: {title}")
    for turn in result["transcript"]:
        print(f"  {turn['speaker'].capitalize():8}: {turn['text'] or '(no answer)'}")
    d = result["decision"]
    print(f"  => {d['action'].upper()}, {d['route']}: {d['reason']}")


def print_results(ctx: CallContext) -> None:
    print(f"\nSCHEDULE FOR {config.tomorrow():%d %b %Y}")
    technician = None
    for row in ctx.bookings.schedule():
        if row["technician"] != technician:
            technician = row["technician"]
            print(f"\n  {technician}")
        print(f"    {row['slot']}  {row['status']:9}  {row['customer']:15} {row['appliance']:16} {row['reason']}")
    print("\nSENT TO A HUMAN\n")
    for case in ctx.records.human_cases():
        print(f"    {case['case_id']}  {case['priority']:8}  {case['customer']:15} {case['reason']}")


def demo(_) -> None:
    ctx, graph, scenarios = make_context(), build_graph(), load_scenarios()
    reset(ctx)
    print(f"Model: {config.LLM_MODEL or 'offline rules (set LLM_MODEL to use a real one)'}")
    for visit in ctx.bookings.visits_to_call():
        scenario = scenarios[visit["id"]]
        ctx.line = ScriptedLine(scenario)
        case = f"[case {scenario['case']}] " if scenario["case"] else ""
        print_call(case + scenario["title"], run_call(graph, visit, ctx))
    print("\nWAITING LIST\n")
    for r in fill_from_waiting_list(ctx.bookings, ctx.records):
        print(f"    {r['id']}  {r['customer']:15} {r['action'].upper():8} {r['route']:6} {r['reason']}")
    print_results(ctx)


def play(args) -> None:
    ctx = make_context(ConsoleLine())
    reset(ctx)
    visit = next((v for v in ctx.bookings.visits_to_call() if v["id"] == args.visit), None)
    if visit is None:
        sys.exit(f"No visit {args.visit}. Use V01 to V10.")
    d = run_call(build_graph(), visit, ctx)["decision"]
    print(f"\n=> {d['action'].upper()}, {d['route']}: {d['reason']}")


def show(_) -> None:
    print_results(make_context())


def trace(_) -> None:
    """One good call and one where the model is down, for LangSmith."""
    def model_down(_):
        raise TimeoutError("simulated outage: the model did not respond")

    ctx, graph, scenarios = make_context(), build_graph(), load_scenarios()
    reset(ctx)
    visits = {v["id"]: v for v in ctx.bookings.visits_to_call()}
    for visit_id, title in (("V01", "successful call"), ("V05", "model outage")):
        if visit_id == "V05":
            ctx.extractor = RunnableLambda(model_down, name="extract_reply")
        ctx.line = ScriptedLine(scenarios[visit_id])
        print_call(title, run_call(graph, visits[visit_id], ctx))


def main() -> None:
    for stream in (sys.stdout, sys.stdin):
        stream.reconfigure(encoding="utf-8")  # Hindi text on Windows consoles
    parser = argparse.ArgumentParser(prog="repair_agent")
    commands = parser.add_subparsers(required=True)
    for name, func, text in (
        ("demo", demo, "reset the data, run all 10 calls and build the schedule"),
        ("play", play, "reset the data and answer one call yourself"),
        ("show", show, "print the current schedule and human cases"),
        ("trace", trace, "reset the data, run one good and one failing call for LangSmith"),
        ("graph", lambda _: print(build_graph().get_graph().draw_mermaid()), "print the graph as Mermaid"),
    ):
        command = commands.add_parser(name, help=text)
        command.set_defaults(func=func)
        if name == "play":
            command.add_argument("visit", nargs="?", default="V01")
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
