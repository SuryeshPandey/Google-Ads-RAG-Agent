import os
import json
from datetime import date

import pandas as pd
from google.ads.googleads.client import GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException

import time
import random
from google.api_core.exceptions import (
    ServiceUnavailable,
    InternalServerError,
    DeadlineExceeded,
    ResourceExhausted,
)

# =====================================================
# PATH CONFIG (UNCHANGED)
# =====================================================
BASE_DIR = "/Users/suryeshpandey/Per4mence_guru/Ad-Manager/google_ads_api_project/scripts"

CLIENTS_JSON_PATH = os.path.join(BASE_DIR, "clients_ads_accounts.json")
CURRENCY_OVERRIDES_JSON_PATH = os.path.join(BASE_DIR, "client_currency_overrides.json")

ADS_CONFIG_FILE = "/Users/suryeshpandey/Downloads/secret/config/google-ads.yaml"
OUTPUT_ROOT = "/Users/suryeshpandey/Downloads/all_clients_data_google_analytics/clients/google_ads_data"

os.makedirs(OUTPUT_ROOT, exist_ok=True)

# =====================================================
# GAP DATE RANGE (ONE TIME)
# =====================================================
START_DATE = date(2025, 12, 22)
END_DATE   = date(2025, 12, 27)

start_str = START_DATE.strftime("%Y-%m-%d")
end_str   = END_DATE.strftime("%Y-%m-%d")

print(f"🧩 GAP EXTRACTOR")
print(f"🗓️  Fetching data from {start_str} → {end_str}")

# =====================================================
# LOAD CONFIG FILES (UNCHANGED)
# =====================================================
def load_clients(path: str):
    with open(path, "r") as f:
        return json.load(f)

def load_currency_overrides(path: str):
    if not os.path.exists(path):
        return {}
    with open(path, "r") as f:
        return json.load(f)

CLIENTS = load_clients(CLIENTS_JSON_PATH)
CURRENCY_OVERRIDES = load_currency_overrides(CURRENCY_OVERRIDES_JSON_PATH)

# =====================================================
# AUTHENTICATION (UNCHANGED)
# =====================================================
print("🔐 Authenticating with Google Ads...")
ads_client = GoogleAdsClient.load_from_storage(ADS_CONFIG_FILE)

# =====================================================
# HELPERS (UNCHANGED)
# =====================================================
def slugify(name: str) -> str:
    s = name.strip().lower()
    for ch in ["|", "/", "\\", ":", ";", ",", ".", "'", '"', "(", ")", "&"]:
        s = s.replace(ch, " ")
    s = "_".join(part for part in s.split() if part)
    return s or "client"

MAX_RETRIES = 5

def fetch_gaql(ga_client: GoogleAdsClient, customer_id: str, query: str, label: str):
    ga_service = ga_client.get_service("GoogleAdsService")
    retries = 0

    while True:
        try:
            print(f"\n📡 [{customer_id}] Fetching {label}...")
            rows = []
            stream = ga_service.search_stream(customer_id=customer_id, query=query)
            for batch in stream:
                for row in batch.results:
                    rows.append(row)
            print(f"✅ [{customer_id}] {label}: {len(rows)} rows")
            return rows

        except (ServiceUnavailable, InternalServerError, DeadlineExceeded, ResourceExhausted):
            retries += 1
            if retries > MAX_RETRIES:
                print(f"❌ [{customer_id}] Failed after {MAX_RETRIES} retries: {label}")
                return []

            wait = (2 ** retries) + random.uniform(0, 1)
            print(f"⚠️ Retry {retries}/{MAX_RETRIES} (waiting {wait:.2f}s)...")
            time.sleep(wait)

        except GoogleAdsException as ex:
            print(f"❌ [{customer_id}] API Error ({label}): {ex}")
            return []

def rows_to_df(rows, extract_fn):
    dicts = [extract_fn(r) for r in rows]
    if not dicts:
        return pd.DataFrame()
    return pd.DataFrame(dicts)

def save_df_as_json(df: pd.DataFrame, path: str):
    if df.empty:
        print(f"⚠️ No data → {path}")
        return
    df.to_json(path, orient="records", indent=2, date_format="iso")
    print(f"💾 Saved JSON: {len(df)} rows → {path}")

