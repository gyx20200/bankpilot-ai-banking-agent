-- D18 GLOBAL READ-ONLY AUDIT. Run in a backed-up local TEST DB after D1-D17 migrations.
-- Each section returns a single violation_count; all should equal 0 for a clean baseline.
-- Does not reset balances, issue orders, generate cards, or mutate data.
USE bankpilot_day7_test;

-- 01. Transfer SUCCESS must have one OUT and one IN (equal amount); other statuses no booked entries.
SELECT 'transfer_ledger' AS check_name, COUNT(*) AS violation_count FROM (
 SELECT o.id FROM transfer_orders o LEFT JOIN transactions t ON t.transfer_order_id=o.id
 GROUP BY o.id,o.status,o.amount HAVING
 (o.status='SUCCESS' AND (
    COUNT(t.id)<>2 OR
    SUM(CASE WHEN t.direction='OUT' THEN 1 ELSE 0 END)<>1 OR
    SUM(CASE WHEN t.direction='IN' THEN 1 ELSE 0 END)<>1 OR
    COALESCE(SUM(CASE WHEN t.direction='OUT' THEN t.amount ELSE 0 END),0)<>o.amount OR
    COALESCE(SUM(CASE WHEN t.direction='IN' THEN t.amount ELSE 0 END),0)<>o.amount))
 OR (o.status<>'SUCCESS' AND COUNT(t.id)<>0)
) issues;

-- 02. Subscription cancellation orders must refer to subscriptions owned by the same user.
SELECT 'subscription_owner' AS check_name, COUNT(*) AS violation_count
FROM subscription_cancel_orders o JOIN subscriptions s ON s.id=o.subscription_id
WHERE o.user_id<>s.user_id;

-- 03. Successful investment orders have precisely one ledger row; others have zero.
SELECT 'investment_ledger_count' AS check_name, COUNT(*) AS violation_count FROM (
 SELECT o.id FROM investment_orders o LEFT JOIN investment_ledger l ON l.order_id=o.id
 GROUP BY o.id,o.status HAVING
 (o.status='SUCCESS' AND COUNT(l.id)<>1) OR (o.status<>'SUCCESS' AND COUNT(l.id)<>0)
) issues;

-- 04. Investment ledger owner, account, product, direction must agree with order.
SELECT 'investment_ledger_values' AS check_name, COUNT(*) AS violation_count
FROM investment_ledger l JOIN investment_orders o ON o.id=l.order_id
WHERE o.user_id<>l.user_id OR o.account_id<>l.account_id
 OR o.product_id<>l.product_id OR o.action<>l.action
 OR (o.action='BUY' AND (l.cash_delta>=0 OR l.units_delta<=0))
 OR (o.action='REDEEM' AND (l.cash_delta<=0 OR l.units_delta>=0));

-- 05. Recorded positions must match the net investment ledger movement.
-- This assumes all D13 positions were created within D13; manually imported positions need special review.
SELECT 'investment_positions' AS check_name, COUNT(*) AS violation_count
FROM investment_positions p LEFT JOIN (
 SELECT user_id,product_id,SUM(units_delta) AS net_units
 FROM investment_ledger GROUP BY user_id,product_id
) l ON l.user_id=p.user_id AND l.product_id=p.product_id
WHERE p.units<>COALESCE(l.net_units,0);

-- 06. Cards must be linked to an issued application under the same owner.
SELECT 'card_issuance' AS check_name, COUNT(*) AS violation_count FROM (
 SELECT c.id FROM demo_virtual_cards c
 LEFT JOIN demo_card_applications a
   ON a.card_id=c.id AND a.user_id=c.user_id AND a.status='ISSUED'
 GROUP BY c.id HAVING COUNT(a.id)<>1
) issues;

-- 07. Card limits and state must always remain valid.
SELECT 'card_limits' AS check_name, COUNT(*) AS violation_count
FROM demo_virtual_cards
WHERE single_tx_limit<=0 OR single_tx_limit>daily_ceiling
 OR status NOT IN ('ACTIVE','LOCKED','LOST');

