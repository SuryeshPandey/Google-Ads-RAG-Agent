"""
Remove all Google Ads data for a single client from Postgres
-----------------------------------------------------------
• Triggered automatically when a client is removed
• Deletes ALL historical data for that client
• Safe, idempotent, background-friendly
"""

import argparse
import psycopg2

# =====================================================
# DB CONFIG
# =====================================================

DB_CONFIG = {
    "dbname": "google_ads_data",
    "user": "suryeshpandey",
    "password": "",
    "host": "127.0.0.1",
    "port": 5432,
}

# =====================================================
# TABLES TO CLEAN
# =====================================================

TABLES = [
    "google_ads_campaign_performance",
    "google_ads_product_performance",
    "google_ads_keyword_performance",
    "google_ads_auction_insights",
    "google_ads_search_term_performance",
    "google_ads_network_placement_performance",
    "google_ads_asset_group_performance",
    "google_ads_ad_creative_performance",
    "google_ads_campaign_settings",
]

# =====================================================
# ARGUMENTS
# =====================================================

def parse_args():
    parser = argparse.ArgumentParser(
        description="Remove all Google Ads data for a client"
    )
    parser.add_argument(
        "--ads-account-id",
        required=True,
        help="Google Ads account ID to delete",
    )
    return parser.parse_args()

# =====================================================
# MAIN DELETE LOGIC
# =====================================================

def remove_client_data(ads_account_id: str):
    print("\n==============================")
    print("🗑️  REMOVING CLIENT DATA")
    print("==============================")
    print(f"Ads Account ID: {ads_account_id}")
    print("==============================\n")

    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    try:
        for table in TABLES:
            cur.execute(
                f"DELETE FROM {table} WHERE ads_account_id = %s",
                (ads_account_id,),
            )
            print(
                f"🧹 {table}: {cur.rowcount} rows deleted",
                flush=True,
            )

        conn.commit()
        print("\n✅ Client data removal completed successfully\n")

    except Exception as e:
        conn.rollback()
        print(f"\n❌ Failed to remove client data: {e}")
        raise

    finally:
        cur.close()
        conn.close()

# =====================================================
# ENTRYPOINT
# =====================================================

if __name__ == "__main__":
    args = parse_args()
    remove_client_data(args.ads_account_id)
