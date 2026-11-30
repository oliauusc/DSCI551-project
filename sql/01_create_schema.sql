-- 01_create_schema.sql
-- Final seven-table College Scorecard schema, copied from the notebook export
-- (sql/notebook_generated/01_create_schema.sql, the source of truth).
-- Table definitions are identical to the notebook; CREATE DATABASE / IF NOT
-- EXISTS are added so this script is safe to rerun.

CREATE DATABASE IF NOT EXISTS college_scorecard
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE college_scorecard;

CREATE TABLE IF NOT EXISTS state (
  state_code CHAR(2) PRIMARY KEY,
  name VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS ownership (
  ownership_id TINYINT PRIMARY KEY,
  label VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS institution (
  unitid INT PRIMARY KEY,
  opeid VARCHAR(16),
  name VARCHAR(255) NOT NULL,
  city VARCHAR(120),
  state_code CHAR(2),
  zip VARCHAR(20),
  latitude DECIMAL(10,7),
  longitude DECIMAL(10,7),
  ownership_id TINYINT NOT NULL,
  locale SMALLINT,
  median_earnings_10yr DECIMAL(12,2),
  median_earnings_6yr DECIMAL(12,2),
  grad_debt_median DECIMAL(12,2),
  CONSTRAINT fk_institution_state FOREIGN KEY (state_code) REFERENCES state(state_code),
  CONSTRAINT fk_institution_ownership FOREIGN KEY (ownership_id) REFERENCES ownership(ownership_id)
);

CREATE TABLE IF NOT EXISTS institution_year (
  unitid INT NOT NULL,
  academic_year SMALLINT NOT NULL,
  enrollment INT,
  admission_rate DECIMAL(7,6),
  tuition_in_state DECIMAL(12,2),
  tuition_out_state DECIMAL(12,2),
  net_price DECIMAL(12,2),
  completion_rate_4yr DECIMAL(7,6),
  retention_rate DECIMAL(7,6),
  PRIMARY KEY (unitid, academic_year),
  CONSTRAINT fk_year_institution FOREIGN KEY (unitid) REFERENCES institution(unitid),
  CONSTRAINT chk_admission_rate CHECK (admission_rate IS NULL OR admission_rate BETWEEN 0 AND 1),
  CONSTRAINT chk_completion_rate CHECK (completion_rate_4yr IS NULL OR completion_rate_4yr BETWEEN 0 AND 1)
);

CREATE TABLE IF NOT EXISTS field (
  cip4 CHAR(4) PRIMARY KEY,
  title VARCHAR(500) NOT NULL
);

CREATE TABLE IF NOT EXISTS credential_level (
  cred_level TINYINT PRIMARY KEY,
  label VARCHAR(120) NOT NULL
);

CREATE TABLE IF NOT EXISTS program (
  program_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  unitid INT NOT NULL,
  cip4 CHAR(4) NOT NULL,
  cred_level TINYINT NOT NULL,
  graduates INT,
  median_debt DECIMAL(12,2),
  earnings_count_1yr INT,
  median_earnings_1yr DECIMAL(12,2),
  median_earnings_4yr DECIMAL(12,2),
  median_earnings_5yr DECIMAL(12,2),
  CONSTRAINT uq_program_natural UNIQUE (unitid, cip4, cred_level),
  INDEX idx_program_fk_cip4 (cip4),
  INDEX idx_program_fk_cred_level (cred_level),
  CONSTRAINT fk_program_institution FOREIGN KEY (unitid) REFERENCES institution(unitid),
  CONSTRAINT fk_program_field FOREIGN KEY (cip4) REFERENCES field(cip4),
  CONSTRAINT fk_program_credential FOREIGN KEY (cred_level) REFERENCES credential_level(cred_level)
);

-- Load order (parents first): state, ownership, institution, institution_year,
-- field, credential_level, program. Final production indexes: 02_final_indexes.sql.
