# Integration design

How the voice agent plugs into a booking platform that already exists. The platform stays the owner of bookings. The agent service owns calls, transcripts and decisions, and changes a booking only through the platform's API.

```mermaid
flowchart LR
    subgraph Platform[Existing booking platform]
        BP[Bookings and technicians]
        DESK[Support desk]
    end
    subgraph Agent[Voice agent service]
        IN[Webhook receiver] --> Q[(Job queue)]
        Q --> G[LangGraph: calling, detail, decision]
        G --> PG[(PostgreSQL)]
        G --> MG[(MongoDB)]
        PG --> OUT[Outbox worker]
    end
    TEL[Telephony: Twilio or Exotel]
    BP -- "1 booking webhooks" --> IN
    G -- "2 place call" --> TEL
    TEL -- "3 keys, speech, call status" --> IN
    OUT -- "4 confirm, move, release" --> BP
    OUT -- "5 open case" --> DESK
    DESK -- "6 case closed" --> IN
```

## APIs and webhooks

| Direction | Endpoint | Purpose |
|---|---|---|
| Platform to agent | `POST /webhooks/bookings` | Booking created, changed or cancelled; keeps our copy current |
| Telephony to agent | `POST /webhooks/calls/{call_id}` | Key press, speech text, no answer, call ended |
| Desk to agent | `POST /webhooks/cases/{case_id}` | A person closed the case |
| Agent to platform | `GET /visits?date=` | Nightly load of tomorrow's visits and waiting list |
| Agent to platform | `PATCH /visits/{id}` | Confirm, move or release, with the reason |
| Agent to desk | `POST /cases` | Human handoff with details and transcript link |

Every webhook is checked for a valid signature, stored, answered with `200`, and processed from the queue.

## Tables

The tables in [`db/schema.sql`](../db/schema.sql) stay as they are, plus:

| Table | Columns | Why |
|---|---|---|
| `external_refs` | `local_id`, `platform_id`, `platform_version` | Maps our ids to theirs and detects stale updates |
| `webhook_events` | `event_id` (primary key), `payload`, `processed_at` | A repeated webhook is ignored |
| `outbox` | `id`, `target`, `payload`, `attempts`, `sent_at` | Written in the same transaction as the decision, so no update is lost |

MongoDB keeps transcripts, extracted JSON and decision logs, linked by `call_id`.

## When something fails

| Failure | What happens |
|---|---|
| Customer does not answer | Two attempts within calling hours, then a human case. The slot stays held. |
| Call drops midway | The end-of-call webhook runs the decision agent on what was collected. |
| Webhook arrives twice or out of order | `event_id` removes repeats; an older `platform_version` is ignored. |
| Model is slow or down | One retry, then a human case. Safety and do-not-call checks are keyword rules, so they still work. |
| Platform API is down | The outbox retries with increasing delays and alerts after 30 minutes. |
| Slot was taken on the platform | `PATCH` returns `409`. We refresh the slots and open a human case. |
| Same slot claimed twice on our side | The database constraint rejects the second one, and the next free technician is tried. |
| Customer says "do not call" | Saved at once, sent to the platform, and checked before every call. |
