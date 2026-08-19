-- ====================================================================
-- CHOKEPOINT TRANSIT IMPACT & BOTTLENECK QUERY
-- Tracks daily transit volumes, 30-day rolling baselines (prior period),
-- and percentage deviations across global maritime chokepoints.
-- ====================================================================

WITH chokepoint_rolling AS (
    SELECT 
        c.chokepoint_id,
        c.activity_date,
        c.chokepoint_name,
        c.transit_container,
        c.transit_tanker,
        c.transit_dry_bulk,
        c.transit_total,
        AVG(c.transit_total) OVER (
            PARTITION BY c.chokepoint_id 
            ORDER BY c.activity_date 
            ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
        ) AS transit_ma_30d,
        LAG(c.transit_total, 365) OVER (
            PARTITION BY c.chokepoint_id 
            ORDER BY c.activity_date
        ) AS transit_same_day_last_year
    FROM fact_chokepoints_daily c
)
SELECT 
    chokepoint_id,
    activity_date,
    chokepoint_name,
    transit_container,
    transit_tanker,
    transit_dry_bulk,
    transit_total,
    ROUND(COALESCE(transit_ma_30d, transit_total), 1) AS transit_ma_30d,
    ROUND(
        CASE 
            WHEN transit_ma_30d > 0 THEN ((transit_total - transit_ma_30d) / transit_ma_30d) * 100.0 
            ELSE 0.0 
        END, 2
    ) AS deviation_from_30d_pct,
    ROUND(
        CASE 
            WHEN transit_same_day_last_year IS NOT NULL AND transit_same_day_last_year > 0 
            THEN ((transit_total - transit_same_day_last_year) / CAST(transit_same_day_last_year AS DOUBLE)) * 100.0 
            ELSE 0.0 
        END, 2
    ) AS yoy_growth_pct
FROM chokepoint_rolling
ORDER BY chokepoint_id, activity_date DESC;
