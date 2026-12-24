# Terracotta Clay Restyle Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restyle the dashboard in Terracotta clay with the zigzag logo, without changing layout or features.
**Architecture:** Token values in `web/src/tokens.css` drive every colour; clay surfaces are new shadow tokens applied in `web/src/app.css`; the logo is one inline SVG component reused by the top bar and mirrored in `favicon.svg`.
**Tech Stack:** React 19, Vite 8, plain CSS.
**Spec:** `docs/superpowers/specs/2026-12-24-terracotta-clay-design.md`

## Global Constraints
- Light: base `#EDE6DF`, card `#F4EEE8`, ink `#2A211C`, muted `#6E6058`, accent `#C8562A`. Dark: base `#1A1512`, card `#231C18`, ink `#F1E8E0`, muted `#A8988C`, accent `#E07040`.
- Clay on the frame only; tables flat. Accent only on scores, the selected tab, the primary button; text on accent is ink-dark.
- Font: Outfit for text; numbers keep Geist Mono tabular digits.
- Every colour through a token; dark values in both the `[data-mode="dark"]` block and the `prefers-color-scheme` block.

## Review Focus
1. Muted text on card and base in both modes must reach 4.5:1 (checked by the contrast script in Task 1).
2. Focus rings must stay visible on clay controls in both modes (checked in Task 3 screenshots).
3. Sticky row headers in the score grid must take the new card colour, or they show through (Task 2).
4. The Trends chart lines and tooltip must stay readable in dark mode (Task 3 screenshots).
5. Phone width (500px) must not scroll sideways after clay padding is added (Task 3 screenshots).

---

### Task 1: Palette, clay tokens and font
**Files:** Modify `web/src/tokens.css`, `web/index.html`
- [ ] Map spec colours onto existing tokens: paper = base, cotton = card, paper-2/paper-3 = base shaded for grooves, ink, ink-2, muted, rule, accent and accent-2 = accent, focus = accent, accent-ink = ink-dark.
- [ ] Add `--clay-out`, `--clay-in`, `--clay-puff` per mode (values from the approved mockup `terracotta-top5.html`).
- [ ] `--font-display` = "Outfit"; swap the Fontshare link for Google Fonts Outfit 400/500/600/700.
- [ ] Contrast check: `python3` script computing WCAG ratio for ink, ink-2, muted on paper and cotton, and ink-dark on accent, both modes. Expected: every pair ≥ 4.5.

### Task 2: Clay surfaces
**Files:** Modify `web/src/app.css`
- [ ] Top bar becomes a floating clay pill; view links sit in an inset groove with the current one raised.
- [ ] Test tabs, buttons, selects, fund test cards, the tooltip and score-grid/list panels get `--clay-out`; score grooves `--clay-in`; score fill = accent with `--clay-puff`. Table rows stay flat.
- [ ] Sticky `.row-head` background = card colour.
- [ ] Update the stamp comment at the top of `app.css` to name the Terracotta clay theme.

### Task 3: Logo, favicon, verification
**Files:** Create `web/src/Logo.tsx`; modify `web/src/App.tsx`, `web/public/favicon.svg`
- [ ] `Logo({ size }: { size: number })`: zigzag SVG from the spec, strokes `var(--color-accent)` and `var(--color-ink)`, `aria-hidden`; placed before the wordmark.
- [ ] `favicon.svg`: same mark on a card-coloured rounded square, fixed colours.
- [ ] `npm run build` and `npx oxlint src` pass.
- [ ] Headless Chrome screenshots at 1280 and 500 wide, light and dark, of Top 5, Ranking, Fund and Trends; check Review Focus 2–5.
- [ ] Deploy only after the user has seen the screenshots.
