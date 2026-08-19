# Data Quality & QA Validation Audit Report
**Generated Date**: 2026-08-19 13:25:03  
**Target Ingestion**: `data/raw/portwatch_daily.csv`  
**Evaluation Engine**: Ocean Freight Automated QA Layer  

---

## 1. Executive QA Scorecard

| Quality Dimension | Metric | Status |
| :--- | :--- | :--- |
| **Total Ingested Records** | **47,000 rows** | Completed |
| **Monitored Strategic Ports** | **43 ports** | Verified |
| **Time-Series Date Range** | **2022-01-01 to 2024-12-31** | 3 Years (Daily) |
| **Schema & Type Integrity** | **PASSED** | Validated |
| **Composite Key Collisions** | **0 rows** | Cleaned |
| **Time-Series Missing Gaps** | **0 gaps (0 days)** | Audited |
| **Statistical Outliers Flagged** | **1190 events** | Classified |

---

## 2. Issues Breakdown by Severity

| Severity Level | Issue Count | Description |
| :--- | :--- | :--- |
| **CRITICAL** | 0 | Blocking schema violations or corrupt primary keys |
| **HIGH** | 0 | Duplicates, large time gaps, verified physical disruptions |
| **WARNING** | 0 | Unmatched foreign keys or non-standard ISO3 codes |
| **MEDIUM** | 47 | Isolated sensor dropouts / zero-call noise |
| **LOW** | 1143 | Minor baseline variance / unclassified shifts |

---

## 3. Anomaly Classification Breakdown

| Issue / Anomaly Classification | Occurrences |
| :--- | :--- |
| `UNEXPLAINED_ACTIVITY_ANOMALY` | **1,143** |
| `UPSTREAM_SENSOR_OUTAGE` | **47** |

---

## 4. Remediation & Action Plan
1. **Deduplication**: Applied first-occurrence deduplication on composite key `(portid, date)` during interim Parquet creation.
2. **Missing Date Imputation**: Flagged missing dates in audit log and generated complete calendar spine to avoid miscalculated rolling baselines.
3. **Outlier Separation**: Disruption events tagged strictly via tokenized port and country matching against disaster registries to preserve true operational disruptions while separating sensor zero-drop noise.
