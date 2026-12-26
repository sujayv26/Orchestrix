# Orchestrix AI — Frontend Visual QA Checklist

## Shell gate

- Compare the wordmark, project tabs, workspace panel, primary content and contextual panel against the approved desktop and mobile Figma frames. Use real endpoint data in the implementation.
- Inspect desktop, tablet and mobile. Verify text and column reflow, scrolling at narrow widths, focus visibility, portal themes and touch target size. Check both themes and browser zoom.
- Tab through the shell. Verify active navigation, skip-to-main, focus movement into modal sheets, Escape and focus return. Confirm accessible names on icon controls.
- Verify loading, signed-out, backend outage, empty workspaces and selected-resource failures. Do not show scoped data before session verification or after account loss. Confirm the existing Jinja links open.
- Check that `prefers-reduced-motion` removes sheet movement without changing interaction semantics.
- Run lint, formatting, TypeScript, component tests, build and applicable backend regressions. Retain desktop, tablet and mobile screenshots outside source control unless requested.

## Later workflow gates

Verify equivalent graph/list navigation, before/after proposal labels and evidence provenance. Test a stale proposal, timed-out planner, ambiguous blocker, unavailable evidence, duplicate approval and concurrent project edit against disposable data. WCAG 2.2 AA remains a release target and requires a full assessment during workflow implementation.
