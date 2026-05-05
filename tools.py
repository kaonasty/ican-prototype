# tools.py — ICAN Agent Tools
# Queries the purpose-built ican_agent DB (clean schema, no joins needed)

import os
import psycopg2
from dotenv import load_dotenv
from langchain.tools import tool

load_dotenv()


def get_conn():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5433"),
        dbname=os.getenv("DB_NAME", "ican"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "password"),
    )


@tool
def get_customer_info(corporate: str) -> str:
    """
    Look up customer profile and list of APNs they own.
    ALWAYS call this first when a customer name is mentioned —
    it gives you the exact APN IDs needed for other tools.
    Input: customer/corporate name (e.g. 'BCA', 'Mandiri', 'PLN').
    Returns: customer profile with all APN IDs, industry, class.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            # Customer profile
            cur.execute(
                """
                SELECT c.customer_id, c.corporate_name, c.account_name,
                       c.industry, c.customer_class
                FROM customers c
                WHERE c.corporate_name ILIKE %s
                   OR c.account_name ILIKE %s
                   OR c.customer_id ILIKE %s
                LIMIT 5
                """,
                (f"%{corporate}%", f"%{corporate}%", f"%{corporate}%"),
            )
            customers = cur.fetchall()

            if not customers:
                return f"No customer found matching '{corporate}'. Try a different name or abbreviation."

            result = ""
            for cust in customers:
                cust_id = cust[0]
                result += (
                    f"Customer: {cust[1]} ({cust[0]})\n"
                    f"  Account: {cust[2]} | Industry: {cust[3]} | Class: {cust[4]}\n"
                )

                # APNs for this customer
                cur.execute(
                    """
                    SELECT apn_id, product_type, module, status,
                           max_dl_kbps, max_ul_kbps
                    FROM apn
                    WHERE customer_id = %s
                    ORDER BY apn_id
                    """,
                    (cust_id,),
                )
                apns = cur.fetchall()
                if apns:
                    result += f"  APNs ({len(apns)}):\n"
                    for a in apns:
                        result += (
                            f"    - {a[0]} | Product: {a[1]} | "
                            f"Module: {a[2]} | Status: {a[3]}\n"
                        )
                else:
                    result += "  No APNs registered.\n"

    return result


@tool
def get_active_alerts(corporate: str) -> str:
    """
    Get open alerts and recent detected events for a B2B customer.
    Use when asked about current anomalies or issues for a customer.
    Input: corporate name or customer_id (e.g. 'BCA', 'Mandiri').
    Returns: open alerts with APN, severity, duration, and event counts.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:

            # Open alerts from alert_state
            cur.execute(
                """
                SELECT corporate_name, apn_id, module, usecase_category,
                       severity, status, event_count,
                       first_seen, last_seen,
                       EXTRACT(EPOCH FROM (last_seen - first_seen))/60 as duration_min
                FROM alert_state
                WHERE status = 'OPEN'
                  AND (corporate_name ILIKE %s OR customer_id ILIKE %s)
                ORDER BY first_seen DESC
                LIMIT 10
                """,
                (f"%{corporate}%", f"%{corporate}%"),
            )
            alert_rows = cur.fetchall()

            # Recent detected events (last 24h)
            cur.execute(
                """
                SELECT apn_id, module, usecase_category, severity,
                       rule_name, COUNT(*) as cnt,
                       MAX(event_time) as latest
                FROM detected_events
                WHERE (corporate_name ILIKE %s OR customer_id ILIKE %s)
                  AND event_time >= NOW() - INTERVAL '24 hours'
                GROUP BY apn_id, module, usecase_category, severity, rule_name
                ORDER BY cnt DESC
                LIMIT 10
                """,
                (f"%{corporate}%", f"%{corporate}%"),
            )
            event_rows = cur.fetchall()

    result = ""

    if alert_rows:
        result += f"OPEN alerts for '{corporate}':\n"
        for r in alert_rows:
            dur = r[9] if r[9] else 0
            result += (
                f"  [{r[4]}] APN: {r[1]} | Module: {r[2]} | "
                f"Category: {r[3]} | Events: {r[6]} | "
                f"Since: {r[7]} | Duration: {dur:.0f} min\n"
            )
    else:
        result += f"No OPEN alerts for '{corporate}'.\n"

    if event_rows:
        result += f"\nRecent event summary (last 24h) for '{corporate}':\n"
        for r in event_rows:
            result += (
                f"  [{r[3]}] {r[2]} on {r[1]} | APN: {r[0]} | "
                f"Rule: {r[4]} | Count: {r[5]} | Latest: {r[6]}\n"
            )
    else:
        result += f"No events in the last 24h for '{corporate}'.\n"

    return result


