#!/bin/bash
set -e

echo "Waiting for Flink JobManager REST API..."
until curl -sf http://flink-jobmanager:8081/overview > /dev/null 2>&1; do
    sleep 3
done
echo "Flink JobManager is ready."

echo "Waiting for Kafka..."
until echo > /dev/tcp/kafka/29092 2>/dev/null; do
    sleep 2
done
echo "Kafka is ready."

echo "Waiting for PostgreSQL..."
until echo > /dev/tcp/postgres/5432 2>/dev/null; do
    sleep 2
done
echo "PostgreSQL is ready."

sleep 5

echo "Submitting Flink SQL jobs..."
/opt/flink/bin/sql-client.sh \
    -Drest.address=flink-jobmanager \
    -Drest.port=8081 \
    -f /opt/flink-sql/job.sql

echo "Flink SQL jobs submitted."
