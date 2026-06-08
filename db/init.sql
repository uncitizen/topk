CREATE TABLE IF NOT EXISTS sales (
    id BIGSERIAL PRIMARY KEY,
    trace_id VARCHAR(36),
    event_time TIMESTAMP NOT NULL,
    category VARCHAR(64) NOT NULL,
    product_name VARCHAR(128) NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 0,
    unit_price NUMERIC(12,2) NOT NULL DEFAULT 0,
    total_amount NUMERIC(14,2) DEFAULT 0,
    ingested_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_sales_time ON sales(event_time);
CREATE INDEX IF NOT EXISTS idx_sales_category_time ON sales(category, event_time);
CREATE INDEX IF NOT EXISTS idx_sales_trace ON sales(trace_id);

CREATE TABLE IF NOT EXISTS stream_rollups (
    window_type VARCHAR(16) NOT NULL,
    window_start TIMESTAMP NOT NULL,
    category VARCHAR(64) NOT NULL,
    total_revenue NUMERIC(12,2) DEFAULT 0,
    total_quantity INTEGER DEFAULT 0,
    transaction_count INTEGER DEFAULT 0,
    updated_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (window_type, window_start, category)
);

CREATE TABLE IF NOT EXISTS batch_rollups (
    window_type VARCHAR(16) NOT NULL,
    window_start TIMESTAMP NOT NULL,
    category VARCHAR(64) NOT NULL,
    total_revenue NUMERIC(12,2) DEFAULT 0,
    total_quantity INTEGER DEFAULT 0,
    transaction_count INTEGER DEFAULT 0,
    updated_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (window_type, window_start, category)
);

CREATE TABLE IF NOT EXISTS merged_rollups (
    window_type VARCHAR(16) NOT NULL,
    window_start TIMESTAMP NOT NULL,
    category VARCHAR(64) NOT NULL,
    total_revenue NUMERIC(12,2) DEFAULT 0,
    total_quantity INTEGER DEFAULT 0,
    transaction_count INTEGER DEFAULT 0,
    source VARCHAR(8) NOT NULL DEFAULT 'stream',
    updated_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (window_type, window_start, category)
);

CREATE TABLE IF NOT EXISTS product_rollups (
    window_type VARCHAR(16) NOT NULL,
    window_start TIMESTAMP NOT NULL,
    category VARCHAR(64) NOT NULL,
    product_name VARCHAR(128) NOT NULL,
    total_revenue NUMERIC(12,2) DEFAULT 0,
    total_quantity INTEGER DEFAULT 0,
    transaction_count INTEGER DEFAULT 0,
    avg_unit_price NUMERIC(10,2) DEFAULT 0,
    updated_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (window_type, window_start, category, product_name)
);

CREATE TABLE IF NOT EXISTS event_trace (
    id BIGSERIAL PRIMARY KEY,
    trace_id VARCHAR(36) NOT NULL,
    stage VARCHAR(32) NOT NULL,
    ts TIMESTAMP DEFAULT NOW(),
    details JSONB
);
CREATE INDEX IF NOT EXISTS idx_trace_id ON event_trace(trace_id);
