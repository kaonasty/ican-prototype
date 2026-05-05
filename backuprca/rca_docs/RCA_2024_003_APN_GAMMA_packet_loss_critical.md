# RCA Report — Incident 2024-003
## Summary
Critical packet loss event on APN_GAMMA (Customer_C, Gold SLA). Highest severity incident in Q1 2024.

## Incident Details
| Field | Value |
|---|---|
| Incident ID | INC-2024-003 |
| APN | APN_GAMMA |
| Customer | Customer_C |
| SLA Tier | Gold |
| Start | 2024-03-03 04:00 |
| End | 2024-03-03 05:00 |
| Duration | 1 hour |
| Severity | Critical |
| MTTR | 1h 05m |

## Symptoms Observed
- Throughput collapsed to 10% of baseline (~110 Mbps from 1100 Mbps)
- Packet drop rate: 3.6% (vs 0.3% baseline) — ×12 increase
- Active sessions at 50% of baseline
- Latency: 180ms (vs 35ms baseline)
- GTP error count: >2000/hour
- GGSN-SBY-01 showed CPU spike to 98%

## Root Cause
**Primary:** Routing loop between GGSN-SBY-01 and upstream PE router caused by a misconfigured static route pushed via automated config deployment at 03:55.

**Contributing Factor:** Config deployment ran without pre-validation in staging. The misconfigured route caused recursive lookup, consuming GGSN CPU and causing packet forwarding failure.

## Causal Chain
```
Automated config push to GGSN-SBY-01 (03:55)
  → Misconfigured static route installed
  → Routing loop: GGSN-SBY-01 ↔ PE-SBY-01
  → GGSN CPU spike to 98%
  → Packet forwarding engine degraded
  → GTP tunnel errors: >2000/hour
  → Throughput collapse (−90%)
  → Packet loss ×12
  → SLA breach: Customer_C Gold SLA violated
```

## Resolution Steps (SOP Ref: SOP-GGSN-001, SOP-ESCALATION-001)
1. GGSN-SBY-01 CPU alert fired at 04:02 (7-min detection lag)
2. Config diff review identified the static route added at 03:55
3. Rolled back config to previous version — routing loop broken at 04:38
4. GGSN CPU normalized within 3 minutes of rollback
5. GTP tunnels re-established — throughput recovered to 95% of baseline
6. Customer_C escalation call at 04:15 — SLA credit confirmed
7. Post-incident: config deployment pipeline blocked pending validation gate

## SLA Impact
Customer_C Gold SLA breached. Availability commitment violated. SLA credit issued.

## Lessons Learned
- All config deployments must pass staging validation before production push
- GGSN CPU alert threshold was 95% — should be 80% for earlier detection
- Routing loop detection should be automated (BGP/OSPF loop detection tool)
- Off-peak config deployments (03:00-06:00) are highest risk — require dual approval
