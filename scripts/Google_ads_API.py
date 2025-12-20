from google.ads.googleads.client import GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException
import os


# ✅ Automatically resolve config path relative to this script
config_path = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../config/google-ads.yaml")
)

print(f"🔍 Using config at: {config_path}")

# ✅ Load the Google Ads client
client = GoogleAdsClient.load_from_storage(config_path)

# ✅ Replace with your customer ID (no dashes)
customer_id = "3617756456"  # Example managed account


# ✅ Queries dictionary
queries = {
    "accounts": """
        SELECT
            customer.id,
            customer.descriptive_name,
            customer.currency_code,
            customer.time_zone
        FROM customer
        LIMIT 5
    """,
    "campaigns": """
        SELECT
            campaign.id,
            campaign.name,
            campaign.status,
            campaign.advertising_channel_type,
            campaign.start_date,
            campaign.end_date,
            campaign_budget.amount_micros
        FROM campaign
        LIMIT 10
    """,
    "ad_groups": """
        SELECT
            ad_group.id,
            ad_group.name,
            ad_group.status,
            ad_group.type,
            ad_group.cpc_bid_micros
        FROM ad_group
        LIMIT 10
    """,
    "ads": """
        SELECT
            ad_group_ad.ad.id,
            ad_group_ad.status,
            ad_group_ad.ad.type
        FROM ad_group_ad
        LIMIT 10
    """,
    "keywords": """
        SELECT
            ad_group_criterion.criterion_id,
            ad_group_criterion.keyword.text,
            ad_group_criterion.keyword.match_type,
            ad_group_criterion.status
        FROM ad_group_criterion
        WHERE ad_group_criterion.type = KEYWORD
        LIMIT 10
    """,
    "metrics": """
        SELECT
            campaign.id,
            campaign.name,
            metrics.impressions,
            metrics.clicks,
            metrics.ctr,
            metrics.average_cpc,
            metrics.conversions,
            metrics.cost_micros
        FROM campaign
        WHERE segments.date DURING LAST_30_DAYS
        LIMIT 10
    """,
}


def run_query(client, customer_id, query, label):
    """Executes a Google Ads query and prints results."""
    ga_service = client.get_service("GoogleAdsService")
    print(f"\n🔹 Fetching {label.upper()}...\n{'-' * 60}")
    try:
        stream = ga_service.search_stream(customer_id=customer_id, query=query)
        for batch in stream:
            for row in batch.results:
                print(row)
    except GoogleAdsException as ex:
        print(f"\n❌ Error fetching {label}: {ex.error.code().name}")
        for error in ex.failure.errors:
            print(f" - {error.message}")
        print(f"Request ID: {ex.request_id}\n")


if __name__ == "__main__":
    for label, query in queries.items():
        run_query(client, customer_id, query, label)
