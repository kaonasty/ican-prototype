"""
ICAN Agent DB — Mock Data Generator + Ingestion Script
Run: python generate_mock_data.py
Requires: pip install psycopg2-binary faker
"""

import os
import random
import uuid
from datetime import datetime, timedelta, timezone
import psycopg2
from psycopg2.extras import execute_batch
from dotenv import load_dotenv

load_dotenv()

# ── CONFIG ─────────────────────────────────────────────────────
DB_CONFIG = {
    "host":     os.getenv("AGENT_DB_HOST", "localhost"),
    "port":     os.getenv("AGENT_DB_PORT", "5433"),
    "dbname":   os.getenv("AGENT_DB_NAME", "ican"),
    "user":     os.getenv("AGENT_DB_USER", "postgres"),
    "password": os.getenv("AGENT_DB_PASSWORD", "password"),
}

NOW = datetime.now(timezone.utc)

# ── SEED DATA ───────────────────────────────────────────────────

CUSTOMERS = [
    ("BCA",      "PT BANK CENTRAL ASIA TBK",           "Bank BCA",       "BANKING",    "GOLD"),
    ("MANDIRI",  "PT BANK MANDIRI (PERSERO) TBK",       "Bank Mandiri",   "BANKING",    "GOLD"),
    ("BRI",      "PT BANK RAKYAT INDONESIA (PERSERO)",  "Bank BRI",       "BANKING",    "GOLD"),
    ("BNI",      "PT BANK NEGARA INDONESIA (PERSERO)",  "Bank BNI",       "BANKING",    "GOLD"),
    ("BTPN",     "BANK TABUNGAN PENSIUNAN NASIONAL",    "Bank BTPN",      "BANKING",    "SILVER"),
    ("TELKOM",   "PT TELKOM INDONESIA (PERSERO) TBK",   "Telkom",         "TELCO",      "GOLD"),
    ("PLN",      "PT PLN (PERSERO)",                    "PLN",            "ENERGY",     "SILVER"),
    ("PERTAMINA","PT PERTAMINA (PERSERO)",               "Pertamina",      "ENERGY",     "GOLD"),
    ("ASTRA",    "PT ASTRA INTERNATIONAL TBK",          "Astra",          "AUTOMOTIVE", "SILVER"),
    ("VISIONET", "PT VISIONET INTERNASIONAL",           "Visionet",       "FINTECH",    "BRONZE"),
]

APNS = [
    # (apn_id, customer_id, product, module, max_dl, max_ul)
    ("M2MGBRATMBCA512",  "BCA",      "APN", "ggbrn4", 512000,  128000),
    ("M2MBCATSEL",       "BCA",      "APN", "ggtbs5", 256000,  64000),
    ("M2MGBRATMBCA1MB",  "BCA",      "APN", "ggbrn4", 1024000, 256000),
    ("MANDIRI",          "MANDIRI",  "APN", "ggtbs5", 1024000, 256000),
    ("M2MMANDIRI",       "MANDIRI",  "APN", "ggbrn4", 512000,  128000),
    ("M2MBRI",           "BRI",      "APN", "ggtbs5", 512000,  128000),
    ("BRINET",           "BRI",      "APN", "ggbrn4", 256000,  64000),
    ("M2MBNI",           "BNI",      "APN", "ggtbs5", 256000,  64000),
    ("BTPNM2M",          "BTPN",     "APN", "ggbrn4", 128000,  32000),
    ("TELKOMDATA",       "TELKOM",   "APN", "ggtbs5", 2048000, 512000),
    ("PLNM2M",           "PLN",      "APN", "ggbrn4", 512000,  128000),
    ("PERTAMINAM2M",     "PERTAMINA","APN", "ggtbs5", 512000,  128000),
    ("ASTRAM2M",         "ASTRA",    "APN", "ggbrn4", 256000,  64000),
    ("VISIONETAPN",      "VISIONET", "APN", "ggtbs5", 128000,  32000),
]

