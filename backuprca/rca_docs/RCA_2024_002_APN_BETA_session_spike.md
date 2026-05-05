# RCA Report — Incident 2024-002
## Summary
Abnormal session count spike on APN_BETA (Customer_B, Silver SLA) causing throughput degradation.

## Incident Details
| Field | Value |
|---|---|
| Incident ID | INC-2024-002 |
| APN | APN_BETA |
| Customer | Customer_B |
| SLA Tier | Silver |
| Start | 2024-03-02 06:00 |
| End | 2024-03-02 08:00 |
| Duration | 2 hours |
| Severity | Medium |
| MTTR | 2h 10m |

## Symptoms Observed
- Active sessions spiked from ~600 baseline to ~1680 (×2.8)
- Throughput dropped to 60% of baseline (capacity saturation)
- Packet drop rate elevated: 1.3% vs 0.6% baseline
- No GTP node fault detected — all GGSN nodes healthy
- Pattern: sudden onset at 06:00, coinciding with business open

## Root Cause
**Primary:** Customer_B deployed a new IoT batch job that triggered simultaneous device re-registration across ~800 endpoints at business hours start. The mass re-registration created a session flood exceeding GGSN-BDG-01 session capacity.

**Contributing Factor:** No change notification received from Customer_B prior to deployment.

## Causal Chain
```
Customer_B IoT batch job triggered (06:00)
  → 800 devices simultaneously re-register
  → Session count ×2.8 on APN_BETA
  → GGSN-BDG-01 session table capacity exceeded
  → New session requests queued/dropped
  → Throughput degradation (−40%)
  → Packet drop rate elevated
```

## Resolution Steps (SOP Ref: SOP-APN-005)
1. Correlated session spike timing with service inventory — identified Customer_B change
2. Contacted Customer_B NOC — confirmed IoT batch job deployment
3. Customer_B staggered device re-registration over 30-minute window
4. Sessions normalized within 45 minutes of staggering
5. No network-side action required

## Lessons Learned
- B2B customers must notify NOC 24h before mass device operations
- Add session rate-of-change alert: >50% increase in <15 minutes triggers investigation
- Service inventory should log customer change windows
