// Cases sent to a human, urgent ones first.
const cases = db.decisions
  .find(
    { route: "human", status: "open" },
    { _id: 0, case_id: 1, customer: 1, priority: 1, action: 1, reason: 1 })
  .sort({ priority: 1, created_at: 1 })
  .toArray();
printjson(cases);
