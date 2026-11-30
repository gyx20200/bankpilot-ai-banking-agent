USE bankpilot_day7_test;
-- 1. Ledger mismatch: should be 0 rows.
SELECT r.id,r.status,
 SUM(CASE WHEN e.action='RESERVE' THEN 1 ELSE 0 END) reserves,
 SUM(CASE WHEN e.action='RELEASE' THEN 1 ELSE 0 END) releases
FROM demo_budget_reservations r
LEFT JOIN demo_budget_reservation_events e ON e.reservation_id=r.id
GROUP BY r.id,r.status
HAVING reserves<>1 OR (r.status='ACTIVE' AND releases<>0)
   OR (r.status='RELEASED' AND releases<>1);
-- 2. Cross-user / cross-account linkage errors: should be 0 rows.
SELECT r.id FROM demo_budget_reservations r
JOIN accounts a ON a.id=r.account_id
LEFT JOIN demo_life_events le ON le.id=r.event_id
WHERE r.user_id<>a.user_id OR (r.event_id IS NOT NULL AND le.user_id<>r.user_id);
-- 3. Audit owner mismatch: should be 0 rows.
SELECT e.id FROM demo_budget_reservation_events e
JOIN demo_budget_reservations r ON r.id=e.reservation_id
WHERE e.user_id<>r.user_id;
-- 4. Normal summary (NOT expected empty):
SELECT r.user_id,r.account_id,
 SUM(CASE WHEN r.status='ACTIVE' THEN r.amount ELSE 0 END) active_soft_reserved
FROM demo_budget_reservations r GROUP BY r.user_id,r.account_id;
SELECT id,user_id,person_label,event_month,event_day FROM demo_life_events ORDER BY id DESC;
