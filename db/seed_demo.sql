-- Demo org scaffolding for local Postgres pilots (M2->M3).
-- tenants/roles/candidates are provisioning data — the engine only ever
-- sees their ids; FK constraints make the org boundary real in the DB.
-- Flawed proposals register via POST /v1/proposals (platform assets).

INSERT INTO tenants (id, slug, display_name, created_at)
VALUES ('demo-tenant', 'demo', 'Demo Tenant', '2026-12-25T00:00:00Z')
ON CONFLICT (id) DO NOTHING;

INSERT INTO roles (id, tenant_id, title, domain, public_slug)
VALUES ('demo-role', 'demo-tenant', 'Operations Analyst', 'ops', 'demo-ops-analyst')
ON CONFLICT (id) DO NOTHING;

INSERT INTO candidates (id, tenant_id, external_ref, display_name)
VALUES ('demo-candidate', 'demo-tenant', 'ats-demo-1', 'Demo Candidate')
ON CONFLICT (id) DO NOTHING;
