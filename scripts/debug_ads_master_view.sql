--------------------------------------------------------------
-- DEBUG AUDIT FOR ads_master_view
-- This script inspects:
--  - alias consistency
--  - null vs zero semantics
--  - per-source column drift
--  - invalid metrics in non-campaign branches
--  - presence of forged zeros
--  - missing/null device field propagation
--------------------------------------------------------------

-- Show exact column order
SELECT column_name, ordinal_position
FROM information_schema.columns
WHERE table_name = 'ads_master_view'
ORDER BY ordinal_position;

--------------------------------------------------------------
-- 1. Check source breakdown counts
--------------------------------------------------------------
SELECT source, COUNT(*) AS rows
FROM ads_master_view
GROUP BY source
ORDER BY source;

--------------------------------------------------------------
-- 2. Inspect NULL vs ZERO drift for derived metrics
--------------------------------------------------------------
SELECT source,
       SUM(CASE WHEN roas_std_topline = 0 THEN 1 ELSE 0 END) AS roas_std_zero,
       SUM(CASE WHEN cac_std_topline = 0 THEN 1 ELSE 0 END) AS cac_std_zero,
       SUM(CASE WHEN roas_all_topline = 0 THEN 1 ELSE 0 END) AS roas_all_zero,
       SUM(CASE WHEN cac_all_topline = 0 THEN 1 ELSE 0 END) AS cac_all_zero
FROM ads_master_view
GROUP BY source
ORDER BY source;

--------------------------------------------------------------
-- 3. Count NULLs across the same fields
--------------------------------------------------------------
SELECT source,
       SUM(CASE WHEN roas_std_topline IS NULL THEN 1 ELSE 0 END) AS roas_std_null,
       SUM(CASE WHEN cac_std_topline IS NULL THEN 1 ELSE 0 END) AS cac_std_null,
       SUM(CASE WHEN roas_all_topline IS NULL THEN 1 ELSE 0 END) AS roas_all_null,
       SUM(CASE WHEN cac_all_topline IS NULL THEN 1 ELSE 0 END) AS cac_all_null
FROM ads_master_view
GROUP BY source
ORDER BY source;

--------------------------------------------------------------
-- 4. Device NULL/NOT NULL check per source
--------------------------------------------------------------
SELECT source,
       SUM(CASE WHEN device IS NULL THEN 1 ELSE 0 END) AS device_null_count,
       SUM(CASE WHEN device IS NOT NULL THEN 1 ELSE 0 END) AS device_not_null_count
FROM ads_master_view
GROUP BY source;

--------------------------------------------------------------
-- 5. Check for inconsistent aliases by selecting only problematic ones
--------------------------------------------------------------
-- roas_topline vs roas_std_topline drift detection
SELECT DISTINCT source, roas_std_topline
FROM ads_master_view
WHERE source <> 'campaign'
  AND roas_std_topline IS NOT NULL
LIMIT 50;

--------------------------------------------------------------
-- 6. raw-level column availability check
--------------------------------------------------------------
SELECT source,
       SUM(CASE WHEN avg_cpc_raw IS NOT NULL THEN 1 ELSE 0 END) AS has_avg_cpc_raw,
       SUM(CASE WHEN ctr_raw IS NOT NULL THEN 1 ELSE 0 END) AS has_ctr_raw,
       SUM(CASE WHEN impressions_raw IS NOT NULL THEN 1 ELSE 0 END) AS has_impressions_raw,
       SUM(CASE WHEN clicks_raw IS NOT NULL THEN 1 ELSE 0 END) AS has_clicks_raw
FROM ads_master_view
GROUP BY source
ORDER BY source;

--------------------------------------------------------------
-- 7. Check if auction data is forging zeros for metrics it shouldn't have
--------------------------------------------------------------
SELECT source,
       AVG(clicks_topline)  AS avg_clicks,
       AVG(cost_topline)    AS avg_cost,
       AVG(conversions_topline) AS avg_conv,
       AVG(conversion_value_topline) AS avg_conv_value
FROM ads_master_view
WHERE source = 'auction';

--------------------------------------------------------------
-- 8. Detect rows where ALL key metrics are NULL — indicator of alias or semantic break
--------------------------------------------------------------
SELECT COUNT(*) AS fully_null_metric_rows
FROM ads_master_view
WHERE impressions_topline IS NULL
  AND clicks_topline IS NULL
  AND cost_topline IS NULL
  AND conversions_topline IS NULL
  AND conversion_value_topline IS NULL;

--------------------------------------------------------------
-- 9. Check dimensional consistency: entity_name NULL or blank?
--------------------------------------------------------------
SELECT source,
       COUNT(*) FILTER (WHERE entity_name IS NULL OR entity_name = '') AS null_entity_name
FROM ads_master_view
GROUP BY source;

--------------------------------------------------------------
-- END OF DEBUG QUERIES
--------------------------------------------------------------
