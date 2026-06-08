-- Flink SQL streaming pipeline: Kafka -> PostgreSQL

SET 'pipeline.name' = 'TopSale Pipeline';
SET 'restart-strategy.type' = 'fixed-delay';
SET 'restart-strategy.fixed-delay.attempts' = '100';
SET 'restart-strategy.fixed-delay.delay' = '10s';

CREATE TABLE sales_events (
    trace_id STRING,
    event_time TIMESTAMP(3),
    category STRING,
    product_name STRING,
    quantity INT,
    unit_price DECIMAL(12,2),
    total_amount DECIMAL(14,2),
    WATERMARK FOR event_time AS event_time - INTERVAL '30' SECOND
) WITH (
    'connector' = 'kafka',
    'topic' = 'sales-events',
    'properties.bootstrap.servers' = 'kafka:29092',
    'properties.group.id' = 'flink-sql-consumer',
    'scan.startup.mode' = 'earliest-offset',
    'format' = 'json',
    'json.timestamp-format.standard' = 'ISO-8601'
);

CREATE TABLE sales_sink (
    trace_id STRING,
    event_time TIMESTAMP(3),
    category STRING,
    product_name STRING,
    quantity INT,
    unit_price DECIMAL(12,2),
    total_amount DECIMAL(14,2),
    ingested_at TIMESTAMP(3)
) WITH (
    'connector' = 'jdbc',
    'url' = 'jdbc:postgresql://postgres:5432/topsale',
    'table-name' = 'sales',
    'username' = 'topsale',
    'password' = 'topsale',
    'sink.buffer-flush.max-rows' = '500',
    'sink.buffer-flush.interval' = '5s'
);

CREATE TABLE stream_rollups_sink (
    window_type STRING,
    window_start TIMESTAMP(3),
    category STRING,
    total_revenue DECIMAL(12,2),
    total_quantity INT,
    transaction_count BIGINT,
    updated_at TIMESTAMP(3),
    PRIMARY KEY (window_type, window_start, category) NOT ENFORCED
) WITH (
    'connector' = 'jdbc',
    'url' = 'jdbc:postgresql://postgres:5432/topsale',
    'table-name' = 'stream_rollups',
    'username' = 'topsale',
    'password' = 'topsale',
    'sink.buffer-flush.max-rows' = '100',
    'sink.buffer-flush.interval' = '10s'
);

EXECUTE STATEMENT SET BEGIN

INSERT INTO sales_sink
SELECT
    trace_id,
    event_time,
    category,
    product_name,
    quantity,
    unit_price,
    total_amount,
    NOW()
FROM sales_events;

INSERT INTO stream_rollups_sink
SELECT
    'hour' AS window_type,
    TUMBLE_START(event_time, INTERVAL '1' HOUR) AS window_start,
    category,
    SUM(total_amount) AS total_revenue,
    SUM(quantity) AS total_quantity,
    COUNT(*) AS transaction_count,
    NOW() AS updated_at
FROM sales_events
GROUP BY TUMBLE(event_time, INTERVAL '1' HOUR), category;

END;
