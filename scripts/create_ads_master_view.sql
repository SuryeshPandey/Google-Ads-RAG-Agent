-- ==========================================================
-- FINAL, CORRECTED ADS MASTER VIEW
-- Complete alias normalization
-- No zero-forgery
-- Non-campaign branches do NOT compute ROAS/CAC
-- Auction produces NULL metrics (correct)
-- ==========================================================

CREATE OR REPLACE VIEW ads_master_view AS

-- ==========================================================
-- 1️⃣ CAMPAIGN (the ONLY branch allowed real ROAS/CAC)
-- ==========================================================
SELECT
    'campaign'::text AS source,
    c.date::date AS date,
    c.campaign_id::text AS entity_id,
    c.campaign_name::text AS entity_name,
    c.device::text AS device,

    c.impressions::int8 AS impressions_raw,
    c.clicks::int8 AS clicks_raw,
    c.ctr::float8 AS ctr_raw,
    c.avg_cpc::float8 AS avg_cpc_raw,
    c.cost::float8 AS cost_raw,
    c.conversions::float8 AS conversions_raw,
    c.conversion_value::float8 AS conversion_value_raw,
    c.all_conversions::float8 AS all_conversions_raw,
    c.all_conversion_value::float8 AS all_conversion_value_raw,

    CASE WHEN c.cost > 0 THEN c.conversion_value / c.cost END::float8 AS roas_raw,
    CASE WHEN c.conversions > 0 THEN c.cost / c.conversions END::float8 AS cac_raw,

    c.impressions::int8 AS impressions_topline,
    c.clicks::int8 AS clicks_topline,
    c.cost::float8 AS cost_topline,
    c.conversions::float8 AS conversions_topline,
    c.conversion_value::float8 AS conversion_value_topline,
    c.all_conversions::float8 AS all_conversions_topline,
    c.all_conversion_value::float8 AS all_conversion_value_topline,

    CASE WHEN c.cost > 0 THEN c.conversion_value / c.cost END::float8 AS roas_std_topline,
    CASE WHEN c.conversions > 0 THEN c.cost / c.conversions END::float8 AS cac_std_topline,
    CASE WHEN c.cost > 0 THEN c.all_conversion_value / c.cost END::float8 AS roas_all_topline,
    CASE WHEN c.all_conversions > 0 THEN c.cost / c.all_conversions END::float8 AS cac_all_topline

FROM google_ads_campaign_performance c

UNION ALL

-- ==========================================================
-- 2️⃣ PRODUCT (no all-conv, no raw ROAS/CAC)
-- ==========================================================
SELECT
    'product'::text AS source,
    p.date::date AS date,
    p.product_id::text AS entity_id,
    p.product_title::text AS entity_name,
    NULL::text AS device,

    p.impressions::int8 AS impressions_raw,
    p.clicks::int8 AS clicks_raw,
    p.ctr::float8 AS ctr_raw,
    NULL::float8 AS avg_cpc_raw,
    p.cost::float8 AS cost_raw,
    p.conversions::float8 AS conversions_raw,
    p.conversion_value::float8 AS conversion_value_raw,
    NULL::float8 AS all_conversions_raw,
    NULL::float8 AS all_conversion_value_raw,

    NULL::float8 AS roas_raw,
    NULL::float8 AS cac_raw,

    p.impressions::int8 AS impressions_topline,
    p.clicks::int8 AS clicks_topline,
    p.cost::float8 AS cost_topline,
    p.conversions::float8 AS conversions_topline,
    p.conversion_value::float8 AS conversion_value_topline,
    NULL::float8 AS all_conversions_topline,
    NULL::float8 AS all_conversion_value_topline,

    NULL::float8 AS roas_std_topline,
    NULL::float8 AS cac_std_topline,
    NULL::float8 AS roas_all_topline,
    NULL::float8 AS cac_all_topline

FROM google_ads_product_performance p

UNION ALL

