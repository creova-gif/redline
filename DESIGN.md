# Design

Redline's visual world — recorded from the Paper design kit
(`01MATD4FD7S92FQ2HMCPD279TK`) as implemented in `web/`.

## World

**Two registers, one grammar.** The product's own metaphor governs:
a marked-up document.

- **Paper register** (marketing, candidate-facing moments): light
  ground like a printed page, ink text, vermilion strikes and
  underlines drawn over words that should be questioned. Editorial
  serif display; hand-written margin notes; small tracked mono labels
  like a spec sheet.
- **Night register** (ops surfaces: pipeline, audit ledger, sealed
  attestation): dark ground, dimmer chrome, the same vermilion for
  marks, cobalt for AI telemetry, green for seals. Monospace-dominant.

## Tokens

| token | value | role |
| --- | --- | --- |
| `--paper` | `#f4f1ea` | marketing ground |
| `--paper-line` | `#e4e0d4` | hairlines on paper |
| `--ink` | `#1a1c20` | primary text on paper (AAA) |
| `--ink-dim` | `#5b5f66` | secondary text on paper |
| `--ink-faint` | `#9a9da2` | decorative/low-emphasis only |
| `--night` | `#0f1115` | app/ops ground |
| `--night-2` | `#161a21` | raised surface on night |
| `--night-line` | `#262c38` | hairlines on night |
| `--night-text` | `#e6e6e6` | primary text on night |
| `--night-dim` | `#8a919a` | secondary text on night (AA ≥4.5) |
| `--vermilion` | `#e23a2e` | strikes, large marks (≥24px), borders |
| `--vermilion-deep` | `#b92d23` | vermilion for text/buttons on paper (AA) |
| `--vermilion-night` | `#f2564a` | vermilion for text/hover on night (AA) |
| `--cobalt` | `#4f7ddb` | AI telemetry, links on night |
| `--seal` | `#3d9a68` | attestation on night; marks |
| `--seal-deep` | `#2c7a50` | seal text on paper (AA) |
| `--amber` | `#f0a35e` | warnings, op tags on night |
| `--amber-deep` | `#8f5a17` | amber text on paper (AA) |

## Type

- **Display:** `Iowan Old Style, Palatino, "Palatino Linotype", Georgia, serif` — editorial serif for marketing display and pull-lines.
- **Hand:** `"Segoe Print", "Bradley Hand", "Comic Sans MS", cursive` — margin notes / annotations only, never body text.
- **UI/mono:** `ui-monospace, SFMono-Regular, Menlo, monospace` — app chrome, labels, data, spec text.

## Marks vocabulary

- `--vermilion` strike-through on words being questioned (the logo
  move: ~~résumé~~ → edit).
- Margin notes in the hand face, rotated ~1–2deg, vermilion or ink-dim.
- Sealed attestations: monospace digest, `seal` green.
- Result tags: uppercase tracked mono chips — `STRONG` seal,
  `REVIEW` amber, `OPEN` dim, `SILENT-POLISH` vermilion outline.

## Components

Normative inventory — new screens compose these before inventing
new shapes.

**Paper register** (`web/components/Marketing.tsx` + `mkt-*` classes):

- `MktNav` / `MktFooter` — shared chrome. Footer carries the feedback
  link; nav collapses to a second row at ≤640px.
- `Strike` — vermilion struck word (the logo move). Use only on real
  words being questioned.
- `MarginNote` — hand-face annotation, rotated ~1–2deg.
- `.mkt-btn` / `.mkt-btn-ghost` — vermilion solid w/ paper text,
  or hairline outline. No dark-on-vermilion.
- `.mkt-card` / `.mkt-card-mono` — plain-bordered panels, minimal
  shadow; mono variant for spec data.
- `.mkt-table` — hairline-ruled data rows.
- `.mkt-login` — single-column form (login, feedback); mono inputs,
  vermilion focus, `.mkt-error` for failures.
- `.mkt-note` / `.mkt-spec` — caption text annotating real data.

**Night register** (`web/app/*` + `web/components/`):

- Ops surfaces reuse the existing app classes (ops chrome, ops
  table, status tags); do not restyle toward paper.
- `OpsAccumulator` — the ops ledger fed by candidate edits.
- Status tags — uppercase tracked mono chips: `STRONG` seal,
  `REVIEW` amber, `OPEN` dim, `SILENT-POLISH` vermilion outline.
- Attestation block — monospace digest in `seal` green.

## Layout & motion

- Marketing: 68rem max column, generous vertical rhythm, hairline
  rules between sections; cards are plain-bordered, minimal shadow.
- App: existing 60rem column, compact ops density.
- Motion: underline/strike draws left→right (~240ms), seal flip,
  score count-up; `prefers-reduced-motion` collapses all to instant.

## Do / never

- Do strike a real word; never fake a strikethrough glyph.
- Never put flaws/ground-truth/tenant data anywhere visible — surfaces
  are redaction-shaped by construction.
- Never use `--ink-faint` for text that conveys content (2.4:1 on
  paper — decorative/marks only).
- Contrast is a release gate: text on paper uses the `*-deep`
  variants (vermilion/seal/amber); on night use `--vermilion-night`
  for vermilion text. `--vermilion` itself is for strikes, large
  display marks and borders.
- Solid buttons sit on `--vermilion-deep` and invert to paper +
  vermilion-deep on hover — never brighten toward `--vermilion`.
