"""
Sales event producer: generates realistic sale events and publishes to Kafka.
- Backfill mode: rapidly generates 2 years of historical data
- Live mode: generates events every 0.5-2 seconds
"""

import json
import math
import os
import random
import time
import uuid
from datetime import datetime, timedelta
from threading import Thread

from confluent_kafka import Producer as KafkaProducer
from prometheus_client import Counter, Histogram, start_http_server

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "kafka:29092")
TOPIC = os.getenv("KAFKA_TOPIC", "sales-events")
BACKFILL_DAYS = int(os.getenv("BACKFILL_DAYS", "730"))

events_produced = Counter("producer_events_total", "Total events produced", ["mode"])
produce_latency = Histogram("producer_latency_seconds", "Kafka produce latency")

CATEGORIES = {
    "Electronics": {
        "base": 2800, "growth": 0.0004, "weekend_boost": 1.35,
        "products": [
            ("Wireless Earbuds", 29.99), ("USB-C Hub", 45.99), ("Bluetooth Speaker", 79.99),
            ("Webcam HD", 64.99), ("Portable Charger", 24.99), ("Mechanical Keyboard", 89.99),
            ("Monitor Stand", 39.99),
        ],
    },
    "Clothing": {
        "base": 2200, "growth": 0.0003, "weekend_boost": 1.45,
        "products": [
            ("Cotton T-Shirt", 19.99), ("Denim Jeans", 49.99), ("Hoodie", 39.99),
            ("Running Shoes", 74.99), ("Baseball Cap", 14.99), ("Wool Socks 3-Pack", 12.99),
        ],
    },
    "Food & Beverage": {
        "base": 3200, "growth": 0.0002, "weekend_boost": 1.15,
        "products": [
            ("Organic Coffee Beans", 14.99), ("Protein Bars 12-Pack", 24.99),
            ("Olive Oil Premium", 18.99), ("Trail Mix Bag", 9.99),
            ("Matcha Powder", 22.99), ("Honey Raw 16oz", 11.99),
        ],
    },
    "Home & Garden": {
        "base": 1800, "growth": 0.0003, "weekend_boost": 1.50,
        "products": [
            ("LED Desk Lamp", 34.99), ("Plant Pot Ceramic", 19.99), ("Throw Blanket", 29.99),
            ("Candle Set", 24.99), ("Wall Shelf", 44.99), ("Door Mat", 22.99),
        ],
    },
    "Health & Beauty": {
        "base": 1900, "growth": 0.0005, "weekend_boost": 1.20,
        "products": [
            ("Vitamin D Supplements", 15.99), ("Face Moisturizer", 22.99),
            ("Essential Oil Set", 28.99), ("Yoga Mat", 34.99),
            ("Resistance Bands", 19.99), ("Sunscreen SPF50", 12.99),
        ],
    },
    "Sports & Outdoors": {
        "base": 1500, "growth": 0.0003, "weekend_boost": 1.55,
        "products": [
            ("Water Bottle 32oz", 24.99), ("Hiking Backpack", 59.99),
            ("Camping Lantern", 29.99), ("Fishing Lure Set", 18.99),
            ("Jump Rope", 14.99), ("Bike Light Set", 22.99),
        ],
    },
    "Books & Media": {
        "base": 1200, "growth": 0.0001, "weekend_boost": 1.25,
        "products": [
            ("Bestseller Novel", 16.99), ("Cookbook", 24.99), ("Journal Notebook", 12.99),
            ("Art Print Set", 29.99), ("Puzzle 1000pc", 19.99), ("Board Game", 34.99),
        ],
    },
    "Office Supplies": {
        "base": 1600, "growth": 0.0002, "weekend_boost": 0.60,
        "products": [
            ("Ballpoint Pens 10-Pack", 8.99), ("Sticky Notes Bundle", 6.99),
            ("Desk Organizer", 27.99), ("Whiteboard Markers", 11.99),
            ("Filing Folders 50ct", 14.99), ("Stapler Heavy Duty", 18.99),
        ],
    },
}

MONTHLY_SEASONALITY = {
    1: 0.75, 2: 0.78, 3: 0.88, 4: 0.92, 5: 0.95, 6: 1.00,
    7: 1.02, 8: 0.98, 9: 0.93, 10: 1.05, 11: 1.25, 12: 1.45,
}