-- ==========================================================
-- 3️⃣ KEYWORD
-- ==========================================================
SELECT
    'keyword'::text AS source,
    k.date::date AS date,
    k.keyword_id::text AS entity_id,
    k.keyword_text::text AS entity_name,
    NULL::text AS device,

    k.impressions::int8 AS impressions_raw,
    k.clicks::int8 AS clicks_raw,
    k.ctr::float8 AS ctr_raw,
    NULL::float8 AS avg_cpc_raw,
    k.cost::float8 AS cost_raw,
    k.conversions::float8 AS conversions_raw,
    k.conversion_value::float8 AS conversion_value_raw,
    NULL::float8 AS all_conversions_raw,
    NULL::float8 AS all_conversion_value_raw,

    NULL::float8 AS roas_raw,
    NULL::float8 AS cac_raw,

    k.impressions::int8 AS impressions_topline,
    k.clicks::int8 AS clicks_topline,
    k.cost::float8 AS cost_topline,
    k.conversions::float8 AS conversions_topline,
    k.conversion_value::float8 AS conversion_value_topline,
    NULL::float8 AS all_conversions_topline,
    NULL::float8 AS all_conversion_value_topline,

    NULL::float8 AS roas_std_topline,
    NULL::float8 AS cac_std_topline,
    NULL::float8 AS roas_all_topline,
    NULL::float8 AS cac_all_topline

FROM google_ads_keyword_performance k

UNION ALL

-- ==========================================================
-- 4️⃣ AUDIENCE
-- ==========================================================
SELECT
    'audience'::text AS source,
    a.date::date AS date,
    a.ad_group_id::text AS entity_id,
    a.audience_name::text AS entity_name,
    NULL::text AS device,

    a.impressions::int8 AS impressions_raw,
    a.clicks::int8 AS clicks_raw,
    a.ctr::float8 AS ctr_raw,
    NULL::float8 AS avg_cpc_raw,
    a.cost::float8 AS cost_raw,
    a.conversions::float8 AS conversions_raw,
    a.conversion_value::float8 AS conversion_value_raw,
    NULL::float8 AS all_conversions_raw,
    NULL::float8 AS all_conversion_value_raw,

    NULL::float8 AS roas_raw,
    NULL::float8 AS cac_raw,

    a.impressions::int8 AS impressions_topline,
    a.clicks::int8 AS clicks_topline,
    a.cost::float8 AS cost_topline,
    a.conversions::float8 AS conversions_topline,
    a.conversion_value::float8 AS conversion_value_topline,
    NULL::float8 AS all_conversions_topline,
    NULL::float8 AS all_conversion_value_topline,

    NULL::float8 AS roas_std_topline,
    NULL::float8 AS cac_std_topline,
    NULL::float8 AS roas_all_topline,
    NULL::float8 AS cac_all_topline

FROM google_ads_audience_performance a

UNION ALL

-- ==========================================================
-- 5️⃣ AUCTION (no conversions/cost/impressions/ROAS ever)
-- ==========================================================
SELECT
    'auction'::text AS source,
    au.date::date AS date,
    au.campaign_id::text AS entity_id,
    au.campaign_name::text AS entity_name,
    NULL::text AS device,

    NULL::int8 AS impressions_raw,
    NULL::int8 AS clicks_raw,
    NULL::float8 AS ctr_raw,
    NULL::float8 AS avg_cpc_raw,
    NULL::float8 AS cost_raw,
    NULL::float8 AS conversions_raw,
    NULL::float8 AS conversion_value_raw,
    NULL::float8 AS all_conversions_raw,
    NULL::float8 AS all_conversion_value_raw,

    NULL::float8 AS roas_raw,
    NULL::float8 AS cac_raw,

    NULL::int8 AS impressions_topline,
    NULL::int8 AS clicks_topline,
    NULL::float8 AS cost_topline,
    NULL::float8 AS conversions_topline,
    NULL::float8 AS conversion_value_topline,
    NULL::float8 AS all_conversions_topline,
    NULL::float8 AS all_conversion_value_topline,

    NULL::float8 AS roas_std_topline,
    NULL::float8 AS cac_std_topline,
    NULL::float8 AS roas_all_topline,
    NULL::float8 AS cac_all_topline

FROM google_ads_auction_insights au;
