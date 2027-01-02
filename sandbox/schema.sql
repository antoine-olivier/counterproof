-- Counterproof V2 — DuckDB Analytical Schema for Large-Scale Audits (1,000+ Repos)
-- Compatible with DuckDB >= 1.0 (zero external extensions required).

CREATE TABLE IF NOT EXISTS repos (
    repo_id                 VARCHAR PRIMARY KEY,
    url                     VARCHAR NOT NULL,
    default_branch          VARCHAR,
    commit_sha              VARCHAR,
    lean_toolchain          VARCHAR,
    toolchain_major         INTEGER,
    toolchain_minor         INTEGER,
    toolchain_patch         INTEGER,
    is_vulnerable_toolchain BOOLEAN NOT NULL DEFAULT FALSE,
    sources_sha256          VARCHAR,
    first_seen_at           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_audited_at         TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_runs (
    run_id                        VARCHAR PRIMARY KEY,
    repo_id                       VARCHAR NOT NULL REFERENCES repos(repo_id),
    started_at                    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at                   TIMESTAMP,
    duration_ms                   BIGINT,
    execution_mode                VARCHAR NOT NULL, -- trusted_local | bwrap_sandbox | refused
    policy_profile                VARCHAR NOT NULL, -- strict | standard
    execution_status              VARCHAR NOT NULL, -- complete | partial_extraction | timeout | incompatible_format | kernel_disagreement | obstructed_pin_drift | error
    coverage_level                VARCHAR NOT NULL, -- static_only | extracted | single_kernel | multi_kernel
    trust_tier                    VARCHAR NOT NULL, -- indeterminate | t0_paranoid_multi_kernel | t1_pure_kernel | t2_conditional_axioms | t3_extended_tcb_native | t4_incomplete_or_vacuous
    semantic_status               VARCHAR NOT NULL, -- unknown | non_vacuous | suspect | vacuous | refuted
    lean_toolchain                TEXT,
    vulnerable_kernel             BOOLEAN NOT NULL DEFAULT FALSE,
    files_scanned                 INTEGER NOT NULL DEFAULT 0,
    declarations_total            INTEGER NOT NULL DEFAULT 0,
    theorems_total                INTEGER NOT NULL DEFAULT 0,
    empty_target                  BOOLEAN NOT NULL DEFAULT FALSE,
    revalidated_on_patched_kernel BOOLEAN NOT NULL DEFAULT FALSE,
    sources_sha256                VARCHAR NOT NULL,
    sarif_sha256                  VARCHAR NOT NULL,
    receipt_key_id                VARCHAR,
    checks_run                    VARCHAR[],
    checks_missing                VARCHAR[],
    reasons                       VARCHAR[]
);

CREATE TABLE IF NOT EXISTS declarations (
    run_id          VARCHAR NOT NULL REFERENCES audit_runs(run_id),
    file            VARCHAR NOT NULL,
    name            VARCHAR NOT NULL,
    kind            VARCHAR NOT NULL, -- theorem | def | axiom | opaque | inductive | quot
    axioms          VARCHAR[],
    axiom_classes   VARCHAR[],        -- standard | sorry | native_computed | custom_axiom
    is_unsafe       BOOLEAN NOT NULL DEFAULT FALSE,
    compiler_attrs  VARCHAR[],
    junk_value_ops  VARCHAR[],
    unused_hyps     VARCHAR[],
    vacuity_status  VARCHAR NOT NULL, -- PROVEN_VACUOUS | PROVEN_NON_VACUOUS | UNKNOWN
    PRIMARY KEY (run_id, file, name)
);

CREATE TABLE IF NOT EXISTS findings (
    finding_id  BIGINT,
    run_id      VARCHAR NOT NULL REFERENCES audit_runs(run_id),
    rule_id     VARCHAR NOT NULL, -- CP001..CP007
    code        VARCHAR NOT NULL,
    severity    VARCHAR NOT NULL, -- error | warning | note
    file        VARCHAR NOT NULL,
    line        INTEGER NOT NULL,
    col         INTEGER NOT NULL,
    message     VARCHAR NOT NULL
);

-- Analytical helper views
CREATE OR REPLACE VIEW v_repo_latest_verdict AS
SELECT
    r.repo_id,
    r.url,
    a.lean_toolchain,
    a.vulnerable_kernel,
    a.run_id,
    a.execution_status,
    a.coverage_level,
    a.trust_tier,
    a.semantic_status,
    a.theorems_total,
    a.empty_target,
    a.revalidated_on_patched_kernel,
    a.finished_at
FROM repos r
JOIN audit_runs a ON r.repo_id = a.repo_id
WHERE a.finished_at IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY r.repo_id ORDER BY a.started_at DESC, a.run_id DESC) = 1;

CREATE OR REPLACE VIEW v_tier_distribution AS
SELECT
    coverage_level,
    trust_tier,
    semantic_status,
    COUNT(*) AS repo_count
FROM v_repo_latest_verdict
GROUP BY coverage_level, trust_tier, semantic_status
ORDER BY repo_count DESC;
