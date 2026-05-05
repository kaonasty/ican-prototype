# RCA Report — Incident 2024-004
## Summary
Intermittent packet drops on APN_DELTA (Customer_D, Bronze SLA) over 6-hour window.

## Incident Details
| Field | Value |
|---|---|
| Incident ID | INC-2024-004 |
| APN | APN_DELTA |
| Customer | Customer_D |
| SLA Tier | Bronze |
| Start | 2024-02-28 10:00 |
| End | 2024-02-28 16:00 |
| Duration | 6 hours |
| Severity | Low |
| MTTR | 6h 30m |

## Symptoms Observed
- Packet drop rate oscillating: 1.1% → 3.5% every ~45 minutes
- Throughput stable on average but high variance
- Sessions stable — no session count anomaly
- Pattern correlated with specific GGSN-JKT-02 traffic windows

## Root Cause
**Primary:** Spanning Tree Protocol (STP) topology change on access switch connected to GGSN-JKT-02 causing periodic MAC table flush and temporary broadcast storm.

## Resolution Steps (SOP Ref: SOP-ACCESS-003)
1. Correlated drop pattern periodicity with STP topology change logs
2. Identified access switch SW-JKT-02-A as STP root bridge instability source
3. Configured PortFast + BPDU Guard on edge ports
4. STP topology stabilized — oscillation ceased

## Lessons Learned
- STP instability is a common but non-obvious source of periodic packet drops
- Access switch STP logs should be included in NOC correlation toolset
