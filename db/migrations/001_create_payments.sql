CREATE TABLE payments (
  id VARCHAR(14) PRIMARY KEY,
  amount BIGINT NOT NULL,
  currency CHAR(3) NOT NULL
);
