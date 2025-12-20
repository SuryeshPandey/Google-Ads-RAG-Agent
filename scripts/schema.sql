-- ======================================
-- GOOGLE ADS DATABASE SCHEMA (v2)
-- ======================================

-- 1️⃣ Campaign Performance
CREATE TABLE IF NOT EXISTS google_ads_campaign_performance (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    campaign_id BIGINT NOT NULL,
    campaign_name TEXT NOT NULL,
    device TEXT NOT NULL,
    impressions BIGINT DEFAULT 0,
    clicks BIGINT DEFAULT 0,
    ctr DOUBLE PRECISION DEFAULT 0,
    avg_cpc DOUBLE PRECISION DEFAULT 0,
    cost DOUBLE PRECISION DEFAULT 0,
    conversions DOUBLE PRECISION DEFAULT 0,
    conversion_value DOUBLE PRECISION DEFAULT 0,
    all_conversions DOUBLE PRECISION DEFAULT 0,
    all_conversion_value DOUBLE PRECISION DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_campaign_date ON google_ads_campaign_performance (campaign_id, date);
CREATE INDEX IF NOT EXISTS idx_campaign_device ON google_ads_campaign_performance (device);


-- 2️⃣ Product Performance
CREATE TABLE IF NOT EXISTS google_ads_product_performance (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    product_id TEXT,
    product_title TEXT,
    product_type TEXT,
    impressions BIGINT DEFAULT 0,
    clicks BIGINT DEFAULT 0,
    ctr DOUBLE PRECISION DEFAULT 0,
    cost DOUBLE PRECISION DEFAULT 0,
    conversions DOUBLE PRECISION DEFAULT 0,
    conversion_value DOUBLE PRECISION DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_product_date ON google_ads_product_performance (product_id, date);


-- 3️⃣ Keyword Performance
CREATE TABLE IF NOT EXISTS google_ads_keyword_performance (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    ad_group_id BIGINT,
    ad_group_name TEXT,
    keyword_id BIGINT,
    keyword_text TEXT,
    impressions BIGINT DEFAULT 0,
    clicks BIGINT DEFAULT 0,
    ctr DOUBLE PRECISION DEFAULT 0,
    cost DOUBLE PRECISION DEFAULT 0,
    conversions DOUBLE PRECISION DEFAULT 0,
    conversion_value DOUBLE PRECISION DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_keyword_date ON google_ads_keyword_performance (keyword_id, date);


-- 4️⃣ Auction Insights
CREATE TABLE IF NOT EXISTS google_ads_auction_insights (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    campaign_id BIGINT,
    campaign_name TEXT,
    impression_share DOUBLE PRECISION,
    lost_is_budget DOUBLE PRECISION,
    lost_is_rank DOUBLE PRECISION,
    top_is DOUBLE PRECISION,
    abs_top_is DOUBLE PRECISION
);

CREATE INDEX IF NOT EXISTS idx_auction_campaign_date ON google_ads_auction_insights (campaign_id, date);


-- 5️⃣ Audience Performance
CREATE TABLE IF NOT EXISTS google_ads_audience_performance (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    ad_group_id BIGINT,
    ad_group_name TEXT,
    audience_name TEXT,
    impressions BIGINT DEFAULT 0,
    clicks BIGINT DEFAULT 0,
    ctr DOUBLE PRECISION DEFAULT 0,
    cost DOUBLE PRECISION DEFAULT 0,
    conversions DOUBLE PRECISION DEFAULT 0,
    conversion_value DOUBLE PRECISION DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_audience_adgroup_date ON google_ads_audience_performance (ad_group_id, date);

-- ======================================
-- ✅ END OF SCHEMA
-- ======================================