@tool
def get_correlated_events(apn_id: str) -> str:
    """
    Get detailed event breakdown for a specific APN.
    Use after get_active_alerts to drill into what is happening on a specific APN.
    Input: APN ID (e.g. 'M2MGBRATMBCA512') from alert or customer info.
    Returns: event counts by category and rule, plus result code breakdown.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:

            # Event breakdown by hour
            cur.execute(
                """
                SELECT
                    date_trunc('hour', event_time) AT TIME ZONE 'Asia/Jakarta' as hour,
                    usecase_category, severity, rule_name,
                    COUNT(*) as cnt
                FROM detected_events
                WHERE apn_id ILIKE %s
                  AND event_time >= NOW() - INTERVAL '24 hours'
                GROUP BY hour, usecase_category, severity, rule_name
                ORDER BY hour DESC, cnt DESC
                LIMIT 20
                """,
                (f"%{apn_id}%",),
            )
            event_rows = cur.fetchall()

            # Result code breakdown
            cur.execute(
                """
                SELECT
                    SUM(result_2xxx) as success,
                    SUM(result_4xxx) as client_err,
                    SUM(result_5xxx) as server_err,
                    SUM(result_4010) as code_4010,
                    SUM(result_5010) as code_5010
                FROM result_codes
                WHERE apn_id ILIKE %s
                  AND window_time >= NOW() - INTERVAL '24 hours'
                """,
                (f"%{apn_id}%",),
            )
            rc = cur.fetchone()

    if not event_rows:
        return f"No events found for APN '{apn_id}' in the last 24 hours."

    result = f"Event detail for APN '{apn_id}' (last 24h):\n"
    for r in event_rows:
        result += (
            f"  {r[0]} | [{r[2]}] {r[1]} | Rule: {r[3]} | Count: {r[4]}\n"
        )

    if rc and rc[0]:
        result += f"\nDiameter result codes (last 24h):\n"
        result += (
            f"  Success (2xxx): {int(rc[0]):,} | "
            f"Client err (4xxx): {int(rc[1] or 0):,} | "
            f"Server err (5xxx): {int(rc[2] or 0):,}\n"
            f"  Code 4010 (user unknown): {int(rc[3] or 0):,} | "
            f"Code 5010 (unable to comply): {int(rc[4] or 0):,}\n"
        )

    return result


@tool
def get_apn_counter_trend(apn_id: str, hours: int = 24) -> str:
    """
    Get KPI metrics for a specific APN over the last N hours.
    Use to confirm if KPI values are degraded and by how much.
    Input: apn_id (e.g. 'M2MGBRATMBCA512'), hours (default 24).
    Returns: PDP SR, EPS SR, Gy SR min/avg — below 85% is concerning.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    apn_id,
                    corporate_name,
                    module,
                    ROUND(AVG(pdp_sr)::numeric, 2)          as avg_pdp_sr,
                    ROUND(MIN(pdp_sr)::numeric, 2)          as min_pdp_sr,
                    ROUND(AVG(eps_sr)::numeric, 2)          as avg_eps_sr,
                    ROUND(MIN(eps_sr)::numeric, 2)          as min_eps_sr,
                    ROUND(AVG(gy_sr)::numeric, 2)           as avg_gy_sr,
                    ROUND(MIN(gy_sr)::numeric, 2)           as min_gy_sr,
                    ROUND(AVG(pdp_active_users)::numeric, 0) as avg_users,
                    ROUND(MAX(pdp_active_users)::numeric, 0) as peak_users,
                    COUNT(*) as data_points
                FROM kpi_counters
                WHERE apn_id ILIKE %s
                  AND window_time >= NOW() - (%s * INTERVAL '1 hour')
                GROUP BY apn_id, corporate_name, module
                ORDER BY avg_pdp_sr ASC
                """,
                (f"%{apn_id}%", hours),
            )
            rows = cur.fetchall()

    if not rows or rows[0][0] is None:
        return f"No KPI data found for APN '{apn_id}' in the last {hours}h."

    result = f"KPI trend for '{apn_id}' (last {hours}h):\n"
    for r in rows:
        # flag degraded values
        pdp_flag = " ⚠ DEGRADED" if r[3] and r[3] < 85 else ""
        eps_flag = " ⚠ DEGRADED" if r[5] and r[5] < 85 else ""
        gy_flag  = " ⚠ DEGRADED" if r[7] and r[7] < 85 else ""

        result += (
            f"  APN: {r[0]} | Customer: {r[1]} | Module: {r[2]}\n"
            f"    PDP SR: avg {r[3]}% / min {r[4]}%{pdp_flag}\n"
            f"    EPS SR: avg {r[5]}% / min {r[6]}%{eps_flag}\n"
            f"    Gy SR:  avg {r[7]}% / min {r[8]}%{gy_flag}\n"
            f"    Users:  avg {r[9]} / peak {r[10]} | Samples: {r[11]}\n"
        )
    return result


@tool
def get_detection_rules(category: str = "") -> str:
    """
    Get active detection rules — explains what thresholds trigger alerts.
    Use to explain to the engineer WHY an alert fired and what the threshold is.
    Input: usecase category (e.g. 'APN_COUNTER', 'APN_RESULTCODE') or empty for all.
    Returns: rule names, thresholds, and severity levels.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            query = """
                SELECT rule_name, usecase_category, ne_type,
                       description, threshold_field, threshold_op,
                       threshold_value, severity
                FROM detection_rules
                WHERE is_active = TRUE
            """
            params = []
            if category:
                query += " AND usecase_category ILIKE %s"
                params.append(f"%{category}%")
            query += " ORDER BY usecase_category, severity DESC LIMIT 20"
            cur.execute(query, params)
            rows = cur.fetchall()

    if not rows:
        return "No active detection rules found."

    result = "Active detection rules:\n"
    for r in rows:
        threshold_desc = ""
        if r[4] and r[5] and r[6]:
            threshold_desc = f" | Threshold: {r[4]} {r[5]} {r[6]}"
        result += (
            f"  [{r[1]}] {r[0]} | NE: {r[2]} | Severity: {r[7]}{threshold_desc}\n"
            f"    {r[3]}\n"
        )
    return result

