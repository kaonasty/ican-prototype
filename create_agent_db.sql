-- ============================================================
-- ICAN AGENT DATABASE SCHEMA
-- Purpose-built for AI agent queries — pre-joined, clean, fast
-- ============================================================

-- 1. CUSTOMERS — master customer reference
CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY, -- e.g. 'BCA', 'MANDIRI'
    corporate_name TEXT NOT NULL, -- 'PT BANK CENTRAL ASIA TBK'
    account_name TEXT, -- short name: 'Bank BCA'
    industry TEXT, -- 'BANKING', 'RETAIL', etc.
    customer_class TEXT, -- 'GOLD', 'SILVER', 'BRONZE'
    flag TEXT DEFAULT 'B2B',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. APN — one row per APN, already joined with customer
CREATE TABLE IF NOT EXISTS apn (
    apn_id TEXT PRIMARY KEY, -- 'M2MGBRATMBCA512'
    customer_id TEXT REFERENCES customers (customer_id),
    corporate_name TEXT NOT NULL, -- denormalized for fast queries
    product_type TEXT, -- 'APN', 'DIRECT-PEERING', 'SVC'
    module TEXT, -- 'ggbrn4', 'ggtbs5'
    network_instance TEXT, -- 'Gi-SWAMANDIRI-Vr'
    pdp_type TEXT DEFAULT 'ipv4',
    max_dl_kbps INTEGER,
    max_ul_kbps INTEGER,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. DETECTED EVENTS — cleaned version of agent-knowledge.detected_events
CREATE TABLE IF NOT EXISTS detected_events (
    event_id TEXT PRIMARY KEY,
    event_time TIMESTAMPTZ NOT NULL,
    customer_id TEXT REFERENCES customers (customer_id),
    corporate_name TEXT, -- denormalized
    apn_id TEXT REFERENCES apn (apn_id),
    module TEXT NOT NULL, -- 'ggtbs5', 'ggbrn4'
    usecase_category TEXT NOT NULL, -- 'APN_RESULTCODE', 'APN_COUNTER'
    severity TEXT NOT NULL, -- 'CRITICAL', 'MAJOR'
    rule_name TEXT,
    description TEXT,
    event_detail JSONB, -- structured detail when available
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_events_time ON detected_events (event_time DESC);

CREATE INDEX IF NOT EXISTS idx_events_customer ON detected_events (customer_id);

CREATE INDEX IF NOT EXISTS idx_events_apn ON detected_events (apn_id);

CREATE INDEX IF NOT EXISTS idx_events_category ON detected_events (usecase_category, severity);

-- 4. ALERT STATE — open/closed lifecycle per APN anomaly window
CREATE TABLE IF NOT EXISTS alert_state (
    alert_id TEXT PRIMARY KEY,
    customer_id TEXT REFERENCES customers (customer_id),
    corporate_name TEXT NOT NULL,
    apn_id TEXT,
    module TEXT,
    usecase_category TEXT,
    severity TEXT,
    status TEXT DEFAULT 'OPEN', -- 'OPEN', 'CLOSED', 'ACKNOWLEDGED'
    event_count INTEGER DEFAULT 1,
    first_seen TIMESTAMPTZ NOT NULL,
    last_seen TIMESTAMPTZ NOT NULL,
    resolved_at TIMESTAMPTZ,
    assigned_to TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_alerts_status ON alert_state (status);

CREATE INDEX IF NOT EXISTS idx_alerts_customer ON alert_state (customer_id);

-- 5. KPI COUNTERS — pre-aggregated per APN per 5-min window
CREATE TABLE IF NOT EXISTS kpi_counters (
    id BIGSERIAL PRIMARY KEY,
    window_time TIMESTAMPTZ NOT NULL, -- 5-min bucket
    apn_id TEXT REFERENCES apn (apn_id),
    corporate_name TEXT,
    module TEXT,
    pdp_sr FLOAT, -- PDP session success rate %
    eps_sr FLOAT, -- EPS session success rate %
    gy_sr FLOAT, -- Gy success rate %
    gx_sr FLOAT,
    pdp_active_users INTEGER,
    eps_active_users INTEGER,
    pdp_sr_failure INTEGER,
    pdp_sr_success INTEGER,
    ue_count INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_kpi_time ON kpi_counters (window_time DESC);

CREATE INDEX IF NOT EXISTS idx_kpi_apn ON kpi_counters (apn_id, window_time DESC);

-- 6. RESULT CODES — per APN per window, diameter result codes
CREATE TABLE IF NOT EXISTS result_codes (
    id BIGSERIAL PRIMARY KEY,
    window_time TIMESTAMPTZ NOT NULL,
    apn_id TEXT REFERENCES apn (apn_id),
    corporate_name TEXT,
    module TEXT,
    result_2xxx INTEGER DEFAULT 0, -- success codes
    result_3xxx INTEGER DEFAULT 0, -- redirect
    result_4xxx INTEGER DEFAULT 0, -- client error
    result_5xxx INTEGER DEFAULT 0, -- server error
    result_4010 INTEGER DEFAULT 0, -- specific: user unknown
    result_5010 INTEGER DEFAULT 0, -- specific: unable to comply
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rc_time ON result_codes (window_time DESC);

CREATE INDEX IF NOT EXISTS idx_rc_apn ON result_codes (apn_id, window_time DESC);

-- 7. DETECTION RULES — what rules fire alerts
CREATE TABLE IF NOT EXISTS detection_rules (
    rule_id TEXT PRIMARY KEY,
    rule_name TEXT NOT NULL,
    usecase_category TEXT NOT NULL,
    ne_type TEXT, -- 'GGSN', 'EBR'
    description TEXT,
    threshold_field TEXT, -- 'pdp_sr', 'gy_sr', etc.
    threshold_op TEXT, -- 'less_than', 'greater_than'
    threshold_value FLOAT,
    severity TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 8. RCA LOG — closed incident knowledge (feeds back to vector store)
CREATE TABLE IF NOT EXISTS rca_log (
    rca_id TEXT PRIMARY KEY,
    alert_id TEXT REFERENCES alert_state (alert_id),
    customer_id TEXT REFERENCES customers (customer_id),
    apn_id TEXT,
    incident_date DATE NOT NULL,
    summary TEXT,
    root_cause TEXT,
    resolution TEXT,
    sop_reference TEXT,
    duration_minutes INTEGER,
    created_by TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);