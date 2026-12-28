# Voice AI repair agent

An agent system for a home appliance repair service. It calls the ten customers booked for tomorrow, confirms each visit, collects the details a technician needs, and builds the final schedule. Freed slots go to the waiting list, and anything unclear or unsafe goes to a person.

Calls are simulated in text. All data is made up.

## Submission

| Asked for | Where |
|---|---|
| Setup steps | [Run it](#run-it) |
| 3 minute demo video | [docs/demo.mp4](docs/demo.mp4), a replay of saved output from the Gemini run with computer-generated narration |
| Two LangSmith traces | [LangSmith traces](#langsmith-traces) |
| Flow diagram | [How it works](#how-it-works) |
| Integration design page | [docs/integration-design.md](docs/integration-design.md) |
| Results for the 8 test cases | [Summary](#test-cases), [offline run](docs/demo-output.md), [Gemini run](docs/demo-output-gemini.md) |
| JSONL samples | [data/training_examples.jsonl](data/training_examples.jsonl) |

## Code map

| Part of the brief | Where |
|---|---|
| Calling, detail and decision agents | [calling.py](repair_agent/calling.py), [detail.py](repair_agent/detail.py), [decision.py](repair_agent/decision.py) |
| LangGraph graph | [graph.py](repair_agent/graph.py) |
| LangChain prompts and structured output | [llm.py](repair_agent/llm.py), [models.py](repair_agent/models.py) |
| RAG over the FAQ and price list | [rag.py](repair_agent/rag.py), [data/knowledge](data/knowledge) |
| Integration design | [docs/integration-design.md](docs/integration-design.md) |
| Results of every test case, SQL and MongoDB output | [docs/demo-output.md](docs/demo-output.md) |
| Fine-tuning examples | [data/training_examples.jsonl](data/training_examples.jsonl) |

## Run it

You need Python 3.11 or newer and Docker.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
docker compose up -d --wait

python -m repair_agent demo        # all ten calls, then the schedule
python -m repair_agent play V01    # answer a call yourself
pytest
```

`demo`, `play` and `trace` recreate the tables in the configured database each time, so point them only at a database made for this project.

**Using a real model.** Without a key the project runs offline: keyword rules stand in for the model, which keeps the demo and tests free and repeatable. They only understand simple phrasings. For real language understanding, copy `.env.example` to `.env` and set `LLM_MODEL` and the provider's key. The full demo has been run on `google_genai:gemini-3.5-flash-lite`, which has a free tier; see [docs/demo-output-gemini.md](docs/demo-output-gemini.md). Claude is also installed (`anthropic:claude-opus-5-6`), and other LangChain providers with JSON schema output should work once their package is added.

## How it works

```mermaid
flowchart TD
    S([Start]) --> C[Calling agent]
    C -- "wrong key or no answer, try again" --> C
    C -- "1 confirm, 3 reschedule" --> D[Detail agent]
    C -- "2 cancel, or out of attempts" --> X[Decision agent]
    D -- "next question" --> D
    D -- "customer asks something" --> F[FAQ lookup]
    F --> D
    F --> X
    D -- "done, unclear or urgent" --> X
    X -- "needs a person" --> H[Human handoff]
    X -- "settled" --> E([End])
    H --> E
```

One graph run is one call. After all calls, the decision agent fills free slots from the waiting list, longest wait first. It waits until then so that booked customers who want to move get first choice.

- **Decisions are rules, not a model.** The model only turns speech into JSON. Rules then decide, so the same call always gives the same result and every choice has a one-line reason.
- **Safety does not depend on the model.** Burning smells, sparks and "do not call me" are also caught by keyword rules, even if the model is down.
- **The FAQ lookup can say "I don't know".** An answer must come from the retrieved text. Otherwise the customer is told so and a person follows up. Search is BM25 (keyword ranking), which is enough for eleven short entries and needs no embedding service.

## Test cases

| Case | Customer | What the system does |
|---|---|---|
| 1 | Presses 7 | Saves the wrong key and repeats the menu. After three wrong keys, sends to a human. |
| 2 | Does not answer | Saves both attempts, holds the slot unconfirmed, sends to a human. |
| 3 | Presses 1, then "Actually, I will not be home" | Withdraws the confirmation and asks for another time. With none given, releases the slot and sends to a human. |
| 4 | "Come sometime after lunch, maybe" | Offers the afternoon slot that is free. If still unclear, sends to a human. |
| 5 | Asks for a full slot | Says it is full, lists the free ones, books the one chosen. |
| 6 | Reports a burning smell | Tells them to switch off at the mains, stops asking questions, opens an urgent human case. |
| 7 | "How much will the repair cost?" | Says it does not know, keeps the visit, asks a human to follow up. |
| 8 | "Do not call me again" | Apologises, ends the call, blocks future calls, sends the visit to a human for review without phoning. |

Full conversations are in [docs/demo-output.md](docs/demo-output.md), and each case is covered in [tests/test_calls.py](tests/test_calls.py).

## Why two databases

**PostgreSQL** holds customers, visits, technicians, the waiting list, call responses and the schedule. These records have a fixed shape and refer to each other, and a booking must be all or nothing. Foreign keys, transactions and unique constraints give us that.

**MongoDB** holds transcripts, extracted JSON and decision logs. Each is a complete document whose shape varies: one call has two turns, another has fifteen, and the extracted fields will change as the prompt does. They are written once and read whole.

```bash
docker compose exec postgres psql -U repair -d repair -f /queries/schedule_by_technician.sql
docker compose exec mongo mongosh --quiet repair /queries/human_cases.js
```

### No double booking

The `schedule` table has `UNIQUE (technician_id, visit_date, slot)`. Checking for a free slot in code is not enough, because two calls can check at the same moment. With the constraint, PostgreSQL rejects the second booking and the code tries the next free technician. [tests/test_schedule.py](tests/test_schedule.py) runs that race.

## LangSmith traces

| Trace | What it shows |
|---|---|
| [Successful call](https://aws.smith.langchain.com/public/61dfe9cd-5c3b-450b-984f-89141dd09c68/r) | V01 presses a wrong key, then confirms. All three agents run, and the FAQ lookup answers a question. |
| [Failed call](https://aws.smith.langchain.com/public/5b3ebc16-b7c6-4d68-8aa2-4e2952d814d6/r) | V05 with the model made to time out. The `extract_reply` step fails, and the call ends with a human handoff. |

The failed call is marked successful at the top level because the graph recovers from the error. Open `extract_reply` to see the failure itself.

To record your own, set the LangSmith values in `.env` and run `python -m repair_agent trace`. Traces contain what the customer said, so real calls would need masking first.

## Fine-tuning data

[data/training_examples.jsonl](data/training_examples.jsonl) has ten examples in chat format, in English, Hindi and Hinglish. They use the same prompt and JSON fields as the live system, and a test checks that they stay in step.

## Limits

- The agent speaks English, though it understands Hindi replies.
- Any technician can take any job. Skills and travel time are not considered.
- Waiting-list customers are booked into times they already said they are home, without a new call.
- Only tomorrow is scheduled. Requests for another day go to a human.
