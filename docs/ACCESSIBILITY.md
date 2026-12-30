# Accessibility — WCAG 2.1 AA status + manual pass script

## Automated pass (done, `ccc12aa`)

| Area | State |
|---|---|
| Contrast | All text ≥4.5:1 — deep-variant tokens on paper (`vermilion-deep`, `seal-deep`, `amber-deep`), brightened `vermilion-night` + `night-dim` on the night register |
| Landmarks | `main` on every page (`id="main"`), skip link first in tab order |
| Forms | Real `<label>` on login + feedback fields; `aria-label` on compact ops toolbars |
| Live regions | `role="alert"` on errors, `role="status"` on async confirmations |
| Focus | Global `:focus-visible` ring |
| Motion | `prefers-reduced-motion` honored |

The checklist below is the **manual** pass — run it before the M3
pilot with real users. Automated contrast math can't verify keyboard
flow or screen-reader narration.

## Manual pass — NVDA (Windows) / VoiceOver (macOS)

Setup: NVDA + Firefox/Chrome, or VoiceOver (Cmd+F5) + Safari.

### 1. Login — `/login`
- [ ] Tab order: skip link → username → password → submit → passphrase toggle
- [ ] Screen reader announces each label, not just placeholders
- [ ] Failed login announces the error (`role="alert"`), focus stays usable
- [ ] The account/passphrase toggle announces as a button

### 2. Pipeline — `/pipeline`
- [ ] Skip link jumps to `#main` (one Tab + Enter)
- [ ] Assign form: all three selects announce their `aria-label`
  (candidate / role / flawed proposal) and the due input
- [ ] `+ candidate` / `+ role` / `+ recruiter` inline forms are reachable
  and labeled
- [ ] "signed in as … · sign out" reads as text + button
- [ ] Assessment rows: status tag, names, and all action buttons
  (Mint invite, Report, Proof-of-work, hired/rejected, revoke)
  announce clearly
- [ ] An engine error announces via `role="alert"`

### 3. Candidate invite — `/a/{token}`
- [ ] The proposal body is readable start-to-finish in browse mode
- [ ] Selection → comment/replace/delete is operable keyboard-only —
  **verify carefully**: marking flows often rely on pointer selection;
  if a keyboard path is missing, file it as a pilot blocker
- [ ] Submit announces the sealed confirmation (with the attestation)
- [ ] Past-due invite shows the friendly closed state, announced as text

### 4. Feedback — `/feedback`
- [ ] Source select + textarea labels announce
- [ ] Success confirmation announces via `role="status"`
- [ ] Error announces via `role="alert"`

### 5. Marketing pages — `/`, `/product`, `/pricing`, `/candidates`, `/security`
- [ ] Skip link present, `#main` target works
- [ ] Heading order is sane (h1 → h2, no jumps)
- [ ] Nav collapse at mobile widths still exposes links to AT
- [ ] All links describe destination, not "click here"

### 6. Keyboard-only sweep (no screen reader)
- [ ] Full loop reachable: login → assign → mint → candidate mark →
  submit → report — never a dead end
- [ ] Focus visible on every interactive element
- [ ] No focus traps in toolbars or forms

### 7. Reduced motion + zoom
- [ ] `prefers-reduced-motion: reduce` — no animation essentials lost
- [ ] 200% browser zoom — layout doesn't clip toolbars or the assign row

## Known gaps (honest list)

- **Candidate marking flow** — selection-driven editing may not be
  fully keyboard-operable; verify in step 3 and treat a failure as a
  pilot blocker.
- **Report expander** is a `<pre>` JSON dump — readable but not
  structured for AT; a table/summary view is the proper fix.
- Error messages are terse engine strings, not always human-phrased.

## Sign-off

| Date | Tester | Build | Result | Notes |
|---|---|---|---|---|
| | | | | |
