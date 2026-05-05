# RCA Report — Incident 2024-005
## Summary
Latency spike on APN_EPSILON (Customer_E, Silver SLA) affecting real-time applications.

## Incident Details
| Field | Value |
|---|---|
| Incident ID | INC-2024-005 |
| APN | APN_EPSILON |
| Customer | Customer_E |
| SLA Tier | Silver |
| Start | 2024-02-25 14:00 |
| End | 2024-02-25 17:30 |
| Duration | 3.5 hours |
| Severity | Medium |
| MTTR | 3h 45m |

## Symptoms Observed
- Latency: 35ms baseline → 210ms peak
- Throughput: normal (no degradation)
- Sessions: normal
- Packet drop: normal
- Customer_E reported VoIP call quality degradation

## Root Cause
**Primary:** QoS policy misconfiguration — APN_EPSILON EF (Expedited Forwarding) DSCP marking was overwritten to BE (Best Effort) by a policy template update, causing real-time traffic to be queued behind bulk data transfers.

## Causal Chain
```
QoS policy template update deployed (13:50)
  → APN_EPSILON DSCP marking changed: EF → BE
  → Real-time VoIP packets queued behind bulk data
  → Latency spike: 35ms → 210ms
  → Customer_E VoIP quality degradation
```

## Resolution Steps (SOP Ref: SOP-QOS-002)
1. Customer_E reported VoIP issues at 14:20 — latency confirmed elevated
2. Throughput/session metrics normal → QoS suspected
3. Verified DSCP marking on APN_EPSILON traffic — confirmed BE instead of EF
4. Traced to policy template update at 13:50
5. Reverted QoS policy — DSCP marking restored to EF
6. Latency normalized to 38ms within 5 minutes

## Lessons Learned
- QoS policy updates must include per-APN DSCP verification step
- Add latency alert with QoS correlation in detect layer
- Customer_E SLA includes latency commitment — monitor proactively
