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

-- Demo API keys (DEV ONLY — documented plaintext, never for real pilots):
--   tenant:   rlk_demo_tenant_dev_only   (scope tenant, demo-tenant)
--   platform: rlk_demo_platform_dev_only (scope platform, no tenant)
-- Real keys are minted via `python -m srv.provision` and shown once.
INSERT INTO api_keys (id, tenant_id, scope, key_hash, label, created_at, revoked_at)
VALUES
  ('key_demo_tenant', 'demo-tenant', 'tenant',
   'ee29b6473118eabed13617eebc1395562ded250f24727471d3478a70a79da16b',
   'demo tenant dev key', '2026-12-25T00:00:00Z', NULL),
  ('key_demo_platform', NULL, 'platform',
   '5c52405fc196e364b17def5159a47d83af6c61375088f4b44467fef9ac39668d',
   'demo platform dev key', '2026-12-25T00:00:00Z', NULL)
ON CONFLICT (id) DO NOTHING;
