import csv
import os
import time
import logging
from datetime import datetime
from google.ads.googleads.client import GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException

# ======================== CONFIG =========================
CONFIG_PATH = "/Users/suryeshpandey/Downloads/secret/config/google-ads.yaml"
MCC_ID = "1510900633"
OUTPUT_DIR = "/Users/suryeshpandey/Downloads/google_ads_exports"
LOG_DIR = "/Users/suryeshpandey/Downloads/google_ads_logs"
DAYS_BACK = 30
SLEEP_TIME = 1
# =========================================================

# ✅ GAQL Query: Campaign × Date × Device
GAQL = f"""
  SELECT
    campaign.id,
    campaign.name,
    segments.date,
    segments.device,
    metrics.impressions,
    metrics.clicks,
    metrics.ctr,
    metrics.average_cpc,
    metrics.cost_micros,
    metrics.conversions,
    metrics.conversions_value,
    metrics.all_conversions,
    metrics.all_conversions_value
  FROM campaign
  WHERE segments.date DURING LAST_{DAYS_BACK}_DAYS
  ORDER BY segments.date
"""

# ------------------- LOGGING SETUP ------------------------

def setup_logging():
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR)
    log_file = os.path.join(
        LOG_DIR,
        f"google_ads_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    )
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )
    logging.info(f"🧾 Log file created at: {log_file}")

# ------------------- HELPERS ----------------------------

def ensure_dir(path: str):
    if not os.path.exists(path):
        os.makedirs(path)

def safe_cpc(value):
    """Normalize CPC: supports Money object, float, int, None."""
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if hasattr(value, "micros"):
        return value.micros / 1_000_000
    return 0.0

def safe_cost(value):
    """Convert micros to float safely."""
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value) / 1_000_000
    if hasattr(value, "micros"):
        return value.micros / 1_000_000
    return 0.0

# ------------------- ACCOUNT FETCH ----------------------

def fetch_active_leaf_accounts(client, mcc_id: str):
    """Return list of (account_id, name) for active child accounts."""
    service = client.get_service("GoogleAdsService")
    query = """
        SELECT
            customer_client.id,
            customer_client.descriptive_name,
            customer_client.manager,
            customer_client.status
        FROM customer_client
        WHERE customer_client.level = 1
    """
    accounts = []
    stream = service.search_stream(customer_id=mcc_id, query=query)
    for batch in stream:
        for row in batch.results:
            cc = row.customer_client
            if (not cc.manager) and cc.status.name == "ENABLED":
                accounts.append((str(cc.id), cc.descriptive_name or "Unnamed_Account"))
    return accounts

# ------------------- DATA FETCH -------------------------

def fetch_campaign_data(client, account_id: str):
    """Pull Campaign × Date × Device performance data."""
    service = client.get_service("GoogleAdsService")
    rows = []
    stream = service.search_stream(customer_id=account_id, query=GAQL)

    for batch in stream:
        for r in batch.results:
            cost = safe_cost(r.metrics.cost_micros)
            conv_value = r.metrics.conversions_value or 0.0
            all_conv_value = r.metrics.all_conversions_value or 0.0
            roas = (all_conv_value / cost) if cost > 0 else 0.0

            rows.append({
                "account_id": account_id,
                "campaign_id": r.campaign.id,
                "campaign_name": r.campaign.name,
                "date": r.segments.date,
                "device": r.segments.device.name,
                "impressions": r.metrics.impressions,
                "clicks": r.metrics.clicks,
                "ctr": r.metrics.ctr,
                "avg_cpc": safe_cpc(r.metrics.average_cpc),
                "cost": cost,
                "conversions": r.metrics.conversions,
                "conversion_value": conv_value,
                "all_conversions": r.metrics.all_conversions,
                "all_conversion_value": all_conv_value,
                "roas_total": roas
            })
    return rows

# ------------------- EXPORT -----------------------------

def export_account(client, acc_id: str, acc_name: str):
    rows = fetch_campaign_data(client, acc_id)
    if not rows:
        logging.warning(f"⚠️ No data for {acc_name} ({acc_id}) in last {DAYS_BACK} days")
        return

    ensure_dir(OUTPUT_DIR)
    safe_name = acc_name.replace(" ", "_").replace("/", "_")
    filename = f"{acc_id}_{safe_name}_campaign_device.csv"
    filepath = os.path.join(OUTPUT_DIR, filename)

    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    logging.info(f"✅ Exported {len(rows)} rows for {acc_name} ({acc_id}) → {filename}")

# ------------------- MAIN -------------------------------

def main():
    setup_logging()
    logging.info("🚀 Starting Campaign × Date × Device Export (Stable + Logs)")

    client = GoogleAdsClient.load_from_storage(CONFIG_PATH)
    accounts = fetch_active_leaf_accounts(client, MCC_ID)
    logging.info(f"📊 Active advertiser accounts found: {len(accounts)}")

    for acc_id, acc_name in accounts:
        try:
            export_account(client, acc_id, acc_name)
        except GoogleAdsException as ex:
            logging.error(f"❌ API error for {acc_id} ({acc_name})")
            for err in ex.failure.errors:
                logging.error(f"   - {err.message}")
        except Exception as e:
            logging.exception(f"❌ Unexpected error for {acc_id} ({acc_name}): {e}")
        time.sleep(SLEEP_TIME)

    logging.info(f"🏁 Export completed for {len(accounts)} active accounts.")

if __name__ == "__main__":
    main()
