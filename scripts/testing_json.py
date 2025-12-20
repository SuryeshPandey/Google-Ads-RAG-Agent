import json

with open("/Users/suryeshpandey/Downloads/all_clients_data_google_analytics/clients/google_ads_data/GoogleAds_6085841321_CampaignPerformance_Last30Days.json", "r") as f:
    data = json.load(f)

print(type(data))
print(data[0].keys())
print(len(data))