RULES = [
    ("R001", "GGSN APN RESULT CODE",         "APN_RESULTCODE", "GGSN", "High Diameter error result codes", "result_5xxx", "greater_than", 100, "CRITICAL"),
    ("R002", "APN Result Code - Rule based",  "APN_RESULTCODE", "GGSN", "Specific result code 4010/5010",  "result_4010",  "greater_than", 50,  "MAJOR"),
    ("R003", "APN Counter PDP SR Low",        "APN_COUNTER",    "GGSN", "PDP SR below threshold",          "pdp_sr",       "less_than",    85,  "CRITICAL"),
    ("R004", "APN Counter EPS SR Low",        "APN_COUNTER",    "GGSN", "EPS SR below threshold",          "eps_sr",       "less_than",    85,  "MAJOR"),
    ("R005", "APN Counter Gy SR Low",         "APN_COUNTER",    "GGSN", "Gy SR below threshold",           "gy_sr",        "less_than",    85,  "CRITICAL"),
    ("R006", "KPI Monitoring Gy SR",          "APN_COUNTER",    "GGSN", "Gy SR KPI monitoring",            "gy_sr",        "less_than",    80,  "MAJOR"),
]

RCA_TEMPLATES = [
    ("M2M Gateway firewall restart caused session overload",
     "M2M Gateway node {module} experienced unexpected firewall process restart, causing PDP session establishment failures",
     "Restart M2M Gateway firewall service; verify session table recovery",
     "SOP-GGSN-001"),
    ("EBR Router config error caused APN routing failure",
     "EBR Router misconfiguration during maintenance window caused routing instance to drop APN {apn_id} traffic",
     "Roll back router configuration; verify BGP session re-establishment",
     "SOP-EBR-002"),
    ("Gy interface timeout due to OCS overload",
     "Online Charging System (OCS) overload caused Gy interface timeout, triggering CRITICAL Gy SR drop for {apn_id}",
     "Apply Gy timeout bypass policy; coordinate with OCS team for load reduction",
     "SOP-GY-003"),
    ("GGSN failover failure caused APN degradation",
     "Primary GGSN node {module} failover to standby failed due to heartbeat timeout, causing {apn_id} session drops",
     "Force manual failover; verify heartbeat configuration between primary and standby",
     "SOP-GGSN-004"),
    ("PDP SR degradation due to IP pool exhaustion",
     "IP address pool for APN {apn_id} reached capacity causing new PDP session failures",
     "Expand IP pool allocation; terminate stale sessions",
     "SOP-GGSN-005"),
]


def rand_time(hours_ago_max=24, hours_ago_min=0):
    delta = timedelta(
        hours=random.uniform(hours_ago_min, hours_ago_max),
        minutes=random.uniform(0, 59)
    )
    return NOW - delta


def generate_kpi(apn_id, degraded=False):
    """Generate realistic KPI values, optionally degraded."""
    if degraded:
        pdp_sr = round(random.uniform(55, 84), 2)
        eps_sr = round(random.uniform(55, 84), 2)
        gy_sr  = round(random.uniform(50, 84), 2)
    else:
        pdp_sr = round(random.uniform(88, 99.9), 2)
        eps_sr = round(random.uniform(88, 99.9), 2)
        gy_sr  = round(random.uniform(88, 99.9), 2)

    return {
        "apn_id": apn_id,
        "pdp_sr": pdp_sr,
        "eps_sr": eps_sr,
        "gy_sr":  gy_sr,
        "gx_sr":  round(random.uniform(95, 100), 2),
        "pdp_active_users": random.randint(100, 50000),
        "eps_active_users": random.randint(50,  30000),
        "pdp_sr_failure":   random.randint(0, 500),
        "pdp_sr_success":   random.randint(1000, 20000),
        "ue_count":         random.randint(50, 20000),
    }