@tool
def get_all_customers(filter: str = "") -> str:
    """
    List all B2B customers in the system with their APN count.
    Use for: 'how many customers', 'list all customers',
    'which customers do we have', 'show all APNs'.
    Input: optional filter (industry, class) or empty string for all.
    Returns: full customer list with APN counts.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            query = """
                SELECT c.customer_id, c.corporate_name, c.account_name,
                       c.industry, c.customer_class,
                       COUNT(a.apn_id) as apn_count
                FROM customers c
                LEFT JOIN apn a ON a.customer_id = c.customer_id
            """
            params = []
            if filter.strip():
                query += """
                    WHERE c.industry ILIKE %s
                       OR c.customer_class ILIKE %s
                       OR c.corporate_name ILIKE %s
                """
                params = [f"%{filter}%"] * 3

            query += """
                GROUP BY c.customer_id, c.corporate_name,
                         c.account_name, c.industry, c.customer_class
                ORDER BY c.customer_class, c.corporate_name
            """
            cur.execute(query, params)
            rows = cur.fetchall()

    if not rows:
        return "No customers found."

    result = f"Total customers: {len(rows)}\n\n"
    for r in rows:
        result += (
            f"  {r[0]:12} | {r[2]:20} | "
            f"{r[3]:12} | Class: {r[4]:8} | APNs: {r[5]}\n"
        )
    return result


# ← make sure get_all_customers is in this list
TOOLS = [
    get_all_customers,
    get_customer_info,
    get_active_alerts,
    get_correlated_events,
    get_apn_counter_trend,
    get_detection_rules,
]


if __name__ == "__main__":
    print("=== CUSTOMER INFO ===")
    print(get_customer_info.func("BCA"))

    print("\n=== ACTIVE ALERTS ===")
    print(get_active_alerts.func("BCA"))

    print("\n=== CORRELATED EVENTS ===")
    apn = "M2MGBRATMBCA512"
    print(get_correlated_events.func(apn))

    print("\n=== KPI TREND ===")
    print(get_apn_counter_trend.func(apn, 24))

    print("\n=== DETECTION RULES ===")
    print(get_detection_rules.func("APN_COUNTER"))