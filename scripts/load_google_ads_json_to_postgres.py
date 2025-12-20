import os
import json
from typing import List, Dict, Any, Tuple

import psycopg2
from psycopg2.extras import execute_values

# =====================================================
# CONFIG
# =====================================================

ROOT_DIR = "/Users/suryeshpandey/Downloads/all_clients_data_google_analytics/clients/google_ads_data"

DB_CONFIG = {
    "dbname": "google_ads_data",
    "user": "suryeshpandey",
    "password": "",  # peer auth
    "host": "127.0.0.1",
    "port": 5432,
}

# =====================================================
# FILE PREFIX → TABLE MAPPING
# =====================================================
# Now filenames may be:
#  - CampaignPerformance_Last180Days.json
#  - CampaignPerformance_Last7Days.json
#  - CampaignPerformance_2025-12-01.json
# So we match only by prefix, not full filename.

FILE_SPECS: Dict[str, Dict[str, Any]] = {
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

def load_json_file(path: str) -> List[Dict[str, Any]]:
    with open(path, "r") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def delete_existing_rows(cur, table: str, rows: List[Dict[str, Any]], has_date: bool):
    if not rows:
        return

    ads_account_id = rows[0].get("ads_account_id")

    if has_date:
        dates = sorted({r.get("date") for r in rows if r.get("date")})
        if not dates:
            return

        min_date, max_date = dates[0], dates[-1]

        print(f"    → Delete {table} for account {ads_account_id}, {min_date} → {max_date}")

        cur.execute(
            f"DELETE FROM {table} WHERE ads_account_id = %s AND date BETWEEN %s AND %s",
            (ads_account_id, min_date, max_date),
        )

    else:
        print(f"    → Delete settings for account {ads_account_id}")
        cur.execute(
            f"DELETE FROM {table} WHERE ads_account_id = %s",
            (ads_account_id,),
        )


def insert_rows(cur, table: str, columns: List[str], rows: List[Dict[str, Any]]):
    if not rows:
        print("    → No rows to insert.")
        return

    values = [tuple(r.get(col) for col in columns) for r in rows]

    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES %s"
    print(f"    → Insert {len(values)} rows → {table}")

    execute_values(cur, sql, values)


# =====================================================
# MAIN PROCESSING
# =====================================================

def process_client_folder(cur, client_folder: str):
    print(f"\n==============================")
    print(f"📁 Client folder: {client_folder}")
    print("==============================")

    for filename in os.listdir(client_folder):
        for prefix, spec in FILE_SPECS.items():
            if filename.startswith(prefix):   # <── NEW dynamic matching
                file_path = os.path.join(client_folder, filename)
                print(f"\n  📄 Found file: {filename}")

                rows = load_json_file(file_path)
                if not rows:
                    print("    → Empty JSON. Skip.")
                    continue

                delete_existing_rows(cur, spec["table"], rows, spec["has_date"])
                insert_rows(cur, spec["table"], spec["columns"], rows)



def main():
    print("🔐 Connecting to PostgreSQL…")
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    try:
        for entry in sorted(os.listdir(ROOT_DIR)):
            client_dir = os.path.join(ROOT_DIR, entry)
            if not os.path.isdir(client_dir):
                continue

            process_client_folder(cur, client_dir)
            conn.commit()
            print(f"\n✅ Commit complete for: {entry}")

    except Exception as e:
        print("\n❌ ERROR — Rolling back!")
        print(e)
        conn.rollback()

    finally:
        cur.close()
        conn.close()
        print("\n🎉 Done. Database updated successfully.")


if __name__ == "__main__":
    main()
