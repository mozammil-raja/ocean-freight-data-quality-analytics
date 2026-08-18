-- ====================================================================
-- DUPLICATE CHECK QUERY
-- Identifies records with identical (portid, date) primary key candidate.
-- ====================================================================

SELECT 
    portid,
    portname,
    date,
    COUNT(*) AS record_count,
    COUNT(DISTINCT ObjectId) AS distinct_object_ids,
    MAX(portcalls) - MIN(portcalls) AS portcall_discrepancy
FROM raw_ports_daily
GROUP BY portid, portname, date
HAVING COUNT(*) > 1
ORDER BY record_count DESC, date DESC;
