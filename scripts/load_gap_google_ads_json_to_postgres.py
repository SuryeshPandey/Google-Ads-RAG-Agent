import os
import json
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

# GAP FILE IDENTIFIER (STRICT)
GAP_SUFFIX = "_2025-12-28_to_2026-01-04.json"

# =====================================================
# FILE PREFIX → TABLE MAPPING
# (EXACT MATCH WITH YOUR PROVIDED SCHEMA)
# =====================================================

FILE_SPECS = {
    "CampaignPerformance": {
        "table": "google_ads_campaign_performance",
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
        "columns": [
            "client_name", "ads_account_id", "currency_code", "date",
            "campaign_id", "campaign_name",
            "impression_share", "lost_is_budget",
            "lost_is_rank", "top_is", "abs_top_is",
        ],
    },

    "SearchTermPerformance": {
        "table": "google_ads_search_term_performance",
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


def insert_rows(cur, table: str, columns: List[str], rows: List[Dict[str, Any]]):
    if not rows:
        print("    → No rows to insert.")
        return

    values = [tuple(r.get(col) for col in columns) for r in rows]
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES %s"

    execute_values(cur, sql, values)
    print(f"    → Inserted {len(values)} rows into {table}")

# =====================================================
# MAIN PROCESS
# =====================================================

def process_client_folder(cur, client_dir: str):
    print(f"\n==============================")
    print(f"📁 Client folder: {client_dir}")
    print("==============================")

    for filename in sorted(os.listdir(client_dir)):
        if not filename.endswith(GAP_SUFFIX):
            continue

        for prefix, spec in FILE_SPECS.items():
            if not filename.startswith(prefix):
                continue

            file_path = os.path.join(client_dir, filename)
            print(f"\n  📄 Loading GAP file: {filename}")

            rows = load_json(file_path)
            if not rows:
                print("    → Empty JSON, skipping.")
                continue

            insert_rows(cur, spec["table"], spec["columns"], rows)

# =====================================================
# ENTRYPOINT
# =====================================================

def main():
    print("🔐 Connecting to PostgreSQL...")
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    try:
        for client_name in sorted(os.listdir(ROOT_DIR)):
            client_dir = os.path.join(ROOT_DIR, client_name)
            if not os.path.isdir(client_dir):
                continue

            process_client_folder(cur, client_dir)
            conn.commit()
            print(f"✅ Commit complete for client: {client_name}")

    except Exception as e:
        print("\n❌ ERROR — Rolling back!")
        conn.rollback()
        raise e

    finally:
        cur.close()
        conn.close()
        print("\n🎉 GAP load completed successfully.")

if __name__ == "__main__":
    main()
