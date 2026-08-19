-- ====================================================================
-- DISRUPTION CORRELATION QUERY
-- Spatial-temporal join linking detected port anomalies with registered
-- external disaster events (cyclones, strikes, geopolitical crises).
-- Applies strict exact token / country matching (no false positive on NULL).
-- ====================================================================

SELECT 
    f.activity_date,
    p.port_id,
    p.port_name,
    p.country,
    p.iso3,
    f.portcalls_total,
    f.portcalls_ma_30d,
    f.portcalls_zscore_30d,
    f.congestion_index,
    f.anomaly_category,
    d.event_name,
    d.event_type,
    d.severity AS event_severity,
    d.date_start AS event_start_date,
    d.date_end AS event_end_date,
    d.description AS event_description
FROM feature_port_daily_metrics f
JOIN dim_ports p ON f.port_id = p.port_id
LEFT JOIN fact_disruption_events d 
    ON f.activity_date BETWEEN d.date_start AND COALESCE(d.date_end, d.date_start + INTERVAL 7 DAYS)
   AND (
       (d.affected_ports IS NOT NULL AND d.affected_ports != '' AND (
           list_contains(string_split(d.affected_ports, ','), f.port_id) OR
           regexp_matches(d.affected_ports, '(^|,)[ ]*' || f.port_id || '[ ]*(,|$)')
       ))
       OR (d.affected_country IS NOT NULL AND d.affected_country != '' AND d.affected_country = p.iso3)
   )
WHERE f.anomaly_category != 'NORMAL'
ORDER BY f.activity_date DESC, ABS(f.portcalls_zscore_30d) DESC;
