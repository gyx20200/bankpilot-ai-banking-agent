-- D16: run ONLY against a backed-up, isolated bankpilot_day7_test DB.
-- Birthday stores month and day only; no birth year, phone or full legal name is required.
USE bankpilot_day7_test;

CREATE TABLE IF NOT EXISTS demo_life_events (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  person_label VARCHAR(40) NOT NULL,
  event_type VARCHAR(16) NOT NULL DEFAULT 'BIRTHDAY',
  event_month TINYINT UNSIGNED NOT NULL,
  event_day TINYINT UNSIGNED NOT NULL,
  consent_explicit BOOLEAN NOT NULL,
  request_id VARCHAR(64) NOT NULL,
  created_at DATETIME(6) NOT NULL,
  CONSTRAINT fk_d16_event_owner FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT chk_d16_event_type CHECK (event_type='BIRTHDAY'),
  CONSTRAINT chk_d16_event_month CHECK (event_month BETWEEN 1 AND 12),
  CONSTRAINT chk_d16_event_day CHECK (event_day BETWEEN 1 AND 31),
  CONSTRAINT chk_d16_consent CHECK (consent_explicit=TRUE),
  UNIQUE KEY uk_d16_event_request (user_id, request_id),
  UNIQUE KEY uk_d16_owner_label (user_id, person_label)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS demo_budget_reservations (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  account_id BIGINT NOT NULL,
  event_id BIGINT NULL,
  amount DECIMAL(18,2) NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
  request_id VARCHAR(64) NOT NULL,
  created_at DATETIME(6) NOT NULL,
  released_at DATETIME(6) NULL,
  CONSTRAINT fk_d16_res_owner FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT fk_d16_res_account FOREIGN KEY (account_id) REFERENCES accounts(id),
  CONSTRAINT fk_d16_res_event FOREIGN KEY (event_id) REFERENCES demo_life_events(id) ON DELETE SET NULL,
  CONSTRAINT chk_d16_res_amount CHECK (amount > 0),
  CONSTRAINT chk_d16_res_status CHECK (status IN ('ACTIVE','RELEASED')),
  UNIQUE KEY uk_d16_res_request (user_id,request_id),
  KEY idx_d16_active (user_id,account_id,status)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS demo_budget_reservation_events (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  reservation_id BIGINT NOT NULL,
  user_id BIGINT NOT NULL,
  action VARCHAR(16) NOT NULL,
  created_at DATETIME(6) NOT NULL,
  CONSTRAINT fk_d16_res_event_res FOREIGN KEY (reservation_id) REFERENCES demo_budget_reservations(id),
  CONSTRAINT fk_d16_res_event_user FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT chk_d16_audit_action CHECK (action IN ('RESERVE','RELEASE')),
  UNIQUE KEY uk_d16_res_action (reservation_id,action)
) ENGINE=InnoDB;

-- Run with a privileged DBA connection and the actual MySQL app-user@host:
-- GRANT SELECT, INSERT, DELETE ON bankpilot_day7_test.demo_life_events TO 'bankpilot_app'@'localhost';
-- GRANT SELECT, INSERT, UPDATE ON bankpilot_day7_test.demo_budget_reservations TO 'bankpilot_app'@'localhost';
-- GRANT SELECT, INSERT ON bankpilot_day7_test.demo_budget_reservation_events TO 'bankpilot_app'@'localhost';
-- Important: D16 is SOFT/PLANNING earmarking. No funds are debited or blocked at the transfer engine.
