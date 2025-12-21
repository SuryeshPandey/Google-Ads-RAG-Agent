import os
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any

import psycopg2
from psycopg2.extras import execute_values

# =====================================================
# CONFIG
# =====================================================

ROOT_DIR = "/Users/suryeshpandey/Downloads/all_clients_data_google_analytics/clients/google_ads_data"

DB_CONFIG = {
    "dbname": "google_ads_data",
    "user": "suryeshpandey",
    "password": "",
    "host": "127.0.0.1",
    "port": 5432,
}

# Rolling retention window
RETENTION_DAYS = 180
CUTOFF_DATE = (datetime.now() - timedelta(days=RETENTION_DAYS)).date().isoformat()

# =====================================================
# FILE PREFIX → TABLE MAPPING (UNCHANGED)
# =====================================================

FILE_SPECS = {
    "CampaignPerformance": {
        "table": "google_ads_campaign_performance",
        "has_date": True,
        "columns": [
            "client_name", "ads_account_id", "currency_code", "date",
            "campaign_id", "campaign_name", "device",
            "impressions", "clicks", "ctr", "avg_cpc",
            "cost_micros", "cost",
            "conversions", "conversion_value",
            "all_conversions", "all_conversion_value",
        ],
    },

    "ProductPerformance": {
        "table": "google_ads_product_performance",
        "has_date": True,
        "columns": [
            "client_name", "ads_account_id", "currency_code", "date",
            "campaign_id", "campaign_name",
            "product_id", "product_title", "product_type",
            "impressions", "clicks", "ctr",
            "cost_micros", "cost",
            "conversions", "conversion_value",
        ],
    },

    "KeywordPerformance": {
        "table": "google_ads_keyword_performance",
        "has_date": True,
        "columns": [
            "client_name", "ads_account_id", "currency_code", "date",
            "campaign_id", "campaign_name",
            "ad_group_id", "ad_group_name",
            "keyword_id", "keyword_text",
            "impressions", "clicks", "ctr",
            "cost_micros", "cost",
            "conversions", "conversion_value",
        ],
    },

    "AuctionInsights": {
        "table": "google_ads_auction_insights",
        "has_date": True,
        "columns": [
            "client_name", "ads_account_id", "currency_code", "date",
            "campaign_id", "campaign_name",
            "impression_share", "lost_is_budget",
            "lost_is_rank", "top_is", "abs_top_is",
        ],
    },

    "SearchTermPerformance": {
        "table": "google_ads_search_term_performance",
        "has_date": True,
        "columns": [
            "client_name", "ads_account_id", "currency_code", "date",
            "campaign_id", "campaign_name",
            "ad_group_id", "ad_group_name",
            "search_term",
            "impressions", "clicks", "ctr",
            "cost_micros", "cost",
            "conversions", "conversion_value",
        ],
    },

    "NetworkPlacementPerformance": {
        "table": "google_ads_network_placement_performance",
        "has_date": True,
        "columns": [
            "client_name", "ads_account_id", "currency_code", "date",
            "campaign_id", "campaign_name",
            "channel_type", "channel_sub_type", "ad_network_type",
            "impressions", "clicks", "ctr",
            "cost_micros", "cost",
            "conversions", "conversion_value",
        ],
    },

    "AssetGroupPerformance": {
        "table": "google_ads_asset_group_performance",
        "has_date": True,
        "columns": [
            "client_name", "ads_account_id", "currency_code", "date",
            "campaign_id", "campaign_name",
            "asset_group_id", "asset_group_name",
            "impressions", "clicks", "ctr",
            "cost_micros", "cost",
            "conversions", "conversion_value",
        ],
    },

    "AdCreativePerformance": {
        "table": "google_ads_ad_creative_performance",
        "has_date": True,
        "columns": [
            "client_name", "ads_account_id", "currency_code", "date",
            "campaign_id", "campaign_name",
            "ad_group_id", "ad_group_name",
            "ad_id", "ad_status", "ad_type", "ad_name",
            "impressions", "clicks", "ctr",
            "cost_micros", "cost",
            "conversions", "conversion_value",
        ],
    },

    "CampaignSettings": {
        "table": "google_ads_campaign_settings",
        "has_date": False,
        "columns": [
            "client_name", "ads_account_id", "currency_code",
            "campaign_id", "campaign_name", "campaign_status",
            "channel_type", "channel_sub_type",
            "bidding_strategy_type",
            "budget_micros", "budget",
        ],
    },
}

# =====================================================
# HELPERS
# =====================================================

def load_json(path: str) -> List[Dict[str, Any]]:
    with open(path, "r") as f:
        return json.load(f)


def delete_old_data(cur, table: str, ads_account_id: str):
    print(f"    → Deleting {table} rows older than {CUTOFF_DATE}")
    cur.execute(
        f"""
        DELETE FROM {table}
        WHERE ads_account_id = %s
          AND date < %s
        """,
        (ads_account_id, CUTOFF_DATE),
    )


def insert_rows(cur, table: str, columns: List[str], rows: List[Dict[str, Any]]):
    values = [tuple(r.get(col) for col in columns) for r in rows]
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES %s"
    execute_values(cur, sql, values)
    print(f"    → Inserted {len(values)} rows into {table}")


# =====================================================
# MAIN
# =====================================================

def main():
    print(f"🧹 Rolling retention: keeping last {RETENTION_DAYS} days")
    print(f"📅 Cutoff date: {CUTOFF_DATE}")

    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    try:
        for client in sorted(os.listdir(ROOT_DIR)):
            client_dir = os.path.join(ROOT_DIR, client)
            if not os.path.isdir(client_dir):
                continue

            print(f"\n📁 Client: {client}")

            for filename in os.listdir(client_dir):
                for prefix, spec in FILE_SPECS.items():
                    if not filename.startswith(prefix):
                        continue

                    path = os.path.join(client_dir, filename)
                    rows = load_json(path)
                    if not rows:
                        continue

                    ads_account_id = rows[0]["ads_account_id"]

                    if spec["has_date"]:
                        delete_old_data(cur, spec["table"], ads_account_id)

                    insert_rows(cur, spec["table"], spec["columns"], rows)

            conn.commit()
            print(f"✅ Commit done for {client}")

    except Exception as e:
        conn.rollback()
        raise e

    finally:
        cur.close()
        conn.close()
        print("\n🎉 Google Ads rolling 6-month load completed successfully.")


if __name__ == "__main__":
    main()
