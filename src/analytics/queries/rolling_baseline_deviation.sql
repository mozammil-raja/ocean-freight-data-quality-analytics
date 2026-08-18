-- ====================================================================
-- ROLLING BASELINE DEVIATION QUERY
-- Identifies ports experiencing extreme congestion surges or drops
-- using window functions and rolling 30-day Z-scores.
-- ====================================================================

SELECT 
    f.port_id,
    p.port_name,
    p.country,
    p.iso3,
    f.activity_date,
    f.portcalls_total,
    f.portcalls_ma_7d,
    f.portcalls_ma_30d,
    f.portcalls_zscore_30d,
    f.volatility_30d,
    f.congestion_index,
    f.anomaly_category
FROM feature_port_daily_metrics f
JOIN dim_ports p ON f.port_id = p.port_id
WHERE f.anomaly_category != 'NORMAL'
ORDER BY ABS(f.portcalls_zscore_30d) DESC, f.activity_date DESC;
