"""
Daily Google Ads ETL Runner
---------------------------
• Runs daily via cron (10:00 AM local time)
• Fetches ONLY yesterday’s FULL day
• Loads into Postgres (append-only)
• Enforces rolling 180-day retention (INSIDE loader)
• Deletes JSONs ONLY after successful load
"""

import os
import sys
from datetime import datetime, timedelta, date
import psycopg2

# =====================================================
# START LOG (CRITICAL FOR CRON DEBUGGING)
# =====================================================

print(f"\n🚀 Cron run started at {datetime.now().isoformat()}", flush=True)

# =====================================================
# DATABASE CONFIG
# =====================================================

DB_CONFIG = {
    "dbname": "google_ads_data",
    "user": "suryeshpandey",
    "password": "",
    "host": "127.0.0.1",
    "port": 5432,
}

# =====================================================
# PATH BOOTSTRAP (CRON SAFE)
# =====================================================

BASE_DIR = "/Users/suryeshpandey/Per4mence_guru/Ad-Manager/google_ads_api_project/scripts"
sys.path.append(BASE_DIR)

# =====================================================
# IMPORT PROVEN PIPELINE COMPONENTS
# =====================================================

from extract_gap_2025_12_06_to_21 import (
    extract_for_date_range,
    OUTPUT_ROOT,
)

# ✅ IMPORTANT: use GENERIC rolling loader (NOT gap loader)
from load_google_ads_json_to_postgres import main as load_to_postgres

# =====================================================
# DATE HELPERS
# =====================================================

def get_latest_loaded_date():
    """
    Returns the latest date present in DB.
    Uses campaign table as the canonical reference.
    """
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    cur.execute("SELECT MAX(date) FROM google_ads_campaign_performance")
    latest = cur.fetchone()[0]

    cur.close()
    conn.close()

    return latest


def get_yesterday_to_process():
    """
    Determines whether a FULL new day is available.
    Returns YYYY-MM-DD string or None.
    """
    latest_loaded = get_latest_loaded_date()
    today = date.today()

    if latest_loaded is None:
        raise RuntimeError(
            "❌ No data in DB. Initial backfill must be completed first."
        )

    expected_next = latest_loaded + timedelta(days=1)

    if expected_next >= today:
        print(
            f"⏭️ No new full day available. "
            f"Latest loaded = {latest_loaded}, today = {today}",
            flush=True,
        )
        return None

    return expected_next.strftime("%Y-%m-%d")

# =====================================================
# JSON CLEANUP (POST-LOAD ONLY)
# =====================================================

def cleanup_jsons_for_date(date_str: str):
    """
    Deletes JSONs corresponding to the processed date.
    Runs ONLY after successful load.
    """
    print(
        f"\n🧹 Cleaning up JSONs for processed date = {date_str}",
        flush=True,
    )

    for client in os.listdir(OUTPUT_ROOT):
        client_dir = os.path.join(OUTPUT_ROOT, client)
        if not os.path.isdir(client_dir):
            continue

        for fname in os.listdir(client_dir):
            if date_str in fname:
                path = os.path.join(client_dir, fname)
                try:
                    os.remove(path)
                    print(f"🗑️ Deleted {path}", flush=True)
                except Exception as e:
                    print(
                        f"⚠️ Could not delete {path}: {e}",
                        flush=True,
                    )

# =====================================================
# MAIN PIPELINE
# =====================================================

def main():
    print("\n==============================")
    print("🚀 DAILY GOOGLE ADS ETL RUNNER")
    print("==============================", flush=True)

    date_str = get_yesterday_to_process()

    if not date_str:
        print("✅ Exiting safely. Nothing to process.", flush=True)
        return

    print(f"📅 Processing date: {date_str}", flush=True)

    # -------------------------------------------------
    # STEP 1: EXTRACT
    # -------------------------------------------------
    print("\n📡 STEP 1: Extracting data", flush=True)

    try:
        extract_for_date_range(date_str, date_str)
    except KeyboardInterrupt:
        print("⛔ Manual interrupt detected. Exiting.", flush=True)
        raise
    except Exception as e:
        print(f"❌ Extraction failed: {e}", flush=True)
        return

    # -------------------------------------------------
    # STEP 2: LOAD (WITH ROLLING RETENTION)
    # -------------------------------------------------
    print("\n🗄️ STEP 2: Loading into Postgres", flush=True)

    try:
        load_to_postgres()
    except Exception as e:
        print(
            f"❌ Load failed. JSONs preserved. Error: {e}",
            flush=True,
        )
        return

    # -------------------------------------------------
    # STEP 3: CLEANUP JSON FILES
    # -------------------------------------------------
    cleanup_jsons_for_date(date_str)

    print(
        "\n🎉 DAILY GOOGLE ADS PIPELINE COMPLETED SUCCESSFULLY",
        flush=True,
    )

# =====================================================
# ENTRYPOINT
# =====================================================

if __name__ == "__main__":
    main()
