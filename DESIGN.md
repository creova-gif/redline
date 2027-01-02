# Design

Redline's visual world — recorded from the Paper design kit
(`01MATD4FD7S92FQ2HMCPD279TK`) as implemented in `web/`.

## World

**Two registers, one grammar.** The product's own metaphor governs:
a marked-up document.

- **Paper register** (marketing + most product surfaces — pipeline,
  score report, proof, analytics, settings): white ground like a
  printed page, ink text, vermilion strikes and underlines drawn over
  words that should be questioned. Editorial serif display;
  hand-written margin notes; small tracked mono labels like a spec
  sheet.
- **Night register** (the audit ledger + the candidate editing
  session): dark ground, dimmer chrome, the same vermilion for marks,
  cobalt for AI telemetry, green for seals. Monospace-dominant.

## Tokens

| token | value | role |
| --- | --- | --- |
| `--paper` | `#ffffff` | paper ground |
| `--mist` | `#f4f4f6` | raised surface / result bands on paper |
| `--mist-deep` | `#eae9ee` | chart rest-state, fills |
| `--paper-line` | `#e2e1e6` | hairlines on paper |
| `--ink` | `#17161c` | primary text on paper |
| `--ink-soft` | `#3e3d45` | strong secondary text |
| `--ink-dim` | `#6e6d77` | secondary text on paper |
| `--ink-faint` | `#a8a7af` | decorative/low-emphasis only |
| `--night` | `#121114` | app/ops ground |
| `--night-2` | `#1c1b1f` | raised surface on night |
| `--night-line` | `#2e2d33` | hairlines on night |
| `--night-text` | `#f0efe9` | primary text on night |
| `--night-dim` | `#8c8a94` | secondary text on night (AA ≥4.5) |
| `--vermilion` | `#e02b1f` | strikes, large marks (≥24px), borders |
| `--vermilion-deep` | `#b01b12` | vermilion for text/buttons on paper (AA) |
| `--vermilion-night` | `#f2564a` | vermilion for text/hover on night (AA) |
| `--cobalt` | `#2b4be0` | AI telemetry on paper |
| `--cobalt-night` | `#5e72ea` | AI telemetry, links on night |
| `--seal` | `#1f8a4c` | attestation on night; marks |
| `--seal-deep` | `#186e3d` | seal text on paper (AA) |
| `--amber` | `#d98a16` | warnings, op tags on night |
| `--amber-deep` | `#8f5a17` | amber text on paper (AA) |

## Type

Loaded via `next/font` in `web/app/layout.tsx`:

- **Display:** `Instrument Serif` (`--font-display`) — editorial serif
  for headlines, composite scores, pull-lines.
- **UI:** `Inter` (`--font-ui`) — app body text, forms, captions.
- **Mono:** `JetBrains Mono` (`--font-mono`) — labels, data, digests,
  spec text.
- **Hand:** `Caveat` (`--font-hand`) — margin notes / annotations
  only, never body text.

System fallbacks ride along on the CSS vars (`--display`, `--ui`,
`--mono`, `--hand`) so an offline build still renders coherently.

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

**Shared chrome:**

- `OpsNav` (`web/components/OpsNav.tsx`) — wordmark, section tabs,
  signed-in identity, sign-out. Adapts to `.app.night` on the audit
  explorer.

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

**App register** (`.app` scope in `web/app/globals.css`, used by
`pipeline`, `reports`, `analytics`, `settings`, `proof`, and —
under `.app.night` — `audit`):

- `.app-main` / `.app-head` / `.kicker` — page column (68rem),
  section header row, tracked mono kicker.
- `.card` / `.card.dark` / `.card-label` — bordered panel; dark
  variant for plan/attestation emphasis. `.card-label` is the mono
  spec label.
- `.stat` — metric tile (label + large `.value` + `.sub` caption);
  `.stat.dark` for the score→hire lift emphasis tile.
- `.tbl` — hairline-ruled data table; `.num` right-aligns figures.
- `.sbar` — score bar (track + `.fill`, dimension colors: vermilion
  questioned / ink fixed / cobalt directed-AI).
- `.rtag` — result chip: `.fill-ink` (strong), `.fill-seal`,
  `.fill-amber`, `.polish` (vermilion outline).
- `.abtn` / `.abtn.primary` / `.abtn.mini` — buttons; `.primary` is
  vermilion-deep solid.
- `.pill` / `.pill.on` — filter toggles.
- `.field-row` — inline form row (inputs + action).
- `.two-col` / `.rail` — two-column layout with a right rail of
  cards; `.hand-note` for the Caveat margin note in rails.
- `.side-nav` — settings section tabs.
- `.avatar` — member initials chip.

**Night register** (`.app.night` + candidate editor `a/[token]`):

- The audit explorer (`/audit`) restyles the same `.app` classes on
  night tokens — cards swap to `--night-2`, event rows carry
  vermilion (marks) / cobalt (AI) / seal (scores) / dim (system).
- The candidate editing session keeps the original night chrome —
  it is the document-dark workspace by design.
- `OpsAccumulator` — the ops ledger fed by candidate edits.
- Status tags — uppercase tracked mono chips: `STRONG` seal,
  `REVIEW` amber, `OPEN` dim, `SILENT-POLISH` vermilion outline.
- Attestation block — monospace digest in `seal` green.

## Layout & motion

- Marketing + app: 68rem max column, generous vertical rhythm,
  hairline rules between sections; cards are plain-bordered,
  minimal shadow.
- Candidate session: compact night density, document-centric.
- Motion: underline/strike draws left→right (~240ms), seal flip,
  score count-up; `prefers-reduced-motion` collapses all to instant.

## Do / never

- Do strike a real word; never fake a strikethrough glyph.
- Never put flaws/ground-truth/tenant data anywhere visible — surfaces
  are redaction-shaped by construction.
- Never use `--ink-faint` for text that conveys content — decorative/
  marks only.
- Contrast is a release gate: text on paper uses the `*-deep`
  variants (vermilion/seal/amber); on night use `--vermilion-night`
  for vermilion text. `--vermilion` itself is for strikes, large
  display marks and borders.
- Solid buttons sit on `--vermilion-deep` and invert to paper +
  vermilion-deep on hover — never brighten toward `--vermilion`.
