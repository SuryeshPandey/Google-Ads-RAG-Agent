# backend/routers/history.py
from fastapi import APIRouter, Depends
from backend.auth_google import verify_google_token
import psycopg2
import os

router = APIRouter(prefix="/api", tags=["history"])

def get_db():
    return psycopg2.connect(
        dbname="google_ads_data",
        user="suryeshpandey",
        host="localhost"
    )

@router.get("/chat/history")
def get_chat_history(user=Depends(verify_google_token)):
    from fastapi import HTTPException

    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")


    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        SELECT session_id, role, content, created_at
        FROM user_chat_messages
        WHERE user_id = %s
        ORDER BY created_at ASC
    """, (user["user_id"],))

    rows = cur.fetchall()
    cur.close()
    conn.close()

    sessions = {}
    latest_session = None
    latest_ts = None

    for session_id, role, content, created_at in rows:
        if session_id not in sessions:
            sessions[session_id] = {
                "name": f"Session {len(sessions) + 1}",
                "messages": [],
            }

        sessions[session_id]["messages"].append({
            "role": role,
            "content": content,
            "created_at": created_at.isoformat(),
        })

        if not latest_ts or created_at > latest_ts:
            latest_ts = created_at
            latest_session = session_id

    return {
        "sessions": sessions,
        "latest_session_id": latest_session,
    }
