# Redline — 'Edit-a-Flawed-Proposal' Work-Sample Hiring Engine — Product & Architecture Specification

**Slug:** `redline`  
**a16z 2027:** #30 (Specialists get an edge), #35 (Managers recruit in public), #36 (The interview is an edit)  
**YC Fit:** The $15-an-Hour Expert  
**License:** `closed-core`

## 1. Primary Wedge
Replaces résumé screens and generic take-homes with domain-specific, polished proposals containing one or two serious planted flaws (#36)—scoring what candidates question, how they fix it, and how effectively they direct AI—paired with public proof-of-work hiring pages (#35).

## 2. Frontier Research (2025–2026)
Directly targets YC's 'The $15-an-Hour Expert' thesis (equipping capable non-credentialed generalists with AI for specialist work) and a16z's hiring thesis that judgment-under-critique beats polished AI-generated submissions.

## 3. Secondary Markets
- Domain-specialist hiring (freight, compliance, finance, healthcare ops #30)
- Vetting AI-augmented generalists for specialist operational roles
- Internal L&D readiness and promotion assessments

## 4. Architecture & Commercial Split
- **Stack:** TypeScript (Next.js collaborative diff & comment editor), Python (rubric evaluator, AI-collaboration telemetry), PostgreSQL 16.
- **Pricing:** Startup ($400/mo); Enterprise + ATS ($2,200/mo)

| Subsystem | Open-Source / Base | Enterprise / Commercial (`/ee`) |
| :--- | :--- | :--- |
| **Flaw Library** | Closed-core commercial SaaS | Domain-verified flawed memos/PRs/quotes (freight, finance, compliance, ops) |
| **Edit Analytics** | Closed-core commercial SaaS | Telemetry tracking what candidates question, fix & delegate to AI |
| **Recruit in Public** | Closed-core commercial SaaS | Shareable proof-of-work role pages (#35) & ATS outcome calibration |
