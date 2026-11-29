-- D15: ALTER NO D14 TABLE. Run only against backed-up bankpilot_day7_test.
-- Select the target test schema explicitly in Workbench before executing.
CREATE TABLE IF NOT EXISTS demo_card_control_requests (
 id BIGINT PRIMARY KEY AUTO_INCREMENT,
 user_id BIGINT NOT NULL,
 card_id BIGINT NOT NULL,
 request_id VARCHAR(64) NOT NULL,
 action VARCHAR(24) NOT NULL,
 requested_single_limit DECIMAL(18,2) NULL,
 expected_card_status VARCHAR(16) NOT NULL,
 expected_single_limit DECIMAL(18,2) NOT NULL,
 status VARCHAR(24) NOT NULL,
 otp_salt VARCHAR(64) NULL,
 otp_hash VARCHAR(128) NULL,
 otp_expires_at DATETIME(6) NULL,
 otp_failed_attempts INT NOT NULL DEFAULT 0,
 created_at DATETIME(6) NOT NULL,
 updated_at DATETIME(6) NOT NULL,
 CONSTRAINT fk_d15_req_user FOREIGN KEY(user_id) REFERENCES users(id),
 CONSTRAINT fk_d15_req_card FOREIGN KEY(card_id) REFERENCES demo_virtual_cards(id),
 CONSTRAINT ck_d15_req_action CHECK(action IN ('LOCK','UNLOCK','REPORT_LOST','LIMIT_INCREASE')),
 CONSTRAINT ck_d15_req_status CHECK(status IN ('PENDING_CONFIRM','PENDING_OTP','COMPLETED','CANCELLED','EXPIRED','OTP_LOCKED','STALE')),
 CONSTRAINT ck_d15_req_tries CHECK(otp_failed_attempts BETWEEN 0 AND 5),
 UNIQUE KEY uk_d15_req_user_key(user_id,request_id),
 KEY idx_d15_req_card(user_id,card_id,id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS demo_card_control_events (
 id BIGINT PRIMARY KEY AUTO_INCREMENT,
 request_id BIGINT NOT NULL UNIQUE,
 user_id BIGINT NOT NULL,
 card_id BIGINT NOT NULL,
 action VARCHAR(24) NOT NULL,
 old_status VARCHAR(16) NOT NULL,
 new_status VARCHAR(16) NOT NULL,
 old_limit DECIMAL(18,2) NOT NULL,
 new_limit DECIMAL(18,2) NOT NULL,
 created_at DATETIME(6) NOT NULL,
 CONSTRAINT fk_d15_ev_req FOREIGN KEY(request_id) REFERENCES demo_card_control_requests(id),
 CONSTRAINT fk_d15_ev_card FOREIGN KEY(card_id) REFERENCES demo_virtual_cards(id),
 CONSTRAINT fk_d15_ev_user FOREIGN KEY(user_id) REFERENCES users(id)
) ENGINE=InnoDB;
-- Apply these GRANT statements as DBA with verified app login identity/host:
-- GRANT SELECT, INSERT, UPDATE ON bankpilot_day7_test.demo_card_control_requests TO 'bankpilot_app'@'localhost';
-- GRANT SELECT, INSERT ON bankpilot_day7_test.demo_card_control_events TO 'bankpilot_app'@'localhost';
-- Existing D14 permissions on demo_virtual_cards and users are reused.
-- Never grant broad permissions on *.* or production accounts.
