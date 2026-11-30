USE bankpilot_day7_test;
-- (1) SHOULD BE EMPTY: wrongly counted audit events per order
SELECT o.id,o.status,
 SUM(CASE WHEN a.action='PREPARE' THEN 1 ELSE 0 END) AS prepared,
 SUM(CASE WHEN a.action='PLACE' THEN 1 ELSE 0 END) AS placed,
 SUM(CASE WHEN a.action='CANCEL' THEN 1 ELSE 0 END) AS cancelled
FROM demo_birthday_orders o LEFT JOIN demo_birthday_order_audit a ON a.order_id=o.id
GROUP BY o.id,o.status
HAVING prepared<>1 OR (o.status='SIMULATED_PLACED' AND (placed<>1 OR cancelled<>0))
 OR (o.status='CANCELLED' AND (cancelled<>1 OR placed<>0))
 OR (o.status='PENDING_CONFIRM' AND (placed<>0 OR cancelled<>0));
-- (2) SHOULD BE EMPTY: wrong owner or reservation/event link
SELECT o.id FROM demo_birthday_orders o
LEFT JOIN demo_life_events e ON e.id=o.event_id
JOIN demo_budget_reservations r ON r.id=o.reservation_id
WHERE (o.event_id IS NOT NULL AND o.user_id<>e.user_id)
  OR o.user_id<>r.user_id
  OR (o.event_id IS NOT NULL AND r.event_id IS NOT NULL AND r.event_id<>o.event_id);
-- (3) SHOULD BE EMPTY: order audit belonging to other user
SELECT a.id FROM demo_birthday_order_audit a JOIN demo_birthday_orders o ON a.order_id=o.id
WHERE a.user_id<>o.user_id;
-- (4) SHOULD BE EMPTY: duplicates of reminder occurrence
SELECT event_id,birthday_date,COUNT(*) n FROM demo_birthday_due_tasks
GROUP BY event_id,birthday_date HAVING COUNT(*)>1;
-- Normal reporting; NOT empty
SELECT id,user_id,event_id,reservation_id,product_id,total_amount,status FROM demo_birthday_orders ORDER BY id DESC;
SELECT id,user_id,event_id,birthday_date,due_date,status FROM demo_birthday_due_tasks ORDER BY id DESC;
