import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

PG_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://topsale:topsale@postgres:5432/topsale",
)

engine = create_engine(PG_URL, pool_size=5, max_overflow=10)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