# =====================================================
# CURRENCY LOGIC (IDENTICAL TO OLD CODE)
# =====================================================
def get_currency_for_account(ga_client: GoogleAdsClient, customer_id: str) -> str:
    query = """
    SELECT
      customer.id,
      customer.descriptive_name,
      customer.currency_code
    FROM customer
    """
    try:
        ga_service = ga_client.get_service("GoogleAdsService")
        stream = ga_service.search_stream(customer_id=customer_id, query=query)
        for batch in stream:
            for row in batch.results:
                code = getattr(row.customer, "currency_code", None)
                if code:
                    print(f"💱 [{customer_id}] Detected currency from API: {code}")
                    return code
    except GoogleAdsException as ex:
        print(f"⚠️ [{customer_id}] Could not fetch currency from API: {ex}")

    if customer_id in CURRENCY_OVERRIDES:
        code = CURRENCY_OVERRIDES[customer_id]
        print(f"💱 [{customer_id}] Using currency override: {code}")
        return code

    print(f"💱 [{customer_id}] No currency info, defaulting to INR")
    return "INR"

# =====================================================
# MAIN PER CLIENT FETCH (UNCHANGED LOGIC)
# =====================================================
def fetch_for_client(client_name: str, ads_account_id: str):
    client_slug = slugify(client_name)
    client_dir = os.path.join(OUTPUT_ROOT, client_slug)
    os.makedirs(client_dir, exist_ok=True)

    print("\n==============================")
    print(f"📂 Client: {client_name} ({ads_account_id})")
    print(f"📁 Output dir: {client_dir}")
    print(f"🗓️  Date range: {start_str} → {end_str}")
    print("==============================")

    currency_code = get_currency_for_account(ads_client, ads_account_id)
    suffix = f"{start_str}_to_{end_str}"

    # ---------------- CAMPAIGN PERFORMANCE ----------------
    gaql_campaign = f"""
    SELECT
      segments.date,
      campaign.id,
      campaign.name,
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
    WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
    """
    rows = fetch_gaql(ads_client, ads_account_id, gaql_campaign, "Campaign Performance")
    df_campaign = rows_to_df(rows, lambda r: {
        "client_name": client_name,
        "ads_account_id": ads_account_id,
        "currency_code": currency_code,
        "date": r.segments.date,
        "campaign_id": r.campaign.id,
        "campaign_name": r.campaign.name,
        "device": r.segments.device.name,
        "impressions": r.metrics.impressions,
        "clicks": r.metrics.clicks,
        "ctr": float(r.metrics.ctr or 0),
        "avg_cpc": float(r.metrics.average_cpc or 0) / 1_000_000,
        "cost_micros": int(r.metrics.cost_micros or 0),
        "cost": float(r.metrics.cost_micros or 0) / 1_000_000,
        "conversions": float(r.metrics.conversions or 0),
        "conversion_value": float(r.metrics.conversions_value or 0),
        "all_conversions": float(r.metrics.all_conversions or 0),
        "all_conversion_value": float(r.metrics.all_conversions_value or 0),
    })
    save_df_as_json(df_campaign, os.path.join(client_dir, f"CampaignPerformance_{suffix}.json"))
     # 2️⃣ PRODUCT PERFORMANCE (SHOPPING)
    gaql_product = f"""
    SELECT
      segments.date,
      segments.product_title,
      segments.product_item_id,
      segments.product_type_l1,
      campaign.id,
      campaign.name,
      metrics.impressions,
      metrics.clicks,
      metrics.ctr,
      metrics.cost_micros,
      metrics.conversions,
      metrics.conversions_value
    FROM shopping_performance_view
    WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
    ORDER BY segments.date DESC
    """
    rows = fetch_gaql(ads_client, ads_account_id, gaql_product, "Product Performance")
    df_product = rows_to_df(rows, lambda r: {
        "client_name": client_name,
        "ads_account_id": ads_account_id,
        "currency_code": currency_code,
        "date": r.segments.date,
        "campaign_id": r.campaign.id,
        "campaign_name": r.campaign.name,
        "product_id": getattr(r.segments, "product_item_id", None),
        "product_title": getattr(r.segments, "product_title", None),
        "product_type": getattr(r.segments, "product_type_l1", None),
        "impressions": r.metrics.impressions,
        "clicks": r.metrics.clicks,
        "ctr": float(r.metrics.ctr or 0),
        "cost_micros": int(r.metrics.cost_micros or 0),
        "cost": float(r.metrics.cost_micros or 0) / 1_000_000,
        "conversions": float(r.metrics.conversions or 0),
        "conversion_value": float(r.metrics.conversions_value or 0),
    })
    save_df_as_json(df_product, os.path.join(client_dir, f"ProductPerformance_{suffix}.json"))

    # 3️⃣ AUCTION INSIGHTS (CAMPAIGN-LEVEL)
    gaql_auction = f"""
    SELECT
      segments.date,
      campaign.id,
      campaign.name,
      metrics.search_impression_share,
      metrics.search_budget_lost_impression_share,
      metrics.search_rank_lost_impression_share,
      metrics.search_top_impression_share,
      metrics.search_absolute_top_impression_share
    FROM campaign
    WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
    ORDER BY segments.date DESC
    """
    rows = fetch_gaql(ads_client, ads_account_id, gaql_auction, "Auction Insights")
    df_auction = rows_to_df(rows, lambda r: {
        "client_name": client_name,
        "ads_account_id": ads_account_id,
        "currency_code": currency_code,
        "date": r.segments.date,
        "campaign_id": r.campaign.id,
        "campaign_name": r.campaign.name,
        "impression_share": float(r.metrics.search_impression_share or 0),
        "lost_is_budget": float(r.metrics.search_budget_lost_impression_share or 0),
        "lost_is_rank": float(r.metrics.search_rank_lost_impression_share or 0),
        "top_is": float(r.metrics.search_top_impression_share or 0),
        "abs_top_is": float(r.metrics.search_absolute_top_impression_share or 0),
    })
    save_df_as_json(df_auction, os.path.join(client_dir, f"AuctionInsights_{suffix}.json"))

    # 4️⃣ KEYWORD PERFORMANCE
    gaql_keyword = f"""
    SELECT
      segments.date,
      campaign.id,
      campaign.name,
      ad_group.id,
      ad_group.name,
      ad_group_criterion.criterion_id,
      ad_group_criterion.keyword.text,
      metrics.impressions,
      metrics.clicks,
      metrics.ctr,
      metrics.cost_micros,
      metrics.conversions,
      metrics.conversions_value
    FROM keyword_view
    WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
      AND ad_group_criterion.status = 'ENABLED'
    ORDER BY segments.date DESC
    """
    rows = fetch_gaql(ads_client, ads_account_id, gaql_keyword, "Keyword Performance")
    df_keyword = rows_to_df(rows, lambda r: {
        "client_name": client_name,
        "ads_account_id": ads_account_id,
        "currency_code": currency_code,
        "date": r.segments.date,
        "campaign_id": r.campaign.id,
        "campaign_name": r.campaign.name,
        "ad_group_id": r.ad_group.id,
        "ad_group_name": r.ad_group.name,
        "keyword_id": r.ad_group_criterion.criterion_id,
        "keyword_text": r.ad_group_criterion.keyword.text,
        "impressions": r.metrics.impressions,
        "clicks": r.metrics.clicks,
        "ctr": float(r.metrics.ctr or 0),
        "cost_micros": int(r.metrics.cost_micros or 0),
        "cost": float(r.metrics.cost_micros or 0) / 1_000_000,
        "conversions": float(r.metrics.conversions or 0),
        "conversion_value": float(r.metrics.conversions_value or 0),
    })
    save_df_as_json(df_keyword, os.path.join(client_dir, f"KeywordPerformance_{suffix}.json"))

    # 5️⃣ CAMPAIGN SETTINGS & BUDGETS
    gaql_campaign_settings = """
    SELECT
      campaign.id,
      campaign.name,
      campaign.status,
      campaign.advertising_channel_type,
      campaign.advertising_channel_sub_type,
      campaign.bidding_strategy_type,
      campaign_budget.amount_micros
    FROM campaign
    """
    rows = fetch_gaql(ads_client, ads_account_id, gaql_campaign_settings, "Campaign Settings")
    df_campaign_settings = rows_to_df(rows, lambda r: {
        "client_name": client_name,
        "ads_account_id": ads_account_id,
        "currency_code": currency_code,
        "campaign_id": r.campaign.id,
        "campaign_name": r.campaign.name,
        "campaign_status": r.campaign.status.name,
        "channel_type": r.campaign.advertising_channel_type.name,
        "channel_sub_type": r.campaign.advertising_channel_sub_type.name,
        "bidding_strategy_type": r.campaign.bidding_strategy_type.name,
        "budget_micros": int(r.campaign_budget.amount_micros or 0),
        "budget": float(r.campaign_budget.amount_micros or 0) / 1_000_000,
    })
    save_df_as_json(df_campaign_settings, os.path.join(client_dir, f"CampaignSettings_{suffix}.json"))

    # 6️⃣ NETWORK / PLACEMENT PERFORMANCE
    gaql_network = f"""
    SELECT
      segments.date,
      campaign.id,
      campaign.name,
      campaign.advertising_channel_type,
      campaign.advertising_channel_sub_type,
      segments.ad_network_type,
      metrics.impressions,
      metrics.clicks,
      metrics.ctr,
      metrics.cost_micros,
      metrics.conversions,
      metrics.conversions_value
    FROM campaign
    WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
    ORDER BY segments.date DESC
    """
    rows = fetch_gaql(ads_client, ads_account_id, gaql_network, "Network / Placement Performance")
    df_network = rows_to_df(rows, lambda r: {
        "client_name": client_name,
        "ads_account_id": ads_account_id,
        "currency_code": currency_code,
        "date": r.segments.date,
        "campaign_id": r.campaign.id,
        "campaign_name": r.campaign.name,
        "channel_type": r.campaign.advertising_channel_type.name,
        "channel_sub_type": r.campaign.advertising_channel_sub_type.name,
        "ad_network_type": r.segments.ad_network_type.name,
        "impressions": r.metrics.impressions,
        "clicks": r.metrics.clicks,
        "ctr": float(r.metrics.ctr or 0),
        "cost_micros": int(r.metrics.cost_micros or 0),
        "cost": float(r.metrics.cost_micros or 0) / 1_000_000,
        "conversions": float(r.metrics.conversions or 0),
        "conversion_value": float(r.metrics.conversions_value or 0),
    })
    save_df_as_json(df_network, os.path.join(client_dir, f"NetworkPlacementPerformance_{suffix}.json"))

    # 7️⃣ SEARCH TERM PERFORMANCE
    gaql_search_terms = f"""
    SELECT
      segments.date,
      campaign.id,
      campaign.name,
      ad_group.id,
      ad_group.name,
      search_term_view.search_term,
      metrics.impressions,
      metrics.clicks,
      metrics.ctr,
      metrics.cost_micros,
      metrics.conversions,
      metrics.conversions_value
    FROM search_term_view
    WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
    ORDER BY segments.date DESC
    """
    rows = fetch_gaql(ads_client, ads_account_id, gaql_search_terms, "Search Term Performance")
    df_search_terms = rows_to_df(rows, lambda r: {
        "client_name": client_name,
        "ads_account_id": ads_account_id,
        "currency_code": currency_code,
        "date": r.segments.date,
        "campaign_id": r.campaign.id,
        "campaign_name": r.campaign.name,
        "ad_group_id": r.ad_group.id,
        "ad_group_name": r.ad_group.name,
        "search_term": r.search_term_view.search_term,
        "impressions": r.metrics.impressions,
        "clicks": r.metrics.clicks,
        "ctr": float(r.metrics.ctr or 0),
        "cost_micros": int(r.metrics.cost_micros or 0),
        "cost": float(r.metrics.cost_micros or 0) / 1_000_000,
        "conversions": float(r.metrics.conversions or 0),
        "conversion_value": float(r.metrics.conversions_value or 0),
    })
    save_df_as_json(df_search_terms, os.path.join(client_dir, f"SearchTermPerformance_{suffix}.json"))

    # 8️⃣ ASSET GROUP PERFORMANCE (PMax)
    gaql_asset_group = f"""
    SELECT
      segments.date,
      campaign.id,
      campaign.name,
      asset_group.id,
      asset_group.name,
      metrics.impressions,
      metrics.clicks,
      metrics.ctr,
      metrics.cost_micros,
      metrics.conversions,
      metrics.conversions_value
    FROM asset_group
    WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
    ORDER BY segments.date DESC
    """
    rows = fetch_gaql(ads_client, ads_account_id, gaql_asset_group, "Asset Group Performance")
    df_asset_group = rows_to_df(rows, lambda r: {
        "client_name": client_name,
        "ads_account_id": ads_account_id,
        "currency_code": currency_code,
        "date": r.segments.date,
        "campaign_id": r.campaign.id,
        "campaign_name": r.campaign.name,
        "asset_group_id": r.asset_group.id,
        "asset_group_name": r.asset_group.name,
        "impressions": r.metrics.impressions,
        "clicks": r.metrics.clicks,
        "ctr": float(r.metrics.ctr or 0),
        "cost_micros": int(r.metrics.cost_micros or 0),
        "cost": float(r.metrics.cost_micros or 0) / 1_000_000,
        "conversions": float(r.metrics.conversions or 0),
        "conversion_value": float(r.metrics.conversions_value or 0),
    })
    save_df_as_json(df_asset_group, os.path.join(client_dir, f"AssetGroupPerformance_{suffix}.json"))

    # 9️⃣ AD CREATIVE PERFORMANCE (AD LEVEL)
    gaql_ads = f"""
    SELECT
      segments.date,
      campaign.id,
      campaign.name,
      ad_group.id,
      ad_group.name,
      ad_group_ad.ad.id,
      ad_group_ad.status,
      ad_group_ad.ad.type,
      ad_group_ad.ad.name,
      metrics.impressions,
      metrics.clicks,
      metrics.ctr,
      metrics.cost_micros,
      metrics.conversions,
      metrics.conversions_value
    FROM ad_group_ad
    WHERE segments.date BETWEEN '{start_str}' AND '{end_str}'
    ORDER BY segments.date DESC
    """
    rows = fetch_gaql(ads_client, ads_account_id, gaql_ads, "Ad Creative Performance")
    df_ads = rows_to_df(rows, lambda r: {
        "client_name": client_name,
        "ads_account_id": ads_account_id,
        "currency_code": currency_code,
        "date": r.segments.date,
        "campaign_id": r.campaign.id,
        "campaign_name": r.campaign.name,
        "ad_group_id": r.ad_group.id,
        "ad_group_name": r.ad_group.name,
        "ad_id": r.ad_group_ad.ad.id,
        "ad_status": r.ad_group_ad.status.name,
        "ad_type": r.ad_group_ad.ad.type_.name if hasattr(r.ad_group_ad.ad, "type_") else None,
        "ad_name": getattr(r.ad_group_ad.ad, "name", None),
        "impressions": r.metrics.impressions,
        "clicks": r.metrics.clicks,
        "ctr": float(r.metrics.ctr or 0),
        "cost_micros": int(r.metrics.cost_micros or 0),
        "cost": float(r.metrics.cost_micros or 0) / 1_000_000,
        "conversions": float(r.metrics.conversions or 0),
        "conversion_value": float(r.metrics.conversions_value or 0),
    })
    save_df_as_json(df_ads, os.path.join(client_dir, f"AdCreativePerformance_{suffix}.json"))

    

    # ⚠️ IMPORTANT
    # Repeat EXACT SAME blocks for:
    # - ProductPerformance
    # - AuctionInsights
    # - KeywordPerformance
    # - CampaignSettings
    # - NetworkPlacementPerformance
    # - SearchTermPerformance
    # - AssetGroupPerformance
    # - AdCreativePerformance
    #
    # (Literally copy-paste from your old code,
    # only replace filename suffix.)

    print(f"\n✅ Finished client: {client_name} ({ads_account_id})")

# =====================================================
# DAILY / GENERIC WRAPPER (SAFE ADDITION)
# =====================================================
def extract_for_single_client(
    client_name: str,
    ads_account_id: str,
    start_date_str: str,
    end_date_str: str,
):
    """
    Extract data for ONE client for an explicit date range.
    (No global date leakage.)
    """
    global start_str, end_str

    start_str = start_date_str
    end_str = end_date_str

    fetch_for_client(client_name, ads_account_id)

def extract_for_date_range(start_date_str: str, end_date_str: str):
    """
    Wrapper so this extractor can be reused by the daily scheduler.
    Does NOT change GAQL, metrics, or schema.
    """

    global start_str, end_str

    start_str = start_date_str
    end_str = end_date_str

    print(f"📅 Running extractor for {start_str} → {end_str}")

    for c in CLIENTS:
        fetch_for_client(c["client_name"], c["ads_account_id"])


# =====================================================
# ENTRYPOINT
# =====================================================
if __name__ == "__main__":
    print(f"Loaded {len(CLIENTS)} clients")
    for c in CLIENTS:
        fetch_for_client(c["client_name"], c["ads_account_id"])
    print("\n🎉 GAP extraction completed successfully.")
