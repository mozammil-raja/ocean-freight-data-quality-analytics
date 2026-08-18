-- ====================================================================
-- DATA QUALITY AUDIT SUMMARY QUERY
-- Aggregates data quality audit issues by category, severity, and port.
-- ====================================================================

SELECT 
    check_category,
    issue_type,
    severity,
    COUNT(*) AS total_flagged_instances,
    SUM(record_count) AS total_affected_records,
    COUNT(DISTINCT port_id) AS distinct_affected_ports
FROM dq_audit_log
GROUP BY check_category, issue_type, severity
ORDER BY total_flagged_instances DESC;
