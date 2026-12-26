# Orchestrix AI — Frontend UI and UX Specification

## Shell

Use a project masthead, a workspace sidebar, a main reading column, and a contextual inspection pane. The masthead carries the wordmark and project destinations when a real project is selected. The sidebar links to permitted workspace/project destinations and the existing review interface. At medium widths open context in a sheet. At narrow widths open navigation and context in separate modal sheets with named controls, Escape, focus containment and focus return. Keep the mobile reading order header, project navigation, main content.

Use the server's session and resource reads. Distinguish checking, signed out, expired, unavailable and signed-in states. Clear scoped query data on session loss and account change, and clear the old project scope on workspace change. A selected resource gives context only after an authorized response. Use the native sign-in form to resume the current location on expiration. Show workspace settings and membership actions only for a confirmed administrator. Keep the review app available through the workspace navigation.

## Later workflow behavior

- Show committed task status separately from potential downstream risk and separately from user-reported delay. The graph and equivalent text path use the same server result. Display when scheduling was not assessed.
- Connect labelled project briefs and blocker forms to typed results. Preserve the original source and require input clarification when necessary. Expose authorized retry and manual fallback when planning fails.
- Group proposal operations with labelled current and proposed values. Link evidence to its validated version and offsets. A submitted proposal remains frozen for manager review.
- Require an explicit review step. Revalidate permissions, project version and evidence on the server; stale or materially changed evidence goes through a linked successor. An approval receipt appears only after a successful server response.
- For every read, support loading, empty, recoverable error, unavailable/restricted and session-expired handling. Keep filters and focus stable when leaving a detail view.