def main():
    print("Connecting to DB...")
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    # ── Apply schema ──────────────────────────────────────────
    print("Creating schema...")
    with open("create_agent_db.sql") as f:
        cur.execute(f.read())
    conn.commit()

    # ── 1. CUSTOMERS ──────────────────────────────────────────
    print("Inserting customers...")
    execute_batch(cur, """
        INSERT INTO customers (customer_id, corporate_name, account_name, industry, customer_class)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (customer_id) DO NOTHING
    """, CUSTOMERS)
    conn.commit()

    # ── 2. APNs ───────────────────────────────────────────────
    print("Inserting APNs...")
    apn_rows = [
        (apn_id, cust_id, cust_id, prod, mod, None, "ipv4", dl, ul, "ACTIVE")
        for apn_id, cust_id, prod, mod, dl, ul in APNS
    ]
    execute_batch(cur, """
        INSERT INTO apn (apn_id, customer_id, corporate_name, product_type,
                         module, network_instance, pdp_type,
                         max_dl_kbps, max_ul_kbps, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (apn_id) DO NOTHING
    """, apn_rows)
    conn.commit()

    # ── 3. DETECTION RULES ────────────────────────────────────
    print("Inserting detection rules...")
    execute_batch(cur, """
        INSERT INTO detection_rules
            (rule_id, rule_name, usecase_category, ne_type, description,
             threshold_field, threshold_op, threshold_value, severity)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (rule_id) DO NOTHING
    """, RULES)
    conn.commit()

    # ── 4. KPI COUNTERS (last 48h, every 5 min) ───────────────
    print("Inserting KPI counters (this may take a moment)...")
    # pick 2 APNs to be "degraded" for realism
    degraded_apns = random.sample([a[0] for a in APNS], 2)
    kpi_rows = []
    for apn_id, cust_id, _, module, _, _ in APNS:
        corp = next(c[1] for c in CUSTOMERS if c[0] == cust_id)
        for h in range(48 * 12):  # 48h * 12 five-min buckets
            window = NOW - timedelta(minutes=5 * h)
            # degrade specific APNs for the last 6 hours
            is_degraded = apn_id in degraded_apns and h < 72
            kpi = generate_kpi(apn_id, degraded=is_degraded)
            kpi_rows.append((
                window, apn_id, corp, module,
                kpi["pdp_sr"], kpi["eps_sr"], kpi["gy_sr"], kpi["gx_sr"],
                kpi["pdp_active_users"], kpi["eps_active_users"],
                kpi["pdp_sr_failure"], kpi["pdp_sr_success"], kpi["ue_count"]
            ))

    execute_batch(cur, """
        INSERT INTO kpi_counters
            (window_time, apn_id, corporate_name, module,
             pdp_sr, eps_sr, gy_sr, gx_sr,
             pdp_active_users, eps_active_users,
             pdp_sr_failure, pdp_sr_success, ue_count)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, kpi_rows, page_size=500)
    conn.commit()
    print(f"  → {len(kpi_rows)} KPI rows inserted")

    # ── 5. DETECTED EVENTS (last 24h) ─────────────────────────
    print("Inserting detected events...")
    event_rows = []
    alert_candidates = []

    for apn_id, cust_id, _, module, _, _ in APNS:
        corp = next(c[1] for c in CUSTOMERS if c[0] == cust_id)
        is_degraded = apn_id in degraded_apns
        n_events = random.randint(50, 200) if is_degraded else random.randint(0, 10)

        for _ in range(n_events):
            rule = random.choice(RULES)
            category = rule[2]
            severity = "CRITICAL" if is_degraded else random.choice(["CRITICAL", "MAJOR"])
            etime = rand_time(hours_ago_max=24 if is_degraded else 48)
            event_id = str(uuid.uuid4())
            event_rows.append((
                event_id, etime, cust_id, corp, apn_id,
                module, category, severity, rule[1], rule[3]
            ))

        if is_degraded:
            alert_candidates.append((apn_id, cust_id, corp, module, event_rows))

    execute_batch(cur, """
        INSERT INTO detected_events
            (event_id, event_time, customer_id, corporate_name, apn_id,
             module, usecase_category, severity, rule_name, description)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT (event_id) DO NOTHING
    """, event_rows, page_size=200)
    conn.commit()
    print(f"  → {len(event_rows)} events inserted")

    # ── 6. ALERT STATE (open alerts for degraded APNs) ────────
    print("Inserting alert states...")
    alert_rows = []
    for apn_id, cust_id, corp, module, _ in alert_candidates:
        rule = random.choice(RULES)
        first = rand_time(hours_ago_max=12, hours_ago_min=6)
        last  = rand_time(hours_ago_max=1,  hours_ago_min=0)
        alert_rows.append((
            str(uuid.uuid4()), cust_id, corp, apn_id, module,
            rule[2], "CRITICAL", "OPEN",
            random.randint(50, 300), first, last
        ))

    execute_batch(cur, """
        INSERT INTO alert_state
            (alert_id, customer_id, corporate_name, apn_id, module,
             usecase_category, severity, status,
             event_count, first_seen, last_seen)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, alert_rows)
    conn.commit()
    print(f"  → {len(alert_rows)} open alerts inserted")

    # ── 7. RCA LOG (historical closed incidents) ───────────────
    print("Inserting RCA log...")
    rca_rows = []
    for i in range(15):
        apn_id, cust_id, _, module, _, _ = random.choice(APNS)
        corp = next(c[1] for c in CUSTOMERS if c[0] == cust_id)
        tmpl = random.choice(RCA_TEMPLATES)
        inc_date = (NOW - timedelta(days=random.randint(1, 90))).date()
        alert_id = None  # standalone for now
        rca_rows.append((
            str(uuid.uuid4()), alert_id, cust_id, apn_id, inc_date,
            f"[{cust_id}] APN degradation incident #{i+1}",
            tmpl[1].format(module=module, apn_id=apn_id),
            tmpl[2].format(module=module, apn_id=apn_id),
            tmpl[3],
            random.randint(15, 180),
            "noc-engineer"
        ))

    execute_batch(cur, """
        INSERT INTO rca_log
            (rca_id, alert_id, customer_id, apn_id, incident_date,
             summary, root_cause, resolution, sop_reference,
             duration_minutes, created_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, rca_rows)
    conn.commit()
    print(f"  → {len(rca_rows)} RCA records inserted")

    # ── RESULT CODES ──────────────────────────────────────────
    print("Inserting result codes...")
    rc_rows = []
    for apn_id, cust_id, _, module, _, _ in APNS:
        corp = next(c[1] for c in CUSTOMERS if c[0] == cust_id)
        is_degraded = apn_id in degraded_apns
        for h in range(24 * 12):
            window = NOW - timedelta(minutes=5 * h)
            rc_rows.append((
                window, apn_id, corp, module,
                random.randint(1000, 5000),   # 2xxx success
                random.randint(0, 10),         # 3xxx
                random.randint(50, 300) if is_degraded else random.randint(0, 20),   # 4xxx
                random.randint(50, 500) if is_degraded else random.randint(0, 10),   # 5xxx
                random.randint(10, 100) if is_degraded else random.randint(0, 5),    # 4010
                random.randint(10, 100) if is_degraded else random.randint(0, 5),    # 5010
            ))

    execute_batch(cur, """
        INSERT INTO result_codes
            (window_time, apn_id, corporate_name, module,
             result_2xxx, result_3xxx, result_4xxx, result_5xxx,
             result_4010, result_5010)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, rc_rows, page_size=500)
    conn.commit()
    print(f"  → {len(rc_rows)} result code rows inserted")

    # ── SUMMARY ───────────────────────────────────────────────
    cur.execute("SELECT COUNT(*) FROM customers")
    print(f"\n✓ Done! Summary:")
    print(f"  customers:       {cur.fetchone()[0]}")
    cur.execute("SELECT COUNT(*) FROM apn")
    print(f"  apn:             {cur.fetchone()[0]}")
    cur.execute("SELECT COUNT(*) FROM detected_events")
    print(f"  detected_events: {cur.fetchone()[0]}")
    cur.execute("SELECT COUNT(*) FROM alert_state WHERE status='OPEN'")
    print(f"  open alerts:     {cur.fetchone()[0]}")
    cur.execute("SELECT COUNT(*) FROM kpi_counters")
    print(f"  kpi_counters:    {cur.fetchone()[0]}")
    cur.execute("SELECT COUNT(*) FROM result_codes")
    print(f"  result_codes:    {cur.fetchone()[0]}")
    cur.execute("SELECT COUNT(*) FROM rca_log")
    print(f"  rca_log:         {cur.fetchone()[0]}")
    cur.execute("SELECT apn_id FROM apn WHERE apn_id = ANY(%s)", (degraded_apns,))
    print(f"\n  ⚠ Degraded APNs (has open alerts): {degraded_apns}")
    print("\n✓ Agent DB ready. Update .env and run agent.py")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()