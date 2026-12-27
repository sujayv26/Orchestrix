# Orchestrix AI — Frontend Design System

Milestone 3.6-A approved Concept B, Intelligence Workspace, as the visual baseline. The [desktop planning studio](https://www.figma.com/design/nmz9ZsCI0MCvRQhySFsg10?node-id=3-947) and [mobile planning studio](https://www.figma.com/design/nmz9ZsCI0MCvRQhySFsg10?node-id=3-999) define the shell hierarchy. Use Concept A's explicit operational labels and Concept C's synchronized graph and path list where those workflows call for them.

## Tokens

| Role | Paper (default) | Graphite |
|---|---|---|
| Canvas | `#F6F5F8` | `#111319` |
| Surface | `#FFFFFF` | `#181C24` |
| Subdued surface | `#F0EEF5` | `#151920` |
| Text | `#1D1B27` | `#F1F4F9` |
| Secondary text | `#565367` | `#A0ACBE` |
| Border | `#DAD5E2` | `#303744` |
| Violet action and focus | `#6443B3` | `#BEABFF` |
| Teal evidence or completion | `#17665A` | `#87DAC8` |
| Amber blocked/attention | `#8C4727` | `#FFC38C` |

Keep semantic colors paired with their surface and text tokens. Give status a text label and a second visual cue such as an icon. Use violet for selection and focus, teal for evidence or confirmed completion, and amber for states that require attention. The same color never supplies the sole meaning of an action or status.

Self-host Geist Variable for interface and heading text and JetBrains Mono Variable for selected technical labels. Use a 4 px spacing rhythm. Favor 12–16 px control padding, 16–24 px between related groups, and 32–48 px across sections. Use a 13 px panel radius and smaller radii for dense controls. Aim for 44 px touch targets on mobile. Keep borders understated except around focus or other actionable states.

Define paired paper and graphite variables in one stylesheet and expose semantic values to Tailwind. Components consume roles instead of hex values. Start in paper and remember the explicit choice locally. Keep authorization and application data out of theme storage.

Keep graph arrows visible across the reported impact. Animate the selected explanation path only when motion is allowed. Preserve the graph's space while its renderer loads, and provide equivalent task and relationship controls in reading order. Keep proposal comparisons and evidence citations readable after columns stack. Put visible actor names before audit timestamps when an authorized name is available, and keep IDs in event details.
