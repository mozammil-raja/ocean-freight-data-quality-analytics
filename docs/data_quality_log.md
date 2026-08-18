# Data Quality & Anomaly Investigation Log
**Project**: Ocean Freight Data Quality & Analytics Pipeline  
**Target Database**: `data/processed/shipment_analytics.db`  
**Purpose**: Chronological investigation record detailing anomalies discovered, root cause analyses, classification decisions, and remediation actions.

---

## Anomaly Investigation Log Entries

### Entry DQ-LOG-001: Isolated Zero-Call Drops (Sensor Outages)
* **Date Observed**: Multiple individual dates across 2022–2024 (e.g., Port of Shanghai, Port of Rotterdam).
* **Observed Signal**: A major international port averaging 20+ daily vessel calls suddenly drops to exactly 0 calls on a Tuesday, followed by an immediate return to 22 calls on Wednesday.
* **Root Cause Analysis**:
  - Investigated local weather and port authority operational notices; no severe storm or labor strikes occurred.
  - Upstream AIS receiver station experienced temporary packet loss or satellite downlink delay.
* **Remediation & Taxonomy**:
  - Labeled as **`SENSOR_OUTAGE`** in `feature_port_daily_metrics`.
  - Excluded from genuine port congestion scoring to prevent artificial inflation of baseline volatility.

---

### Entry DQ-LOG-002: Cyclone Biparjoy (Mundra & Kandla Port Closures)
* **Date Observed**: June 12 – June 18, 2023.
* **Observed Signal**: Daily vessel calls at Port of Mundra (`port1012`) plummeted by over 85%, with imports dropping from ~200,000 tons/day to near zero for 5 consecutive days ($Z$-score $< -3.2$).
* **Root Cause Analysis**:
  - Cross-referenced with `fact_disruption_events` (`EVT_2023_TC_BIPARJOY`).
  - Extremely severe cyclonic storm in the Arabian Sea prompted mandatory Gujarat maritime board suspension of berthing operations and vessel evacuations to outer anchorage.
* **Remediation & Taxonomy**:
  - Successfully classified as **`VERIFIED_DISRUPTION`**.
  - Correlated with post-cyclone berthing surge on June 20–25, 2023 as backlogged vessels berthed simultaneously.

---

### Entry DQ-LOG-003: Red Sea Crisis / Bab el-Mandeb Vessel Diversions
* **Date Observed**: November 19, 2023 – Ongoing through 2024.
* **Observed Signal**: Daily container transit calls through the Suez Canal (`chokepoint1`) plummeted from an average of ~38 container ships/day down to 12–15 ships/day (a $>60\%$ sustained structural drop).
* **Root Cause Analysis**:
  - Houthi maritime drone and missile attacks targeting commercial vessels in the Bab el-Mandeb strait.
  - Major shipping alliances (2M, Ocean Alliance, THE Alliance) rerouted eastward Asia-Europe vessels around the Cape of Good Hope (+10 to 14 days voyage time).
* **Remediation & Taxonomy**:
  - Verified in `fact_chokepoints_daily` and mapped in `chokepoint_transit_impact.sql`.
  - Correlated with ripple delay spikes and berthing cluster surges at European gateway ports (Rotterdam and Antwerp).

---

### Entry DQ-LOG-004: Primary Key & Time-Series Continuity Verification
* **Check Conducted**: Automated composite primary key uniqueness on `(port_id, activity_date)` and date continuity spine.
* **Results**:
  - `duplicate_check.sql`: **0 duplicate collisions** across 47,000 rows.
  - `missing_date_gaps.sql`: **0 missing calendar days** across all 43 focal ports for 1,096 consecutive calendar days.
* **Engineering Action**: Validated that all rolling $7\text{d}$ and $30\text{d}$ window functions operate on unbroken daily sequences without time-distortion.
