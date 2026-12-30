-- Redline — PostgreSQL 16 schema (pilot persistence layer).
-- Mirrors src/schemas.py; tests/test_db_schema.py enforces parity.
-- Tenants own their rows; flawed_proposals are platform assets (no tenant).
-- ISO-8601 timestamps are stored as text: audit digests and export
-- checksums commit to the wire string, so values must round-trip
-- byte-exact (timestamptz would normalize "...Z" to "+00:00").
CREATE TABLE IF NOT EXISTS tenants (
    id           text PRIMARY KEY,
    slug         text NOT NULL UNIQUE,
    display_name text NOT NULL,
    created_at   text NOT NULL
);

CREATE TABLE IF NOT EXISTS roles (
    id          text PRIMARY KEY,
    tenant_id   text NOT NULL REFERENCES tenants(id),
    title       text NOT NULL,
    domain      text NOT NULL,
    public_slug text NOT NULL
);
CREATE INDEX IF NOT EXISTS roles_tenant_idx ON roles (tenant_id);

CREATE TABLE IF NOT EXISTS candidates (
    id           text PRIMARY KEY,
    tenant_id    text NOT NULL REFERENCES tenants(id),
    external_ref text NOT NULL,
    display_name text NOT NULL
);
CREATE INDEX IF NOT EXISTS candidates_tenant_idx ON candidates (tenant_id);

-- Platform asset (proprietary-resources moat): no tenant_id.
CREATE TABLE IF NOT EXISTS flawed_proposals (
    id          text PRIMARY KEY,
    library_key text NOT NULL,
    version     integer NOT NULL CHECK (version >= 1),
    domain      text NOT NULL,
    title       text NOT NULL,
    body        text NOT NULL,
    result_tag  text NOT NULL,
    UNIQUE (library_key, version)
);

CREATE TABLE IF NOT EXISTS planted_flaws (
    id                text NOT NULL,
    proposal_id       text NOT NULL REFERENCES flawed_proposals(id) ON DELETE CASCADE,
    PRIMARY KEY (proposal_id, id),
    ordinal           integer NOT NULL,
    kind              text NOT NULL,
    severity          text NOT NULL,
    anchor_start      integer NOT NULL CHECK (anchor_start >= 0),
    anchor_end        integer NOT NULL CHECK (anchor_end > anchor_start),
    description       text NOT NULL,
    ground_truth_fix  text NOT NULL
);
CREATE INDEX IF NOT EXISTS planted_flaws_proposal_idx ON planted_flaws (proposal_id);

CREATE TABLE IF NOT EXISTS assessments (
    id           text PRIMARY KEY,
    tenant_id    text NOT NULL REFERENCES tenants(id),
    candidate_id text NOT NULL REFERENCES candidates(id),
    role_id      text NOT NULL REFERENCES roles(id),
    proposal_id  text NOT NULL REFERENCES flawed_proposals(id),
    status       text NOT NULL,
    assigned_at  text NOT NULL,
    due_at       text NOT NULL
);
CREATE INDEX IF NOT EXISTS assessments_tenant_idx ON assessments (tenant_id);
CREATE INDEX IF NOT EXISTS assessments_candidate_idx ON assessments (candidate_id);

CREATE TABLE IF NOT EXISTS submissions (
    id            text PRIMARY KEY,
    tenant_id     text NOT NULL REFERENCES tenants(id),
    assessment_id text NOT NULL REFERENCES assessments(id),
    submitted_at  text NOT NULL
);
CREATE INDEX IF NOT EXISTS submissions_tenant_idx ON submissions (tenant_id);

-- Child rows carry an ordinal to preserve tuple ordering.
CREATE TABLE IF NOT EXISTS edits (
    submission_id text NOT NULL REFERENCES submissions(id) ON DELETE CASCADE,
    ordinal       integer NOT NULL,
    kind          text NOT NULL,
    anchor_start  integer NOT NULL CHECK (anchor_start >= 0),
    anchor_end    integer NOT NULL CHECK (anchor_end > anchor_start),
    before_text   text NOT NULL,
    after_text    text NOT NULL,
    at            text NOT NULL,
    PRIMARY KEY (submission_id, ordinal)
);

CREATE TABLE IF NOT EXISTS comments (
    submission_id text NOT NULL REFERENCES submissions(id) ON DELETE CASCADE,
    ordinal       integer NOT NULL,
    anchor_start  integer NOT NULL CHECK (anchor_start >= 0),
    anchor_end    integer NOT NULL CHECK (anchor_end > anchor_start),
    text          text NOT NULL,
    at            text NOT NULL,
    PRIMARY KEY (submission_id, ordinal)
);

-- Raw AI prompt text is never stored: payload_hash only (THREAT_MODEL).
CREATE TABLE IF NOT EXISTS telemetry_events (
    submission_id text NOT NULL REFERENCES submissions(id) ON DELETE CASCADE,
    ordinal       integer NOT NULL,
    kind          text NOT NULL,
    at            text NOT NULL,
    payload_hash  text NOT NULL,
    PRIMARY KEY (submission_id, ordinal)
);

