-- D17: isolated, backed-up MySQL bankpilot_day7_test only. NEVER real bank purchases.
USE bankpilot_day7_test;
CREATE TABLE IF NOT EXISTS demo_birthday_merchants (
  id BIGINT PRIMARY KEY, display_name VARCHAR(80) NOT NULL, category VARCHAR(24) NOT NULL,
  demo_only BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS demo_birthday_products (
  id BIGINT PRIMARY KEY, merchant_id BIGINT NOT NULL, name VARCHAR(80) NOT NULL,
  unit_price DECIMAL(18,2) NOT NULL, enabled BOOLEAN NOT NULL DEFAULT TRUE,
  FOREIGN KEY(merchant_id) REFERENCES demo_birthday_merchants(id),
  CONSTRAINT chk_d17_price CHECK(unit_price>0)
) ENGINE=InnoDB;
INSERT INTO demo_birthday_merchants(id,display_name,category,demo_only) VALUES
 (1701,'BankPilot 演示花店','FLOWERS',TRUE),(1702,'BankPilot 演示蛋糕店','CAKE',TRUE)
 ON DUPLICATE KEY UPDATE display_name=VALUES(display_name);
INSERT INTO demo_birthday_products(id,merchant_id,name,unit_price,enabled) VALUES
 (17101,1701,'生日鲜花束',199.00,TRUE),
 (17102,1702,'六寸模拟蛋糕',259.00,TRUE),
 (17103,1701,'小型鲜花束',99.00,TRUE)
 ON DUPLICATE KEY UPDATE name=VALUES(name),unit_price=VALUES(unit_price);

CREATE TABLE IF NOT EXISTS demo_birthday_orders (
 id BIGINT AUTO_INCREMENT PRIMARY KEY,
 user_id BIGINT NOT NULL, event_id BIGINT NULL,
 reservation_id BIGINT NOT NULL, product_id BIGINT NOT NULL,
 quantity INT NOT NULL, unit_price DECIMAL(18,2) NOT NULL,
 total_amount DECIMAL(18,2) NOT NULL, status VARCHAR(28) NOT NULL,
 request_id VARCHAR(64) NOT NULL, created_at DATETIME(6) NOT NULL,
 decided_at DATETIME(6) NULL,
 FOREIGN KEY(user_id) REFERENCES users(id),
 FOREIGN KEY(event_id) REFERENCES demo_life_events(id) ON DELETE SET NULL,
 FOREIGN KEY(reservation_id) REFERENCES demo_budget_reservations(id),
 FOREIGN KEY(product_id) REFERENCES demo_birthday_products(id),
 UNIQUE KEY uk_d17_order_req(user_id,request_id),
 KEY idx_d17_order_res(reservation_id,status),
 CONSTRAINT chk_d17_qty CHECK(quantity BETWEEN 1 AND 10),
 CONSTRAINT chk_d17_order_status CHECK(status IN ('PENDING_CONFIRM','CANCELLED','SIMULATED_PLACED'))
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS demo_birthday_order_audit (
 id BIGINT AUTO_INCREMENT PRIMARY KEY,
 order_id BIGINT NOT NULL, user_id BIGINT NOT NULL,
 action VARCHAR(16) NOT NULL, created_at DATETIME(6) NOT NULL,
 FOREIGN KEY(order_id) REFERENCES demo_birthday_orders(id),
 FOREIGN KEY(user_id) REFERENCES users(id),
 UNIQUE KEY uk_d17_order_action(order_id,action),
 CONSTRAINT chk_d17_order_action CHECK(action IN ('PREPARE','CANCEL','PLACE'))
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS demo_birthday_due_tasks (
 id BIGINT AUTO_INCREMENT PRIMARY KEY,
 user_id BIGINT NOT NULL, event_id BIGINT NOT NULL,
 birthday_date DATE NOT NULL, due_date DATE NOT NULL,
 status VARCHAR(16) NOT NULL, created_at DATETIME(6) NOT NULL,
 completed_at DATETIME(6) NULL,
 FOREIGN KEY(user_id) REFERENCES users(id),
 FOREIGN KEY(event_id) REFERENCES demo_life_events(id) ON DELETE CASCADE,
 UNIQUE KEY uk_d17_due_once(user_id,event_id,birthday_date),
 CONSTRAINT chk_d17_due_status CHECK(status IN ('PENDING','DONE'))
) ENGINE=InnoDB;
-- DBA: grant only on these FIVE D17 tables to your actual bankpilot_app@host.
-- Orders and due tasks require SELECT,INSERT,UPDATE; catalog SELECT; audit SELECT,INSERT.
