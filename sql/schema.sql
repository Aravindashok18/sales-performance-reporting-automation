-- MySQL DDL for the consolidated sales warehouse.
-- Point DATABASE_URL at a real MySQL instance to use this instead of the
-- local SQLite fallback, e.g.:
--   mysql -u root -p -e "CREATE DATABASE sales_reporting CHARACTER SET utf8mb4;"
--   mysql -u root -p sales_reporting < sql/schema.sql

CREATE DATABASE IF NOT EXISTS sales_reporting CHARACTER SET utf8mb4;
USE sales_reporting;

DROP TABLE IF EXISTS sales_actuals;
DROP TABLE IF EXISTS sales_targets;

CREATE TABLE sales_actuals (
    region          VARCHAR(20)     NOT NULL,
    week_ending     DATE            NOT NULL,
    product_line    VARCHAR(30)     NOT NULL,
    sales_rep       VARCHAR(20)     NOT NULL,
    units_sold      INT             NOT NULL,
    revenue         DECIMAL(12,2)   NOT NULL,
    submitted_at    DATETIME        NOT NULL,
    is_corrected    BOOLEAN         NOT NULL,

    INDEX idx_region_week (region, week_ending),
    INDEX idx_product (product_line)
) ENGINE=InnoDB;

CREATE TABLE sales_targets (
    region          VARCHAR(20)     NOT NULL,
    product_line    VARCHAR(30)     NOT NULL,
    week_ending     DATE            NOT NULL,
    target_revenue  DECIMAL(12,2)   NOT NULL,

    PRIMARY KEY (region, product_line, week_ending)
) ENGINE=InnoDB;
