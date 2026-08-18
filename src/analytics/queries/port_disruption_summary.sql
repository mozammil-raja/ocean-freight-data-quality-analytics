-- ====================================================================
-- PORT DISRUPTION & CONGESTION SUMMARY
-- Aggregates total anomaly occurrences, average congestion indices,
-- and trade volume impacts grouped by port and country.
-- ====================================================================

SELECT 
    p.port_id,
    p.port_name,
    p.country,
    p.iso3,
    COUNT(*) AS total_monitored_days,
    COUNT(CASE WHEN f.anomaly_category = 'VERIFIED_DISRUPTION' THEN 1 END) AS verified_disruption_days,
    COUNT(CASE WHEN f.anomaly_category = 'CONGESTION_SURGE' THEN 1 END) AS congestion_surge_days,
    COUNT(CASE WHEN f.anomaly_category = 'SENSOR_OUTAGE' THEN 1 END) AS sensor_outage_days,
    COUNT(CASE WHEN f.anomaly_category = 'UNEXPLAINED_DROP' THEN 1 END) AS unexplained_drop_days,
    ROUND(AVG(f.congestion_index), 2) AS avg_congestion_index,
    ROUND(AVG(f.volatility_30d), 3) AS avg_volatility,
    ROUND(SUM(fp.import_total), 0) AS total_import_volume,
    ROUND(SUM(fp.export_total), 0) AS total_export_volume
FROM feature_port_daily_metrics f
JOIN dim_ports p ON f.port_id = p.port_id
JOIN fact_port_daily fp ON f.port_id = fp.port_id AND f.activity_date = fp.activity_date
GROUP BY p.port_id, p.port_name, p.country, p.iso3
ORDER BY (verified_disruption_days + congestion_surge_days) DESC, avg_volatility DESC;
