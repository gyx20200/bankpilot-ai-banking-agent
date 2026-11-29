USE bankpilot_day7_test;
-- All anomaly queries below should return 0 rows.
-- Each successful control request has exactly one audit event, and no others have events.
SELECT r.id,r.status,COUNT(e.id) event_count FROM demo_card_control_requests r
LEFT JOIN demo_card_control_events e ON e.request_id=r.id
GROUP BY r.id,r.status
HAVING (r.status='COMPLETED' AND COUNT(e.id)<>1)
    OR (r.status<>'COMPLETED' AND COUNT(e.id)<>0);
-- Event ownership and card scope must be consistent.
SELECT e.id FROM demo_card_control_events e
JOIN demo_card_control_requests r ON e.request_id=r.id
WHERE e.user_id<>r.user_id OR e.card_id<>r.card_id OR e.action<>r.action;
-- LOST is terminal; later completed control events for the card should not exist.
SELECT newer.id,older.id FROM demo_card_control_events older
JOIN demo_card_control_events newer ON newer.card_id=older.card_id AND newer.id>older.id
WHERE older.action='REPORT_LOST';
-- Control operations may not create a card or move account balances. Query only for evidence:
SELECT id,user_id,card_alias,status,single_tx_limit,online_enabled FROM demo_virtual_cards ORDER BY id;
SELECT id,user_id,card_id,action,status,otp_failed_attempts FROM demo_card_control_requests ORDER BY id DESC LIMIT 30;
