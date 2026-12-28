-- Relational side of the system: who, when, and which technician.

DROP TABLE IF EXISTS schedule, call_responses, waiting_list, visits, technicians, customers CASCADE;

CREATE TABLE customers (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    phone        TEXT NOT NULL UNIQUE,
    landmark     TEXT,
    do_not_call  BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE technicians (
    id    TEXT PRIMARY KEY,
    name  TEXT NOT NULL
);

CREATE TABLE visits (
    id           TEXT PRIMARY KEY,
    customer_id  TEXT NOT NULL REFERENCES customers (id),
    visit_date   DATE NOT NULL,
    appliance    TEXT NOT NULL,
    problem      TEXT,
    status       TEXT NOT NULL DEFAULT 'booked'
                 CHECK (status IN ('booked', 'confirmed', 'rescheduled', 'cancelled', 'needs_human'))
);

CREATE TABLE waiting_list (
    id               TEXT PRIMARY KEY,
    customer_id      TEXT NOT NULL REFERENCES customers (id),
    appliance        TEXT NOT NULL,
    problem          TEXT NOT NULL,
    available_slots  TEXT[] NOT NULL,          -- slots the customer already said they are home for
    added_at         TIMESTAMPTZ NOT NULL,
    status           TEXT NOT NULL DEFAULT 'waiting'
                     CHECK (status IN ('waiting', 'scheduled', 'needs_human'))
);

-- One row per attempt, including no answer and wrong key.
CREATE TABLE call_responses (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    call_id      TEXT NOT NULL,
    visit_id     TEXT NOT NULL REFERENCES visits (id),
    attempt      INT  NOT NULL,
    raw_input    TEXT,                         -- NULL when nobody answered
    outcome      TEXT NOT NULL
                 CHECK (outcome IN ('confirm', 'cancel', 'reschedule', 'wrong_key', 'no_answer', 'do_not_call')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (call_id, attempt)
);

-- Starts as today's bookings and becomes the final schedule as calls complete.
CREATE TABLE schedule (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    visit_date     DATE NOT NULL,
    slot           TEXT NOT NULL CHECK (slot IN ('09-11', '11-13', '14-16', '16-18')),
    technician_id  TEXT NOT NULL REFERENCES technicians (id),
    visit_id       TEXT UNIQUE REFERENCES visits (id),
    waiting_id     TEXT UNIQUE REFERENCES waiting_list (id),
    status         TEXT NOT NULL CHECK (status IN ('held', 'confirmed')),
    reason         TEXT NOT NULL,

    -- The guarantee that a technician slot can never be booked twice.
    CONSTRAINT one_job_per_technician_slot UNIQUE (technician_id, visit_date, slot),
    CONSTRAINT visit_or_waiting CHECK (num_nonnulls(visit_id, waiting_id) = 1)
);
