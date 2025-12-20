import json
import psycopg2
import os

DB_CONFIG = {
    "dbname": "marketing_data",
    "user": "suryeshpandey",
    "host": "localhost",
    "port": 5432
}

DATA_DIR = "/Users/suryeshpandey/Downloads/all_clients_data_google_analytics/clients/google_ads_data"

TABLE_MAP = {
    "CampaignPerformance": "google_ads_campaign_performance",
    "ProductPerformance": "google_ads_product_performance",
    "KeywordPerformance": "google_ads_keyword_performance",
    "AuctionInsights": "google_ads_auction_insights",
    "AudiencePerformance": "google_ads_audience_performance",
}

def insert_records(cur, table_name, records):
    if not records:
        print(f"⚠️ No records found for {table_name}")
        return
    cols = records[0].keys()
    col_list = ", ".join(cols)
    placeholders = ", ".join([f"%({c})s" for c in cols])
    query = f"INSERT INTO {table_name} ({col_list}) VALUES ({placeholders});"
    for record in records:
        cur.execute(query, record)
    print(f"✅ Inserted {len(records)} rows into {table_name}")

def main():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    for label, table in TABLE_MAP.items():
        filename = f"GoogleAds_6085841321_{label}_Last30Days.json"
        filepath = os.path.join(DATA_DIR, filename)
        if not os.path.exists(filepath):
            print(f"⚠️ File not found: {filename}")
            continue

        print(f"📥 Loading {filename} → {table}")
        with open(filepath, "r") as f:
            data = json.load(f)
        if isinstance(data, dict):  # some JSONs may have root wrapper
            data = data.get("data", [])
        insert_records(cur, table, data)
        conn.commit()

    cur.close()
    conn.close()
    print("🎯 All datasets inserted successfully into Postgres.")

if __name__ == "__main__":
    main()
