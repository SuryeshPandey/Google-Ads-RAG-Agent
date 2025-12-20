from google.ads.googleads.client import GoogleAdsClient

config_path = "/Users/suryeshpandey/Downloads/secret/config/google-ads.yaml"

client = GoogleAdsClient.load_from_storage(config_path)
service = client.get_service("GoogleAdsService")

query = "SELECT customer.id, customer.descriptive_name FROM customer LIMIT 5"

print("🚀 Running account list fetch...")
stream = service.search_stream(customer_id="1510900633", query=query)

for batch in stream:
    for row in batch.results:
        print(f"{row.customer.id} - {row.customer.descriptive_name}")

print("✅ Query completed.")
