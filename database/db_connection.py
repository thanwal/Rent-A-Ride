# database/db_connection.py
import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
import redis
from config import Config

# Initialize Redis Client (decode_responses=True returns strings instead of bytes)
redis_client = redis.Redis(
    host=Config.REDIS_HOST,
    port=Config.REDIS_PORT,
    db=Config.REDIS_DB,
    decode_responses=True
)

@contextmanager
def get_db_cursor(commit=False):
    """Context manager for safe PostgreSQL connections with automatic rollback on error."""
    conn = psycopg2.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        dbname=Config.DB_NAME,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD
    )
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()
        conn.close()