CREATE TABLE refunds (
  id VARCHAR(14) PRIMARY KEY,
  payment_id VARCHAR(14) NOT NULL REFERENCES payments (id),
  amount BIGINT NOT NULL
);

ALTER TABLE payments ADD COLUMN status VARCHAR(16) NOT NULL DEFAULT 'created';
CREATE INDEX payments_status_idx ON payments (status);
