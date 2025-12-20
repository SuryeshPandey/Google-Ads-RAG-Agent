from google.ads.googleads.client import GoogleAdsClient

config_path = "/Users/suryeshpandey/Downloads/secret/config/google-ads.yaml"

client = GoogleAdsClient.load_from_storage(config_path)
service = client.get_service("GoogleAdsService")

query = """
    SELECT
        customer_client.id,
        customer_client.descriptive_name,
        customer_client.manager,
        customer_client.level,
        customer_client.currency_code,
        customer_client.time_zone
    FROM customer_client
    WHERE customer_client.level = 1
"""

print("🚀 Fetching child accounts under MCC...")
stream = service.search_stream(customer_id="1510900633", query=query)

for batch in stream:
    for row in batch.results:
        c = row.customer_client
        print(f"{c.id} - {c.descriptive_name} | Manager: {c.manager} | Level: {c.level}")

print("✅ Query completed.")
