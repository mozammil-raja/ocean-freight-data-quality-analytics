-- ====================================================================
-- DUPLICATE CHECK QUERY
-- Identifies records with duplicate (portid, date) composite primary keys.
-- Defensively robust against missing optional attributes like ObjectId.
-- ====================================================================

SELECT 
    portid,
    date,
    COUNT(*) AS record_count,
    COUNT(DISTINCT portname) AS distinct_port_names,
    MAX(portcalls) - MIN(portcalls) AS portcall_discrepancy
FROM raw_ports_daily
GROUP BY portid, date
HAVING COUNT(*) > 1
ORDER BY record_count DESC, date DESC;
