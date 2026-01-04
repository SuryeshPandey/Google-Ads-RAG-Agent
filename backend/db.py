# backend/db.py

import os
import psycopg2
from psycopg2.extras import RealDictCursor

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://suryeshpandey@localhost:5432/google_ads_data"
)

def get_conn():
    return psycopg2.connect(DATABASE_URL)

def insert_chat_message(
    *,
    user_id: str,
    session_id: str,
    role: str,
    content: str,
):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO user_chat_messages
                (user_id, session_id, role, content)
                VALUES (%s, %s, %s, %s)
                """,
                (user_id, session_id, role, content),
            )
            conn.commit()
    finally:
        conn.close()
