# Orchestrix — Motion Design Guidelines

Use motion to communicate a state transition. Keep the shell transitions short enough to preserve navigation and reading order.

| Interaction | Standard behavior | Reduced motion |
|---|---|---|
| Sheet and dialog | Open and close with understated surface and backdrop transitions, about 160 ms. Move focus into the dialog and return it to the trigger. | Immediately show/hide; preserve focus behavior. |
| Page navigation | Keep route changes immediate. Consider a short opacity transition only for related details. | Immediate. |
| Dependency selection | Highlight the selected node, affected edges and matching list item when actual impact data resolves. Pan only on request or to reveal keyboard focus. | Immediate highlight and viewport changes. |
| Proposal comparison | Change the selected row and citation emphasis without moving the reading position. | Immediate. |
| Planner pending | Show a neutral pending state while the request is in flight. Announce a real result once received. | Static pending indicator and the same announcement. |
| Execution timeline | Display returned stages together. Transition the disclosure chevron and hover color on interaction only. | Expand immediately and keep keyboard focus. |
| Approval | Disable repeat submission while pending. Reveal the receipt after server confirmation. | Immediate receipt with the same announcement. |

Use CSS for the shell interactions and disable nonessential transitions with `prefers-reduced-motion`. Revisit Motion only for coordinated layouts that require it. The frontend has no source of execution percentages or intermediate model events.
