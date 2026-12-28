-- Tomorrow's schedule, by technician.
SELECT t.name                              AS technician,
       s.slot,
       c.name                              AS customer,
       COALESCE(v.appliance, w.appliance)  AS appliance,
       COALESCE(v.problem, w.problem)      AS problem,
       c.landmark,
       s.status,
       s.reason
FROM schedule s
JOIN technicians t        ON t.id = s.technician_id
LEFT JOIN visits v        ON v.id = s.visit_id
LEFT JOIN waiting_list w  ON w.id = s.waiting_id
JOIN customers c          ON c.id = COALESCE(v.customer_id, w.customer_id)
WHERE s.visit_date = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
ORDER BY t.name, s.slot;
