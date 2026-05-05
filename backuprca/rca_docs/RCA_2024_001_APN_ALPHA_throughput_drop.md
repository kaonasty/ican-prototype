# RCA Report — Incident 2024-001
## Summary
Severe throughput degradation on APN_ALPHA (Customer_A, Gold SLA) lasting 3 hours.

## Incident Details
| Field | Value |
|---|---|
| Incident ID | INC-2024-001 |
| APN | APN_ALPHA |
| Customer | Customer_A |
| SLA Tier | Gold |
| Start | 2024-03-01 18:00 |
| End | 2024-03-01 21:00 |
| Duration | 3 hours |
| Severity | High |
| MTTR | 3h 22m |

## Symptoms Observed
- Throughput dropped from ~850 Mbps baseline to ~210 Mbps (75% reduction)
- Packet drop rate increased from 0.4% to 1.8%
- Active sessions reduced by 30%
- GTP error count elevated: 340 errors/hour vs baseline 12/hour
- Latency increased from 35ms to 95ms

## Root Cause
**Primary:** GGSN-JKT-01 routing table corruption following an unscheduled maintenance window at 17:45. Traffic destined for APN_ALPHA was partially blackholed at the GGSN layer.

**Contributing Factor:** No pre-maintenance traffic drain was performed. Sessions were not migrated to GGSN-JKT-02 before maintenance began.

## Causal Chain
```
Maintenance window started (17:45)
  → GGSN-JKT-01 routing table flushed
  → APN_ALPHA traffic partially blackholed
  → GTP tunnel re-establishment failures
  → Active session drop (−30%)
  → Throughput degradation (−75%)
  → Packet drop rate increase (×4.5)
```

## Impacted Services
- Customer_A primary data APN — all enterprise traffic
- 3 downstream B2B services relying on APN_ALPHA connectivity

## Resolution Steps (SOP Ref: SOP-GGSN-002)
1. Identified GGSN-JKT-01 as fault node via network inventory correlation
2. Drained remaining traffic from GGSN-JKT-01 to GGSN-JKT-02
3. Restored routing table from last known good snapshot
4. Verified GTP tunnel re-establishment — session count recovered
5. Confirmed throughput returned to baseline ±5%
6. Notified Customer_A NOC and filed SLA credit request

## Lessons Learned
- Mandatory traffic drain before any GGSN maintenance
- Add pre-maintenance health check gate in change management workflow
- Alert threshold for GTP error rate too high — missed early signal

## Detection Gap
Alert fired at 18:45 — 1 hour after anomaly start. Early GTP error spike (18:05) was below threshold.