CREATE TABLE IF NOT EXISTS score_reports (
    id             text PRIMARY KEY,
    tenant_id      text NOT NULL REFERENCES tenants(id),
    assessment_id  text NOT NULL REFERENCES assessments(id),
    rubric_version text NOT NULL,
    result_tag     text NOT NULL,
    created_at     text NOT NULL
);
CREATE INDEX IF NOT EXISTS score_reports_tenant_idx ON score_reports (tenant_id);

CREATE TABLE IF NOT EXISTS rubric_scores (
    report_id text NOT NULL REFERENCES score_reports(id) ON DELETE CASCADE,
    ordinal   integer NOT NULL,
    dimension text NOT NULL,
    score     double precision NOT NULL CHECK (score >= 0),
    max_score double precision NOT NULL DEFAULT 1.0,
    evidence  jsonb NOT NULL DEFAULT '[]',
    PRIMARY KEY (report_id, dimension)
);

-- ATS-reported hiring decisions (ee/calibration): one terminal
-- decision per assessment; latest write wins, audit chain attests all.
CREATE TABLE IF NOT EXISTS outcomes (
    assessment_id text PRIMARY KEY REFERENCES assessments(id) ON DELETE CASCADE,
    tenant_id     text NOT NULL REFERENCES tenants(id),
    decision      text NOT NULL,
    at            text NOT NULL
);
CREATE INDEX IF NOT EXISTS outcomes_tenant_idx ON outcomes (tenant_id);

-- API credentials (srv/auth): only the SHA-256 of the bearer is stored.
-- scope 'platform' = proposal-library admin (tenant_id NULL);
-- scope 'tenant' = bound to one tenant's rows.
CREATE TABLE IF NOT EXISTS api_keys (
    id         text PRIMARY KEY,
    tenant_id  text REFERENCES tenants(id),
    scope      text NOT NULL CHECK (scope IN ('tenant', 'platform')),
    key_hash   text NOT NULL UNIQUE,
    label      text NOT NULL,
    created_at text NOT NULL,
    revoked_at text
);
CREATE INDEX IF NOT EXISTS api_keys_tenant_idx ON api_keys (tenant_id);

-- Candidate invite tokens (srv/candidate): one rlc_ credential per
-- assessment; SHA-256 hash only. Revocable per-invite.
CREATE TABLE IF NOT EXISTS candidate_tokens (
    id            text PRIMARY KEY,
    assessment_id text NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    token_hash    text NOT NULL UNIQUE,
    label         text NOT NULL DEFAULT '',
    created_at    text NOT NULL,
    revoked_at    text
);
CREATE INDEX IF NOT EXISTS candidate_tokens_assessment_idx
    ON candidate_tokens (assessment_id);

-- Recruiter users (srv/users): per-person dashboard identity; PBKDF2
-- password hash only. Usernames are globally unique so an open login
-- endpoint can resolve the tenant without a hint.
CREATE TABLE IF NOT EXISTS users (
    id            text PRIMARY KEY,
    tenant_id     text NOT NULL REFERENCES tenants(id),
    username      text NOT NULL UNIQUE,
    display_name  text NOT NULL,
    password_hash text NOT NULL,
    created_at    text NOT NULL,
    disabled_at   text
);
CREATE INDEX IF NOT EXISTS users_tenant_idx ON users (tenant_id);

-- Recruiter sessions (srv/users): opaque rls_ bearer minted at login;
-- SHA-256 hash only, revocable — the web tier holds the plaintext in
-- an HttpOnly cookie and resolves it per request for X-Actor.
CREATE TABLE IF NOT EXISTS user_sessions (
    id         text PRIMARY KEY,
    user_id    text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash text NOT NULL UNIQUE,
    created_at text NOT NULL,
    expires_at text NOT NULL,
    revoked_at text
);
CREATE INDEX IF NOT EXISTS user_sessions_user_idx
    ON user_sessions (user_id);

-- Pilot feedback (srv/feedback): open intake — tenant_id is "" when
-- the writer holds no key (deliberately not a tenants FK).
CREATE TABLE IF NOT EXISTS feedback (
    id        text PRIMARY KEY,
    tenant_id text NOT NULL DEFAULT '',
    source    text NOT NULL,
    body      text NOT NULL,
    at        text NOT NULL
);

-- Hash-chained audit trail (ADR-003): seq + digest links.
CREATE TABLE IF NOT EXISTS audit_events (
    seq          bigint PRIMARY KEY,
    at           text NOT NULL,
    actor        text NOT NULL,
    action       text NOT NULL,
    entity_type  text NOT NULL,
    entity_id    text NOT NULL,
    tenant_id    text NOT NULL,
    payload      jsonb NOT NULL DEFAULT '{}',
    prev_digest  text NOT NULL,
    digest       text NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_events_tenant_idx ON audit_events (tenant_id);