def make_event(cat_name: str, cat_cfg: dict, event_time: datetime, day_count: int) -> dict:
    base = cat_cfg["base"]
    growth = 1.0 + cat_cfg["growth"] * day_count
    is_weekend = event_time.weekday() >= 5
    weekend_mult = cat_cfg["weekend_boost"] if is_weekend else 1.0
    month_factor = MONTHLY_SEASONALITY[event_time.month]

    daily_target = base * growth * month_factor * weekend_mult
    noise = random.gauss(1.0, 0.12)
    daily_target *= max(noise, 0.3)

    if event_time.month == 11 and 24 <= event_time.day <= 28:
        daily_target *= random.uniform(1.8, 2.5)

    events = []
    remaining = daily_target
    while remaining > 0:
        product_name, unit_price = random.choice(cat_cfg["products"])
        max_qty = max(1, int(remaining / unit_price))
        qty = random.randint(1, min(max_qty, 15))
        total = round(qty * unit_price, 2)

        hour = random.randint(8, 21)
        minute = random.randint(0, 59)
        second = random.randint(0, 59)
        ts = event_time.replace(hour=hour, minute=minute, second=second)

        events.append({
            "trace_id": str(uuid.uuid4()),
            "event_time": ts.isoformat(),
            "category": cat_name,
            "product_name": product_name,
            "quantity": qty,
            "unit_price": float(unit_price),
            "total_amount": total,
        })
        remaining -= total

    return events


def delivery_callback(err, msg):
    if err:
        print(f"Delivery failed: {err}")


def wait_for_kafka(producer_conf):
    print(f"Waiting for Kafka at {KAFKA_BOOTSTRAP}...")
    while True:
        try:
            p = KafkaProducer(producer_conf)
            p.list_topics(timeout=5)
            p.flush()
            print("Kafka is ready.")
            return
        except Exception:
            time.sleep(2)


def run_backfill(producer):
    random.seed(42)
    end_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    start_date = end_date - timedelta(days=BACKFILL_DAYS)
    current = start_date
    day_count = 0
    total = 0

    print(f"Backfilling {BACKFILL_DAYS} days from {start_date.date()} to {end_date.date()}...")

    while current < end_date:
        for cat_name, cat_cfg in CATEGORIES.items():
            day_events = make_event(cat_name, cat_cfg, current, day_count)
            for event in day_events:
                producer.produce(
                    TOPIC,
                    key=event["category"],
                    value=json.dumps(event),
                    callback=delivery_callback,
                )
                total += 1
                if total % 5000 == 0:
                    producer.flush()
                    events_produced.labels(mode="backfill").inc(5000)

        day_count += 1
        current += timedelta(days=1)

        if day_count % 30 == 0:
            producer.flush()
            print(f"  Backfilled {day_count} days, {total} events...")

    producer.flush()
    events_produced.labels(mode="backfill").inc(total % 5000)
    print(f"Backfill complete: {total} events over {day_count} days.")


def run_live(producer):
    random.seed()
    print("Entering live mode: generating events in real-time...")
    day_count = BACKFILL_DAYS

    while True:
        now = datetime.now()
        cat_name = random.choice(list(CATEGORIES.keys()))
        cat_cfg = CATEGORIES[cat_name]
        product_name, unit_price = random.choice(cat_cfg["products"])
        qty = random.randint(1, 10)
        total = round(qty * unit_price, 2)

        event = {
            "trace_id": str(uuid.uuid4()),
            "event_time": now.isoformat(),
            "category": cat_name,
            "product_name": product_name,
            "quantity": qty,
            "unit_price": float(unit_price),
            "total_amount": total,
        }

        with produce_latency.time():
            producer.produce(
                TOPIC,
                key=event["category"],
                value=json.dumps(event),
                callback=delivery_callback,
            )
            producer.flush()

        events_produced.labels(mode="live").inc()
        delay = random.uniform(0.3, 1.5)
        time.sleep(delay)


def main():
    start_http_server(9090)
    print("Prometheus metrics server on :9090")

    conf = {
        "bootstrap.servers": KAFKA_BOOTSTRAP,
        "client.id": "sales-producer",
        "acks": "all",
    }

    wait_for_kafka(conf)
    producer = KafkaProducer(conf)

    run_backfill(producer)
    run_live(producer)


if __name__ == "__main__":
    main()
