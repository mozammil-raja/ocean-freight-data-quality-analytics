-- ====================================================================
-- MISSING DATE GAPS CHECK QUERY
-- Identifies non-continuous date gaps in the daily time-series per port.
-- Uses DuckDB / ANSI SQL window functions (LAG / date difference).
-- ====================================================================

WITH ordered_port_dates AS (
    SELECT 
        portid,
        portname,
        ISO3,
        CAST(date AS DATE) AS curr_date,
        LAG(CAST(date AS DATE)) OVER (PARTITION BY portid ORDER BY CAST(date AS DATE)) AS prev_date
    FROM (
        SELECT DISTINCT portid, portname, ISO3, date FROM raw_ports_daily
    )
),
date_gaps AS (
    SELECT 
        portid,
        portname,
        ISO3,
        prev_date,
        curr_date,
        (curr_date - prev_date) AS days_gap,
        (curr_date - prev_date - 1) AS missing_days_count
    FROM ordered_port_dates
    WHERE prev_date IS NOT NULL 
      AND (curr_date - prev_date) > 1
)
SELECT 
    portid,
    portname,
    ISO3,
    prev_date AS gap_start_date,
    curr_date AS gap_end_date,
    missing_days_count,
    CASE 
        WHEN missing_days_count >= 30 THEN 'EXTENDED_OUTAGE (30+ days)'
        WHEN missing_days_count >= 7 THEN 'PROLONGED_GAP (7-29 days)'
        WHEN missing_days_count >= 3 THEN 'MODERATE_GAP (3-6 days)'
        ELSE 'INTERMITTENT_DROP (1-2 days)'
    END AS gap_severity
FROM date_gaps
ORDER BY missing_days_count DESC, gap_start_date DESC;