-- 08. Completed D15 controls must have exactly one control event; all others zero.
SELECT 'card_control_audit' AS check_name, COUNT(*) AS violation_count FROM (
 SELECT r.id FROM demo_card_control_requests r
 LEFT JOIN demo_card_control_events e ON e.request_id=r.id
 GROUP BY r.id,r.status HAVING
 (r.status='COMPLETED' AND COUNT(e.id)<>1) OR
 (r.status<>'COMPLETED' AND COUNT(e.id)<>0)
) issues;

-- 09. A planning reserve must have exactly one RESERVE audit and at most one RELEASE,
-- and its status must agree with RELEASE audit presence.
SELECT 'budget_reservation_audit' AS check_name, COUNT(*) AS violation_count FROM (
 SELECT r.id FROM demo_budget_reservations r
 LEFT JOIN demo_budget_reservation_events e ON e.reservation_id=r.id
 GROUP BY r.id,r.status HAVING
 SUM(CASE WHEN e.action='RESERVE' THEN 1 ELSE 0 END)<>1 OR
 (r.status='ACTIVE' AND SUM(CASE WHEN e.action='RELEASE' THEN 1 ELSE 0 END)<>0) OR
 (r.status='RELEASED' AND SUM(CASE WHEN e.action='RELEASE' THEN 1 ELSE 0 END)<>1)
) issues;

-- 10. Soft budget and bank account must belong to the same user.
SELECT 'budget_owner' AS check_name, COUNT(*) AS violation_count
FROM demo_budget_reservations r JOIN accounts a ON a.id=r.account_id
WHERE r.user_id<>a.user_id;

-- 11. Simulated birthday orders must have one PREPARE event; confirmed/declined
-- must have exactly one PLACE/CANCEL respectively; pending neither.
SELECT 'birthday_order_audit' AS check_name, COUNT(*) AS violation_count FROM (
 SELECT o.id FROM demo_birthday_orders o
 LEFT JOIN demo_birthday_order_audit a ON a.order_id=o.id
 GROUP BY o.id,o.status HAVING
 SUM(CASE WHEN a.action='PREPARE' THEN 1 ELSE 0 END)<>1 OR
 (o.status='SIMULATED_PLACED' AND (
  SUM(CASE WHEN a.action='PLACE' THEN 1 ELSE 0 END)<>1 OR
  SUM(CASE WHEN a.action='CANCEL' THEN 1 ELSE 0 END)<>0)) OR
 (o.status='CANCELLED' AND (
  SUM(CASE WHEN a.action='CANCEL' THEN 1 ELSE 0 END)<>1 OR
  SUM(CASE WHEN a.action='PLACE' THEN 1 ELSE 0 END)<>0)) OR
 (o.status='PENDING_CONFIRM' AND (
  SUM(CASE WHEN a.action='PLACE' THEN 1 ELSE 0 END)<>0 OR
  SUM(CASE WHEN a.action='CANCEL' THEN 1 ELSE 0 END)<>0))
) issues;

-- 12. Reminder date is two days before birthday; no duplicates by event/date.
SELECT 'birthday_due_tasks' AS check_name, COUNT(*) AS violation_count FROM (
 SELECT id FROM demo_birthday_due_tasks
 WHERE due_date<>DATE_SUB(birthday_date,INTERVAL 2 DAY)
 UNION ALL
 SELECT MIN(id) FROM demo_birthday_due_tasks
 GROUP BY user_id,event_id,birthday_date HAVING COUNT(*)>1
) issues;

-- DATA COVERAGE (informational, not an error if 0):
SELECT 'users' AS module,COUNT(*) AS row_count FROM users
UNION ALL SELECT 'accounts',COUNT(*) FROM accounts
UNION ALL SELECT 'transfer_orders',COUNT(*) FROM transfer_orders
UNION ALL SELECT 'subscription_cancel_orders',COUNT(*) FROM subscription_cancel_orders
UNION ALL SELECT 'investment_orders',COUNT(*) FROM investment_orders
UNION ALL SELECT 'virtual_cards',COUNT(*) FROM demo_virtual_cards
UNION ALL SELECT 'birthday_events',COUNT(*) FROM demo_life_events
UNION ALL SELECT 'budget_reservations',COUNT(*) FROM demo_budget_reservations
UNION ALL SELECT 'simulated_purchase_orders',COUNT(*) FROM demo_birthday_orders
UNION ALL SELECT 'birthday_reminders',COUNT(*) FROM demo_birthday_due_tasks;
