"""
One-time 6-month backfill for a SINGLE newly added client
--------------------------------------------------------
• Triggered automatically after Add Client
• Fetches last 180 days (from yesterday)
• Loads into Postgres using rolling-retention loader
• Deletes JSONs ONLY after successful load
• Safe if no data exists
"""

import argparse
import os
import shutil
from datetime import date, timedelta

from extract_gap_2025_12_06_to_21 import (
    extract_for_date_range,
    OUTPUT_ROOT,
    slugify,
    CLIENTS,
)

from load_google_ads_json_to_postgres import main as load_to_postgres

# =====================================================
# ARGUMENT PARSING
# =====================================================

def parse_args():
    parser = argparse.ArgumentParser(
        description="Backfill last 180 days for a single Google Ads client"
    )
    parser.add_argument("--client-name", required=True)
    parser.add_argument("--ads-account-id", required=True)
    return parser.parse_args()

# =====================================================
# JSON CLEANUP (POST-LOAD ONLY)
# =====================================================

def cleanup_client_jsons(client_slug: str):
    client_dir = os.path.join(OUTPUT_ROOT, client_slug)
    if os.path.isdir(client_dir):
        print(f"🧹 Deleting JSON directory: {client_dir}")
        shutil.rmtree(client_dir)
        print("✅ JSON cleanup completed")

# =====================================================
# MAIN BACKFILL
# =====================================================

def backfill_single_client(client_name: str, ads_account_id: str):
    # ---- 180-day window (inclusive) ----
    yesterday = date.today() - timedelta(days=1)
    start_date = yesterday - timedelta(days=179)

    start_str = start_date.strftime("%Y-%m-%d")
    end_str = yesterday.strftime("%Y-%m-%d")

    print("\n==============================")
    print("🚀 SINGLE CLIENT 180-DAY BACKFILL")
    print("==============================")
    print(f"Client Name    : {client_name}")
    print(f"Ads Account ID : {ads_account_id}")
    print(f"Date Range     : {start_str} → {end_str}")
    print("==============================\n")

    # ---- isolate extractor to single client ----
    original_clients = CLIENTS.copy()
    CLIENTS.clear()
    CLIENTS.append(
        {
            "client_name": client_name,
            "ads_account_id": ads_account_id,
        }
    )

    try:
        # STEP 1: EXTRACT
        extract_for_date_range(start_str, end_str)

        # STEP 2: LOAD (rolling retention enforced here)
        load_to_postgres()

        # STEP 3: CLEANUP JSONs
        client_slug = slugify(client_name)
        cleanup_client_jsons(client_slug)

        print(f"\n✅ Backfill completed successfully for {client_name}\n")

    except Exception as e:
        print(f"❌ Backfill failed: {e}")

    finally:
        # restore global state
        CLIENTS[:] = original_clients

# =====================================================
# ENTRYPOINT
# =====================================================

if __name__ == "__main__":
    args = parse_args()
    backfill_single_client(
        client_name=args.client_name,
        ads_account_id=args.ads_account_id,
    )
