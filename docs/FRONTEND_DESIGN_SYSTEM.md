# Orchestrix — Frontend Design System

Milestone 3.6-A approved Concept B, Intelligence Workspace, as the visual baseline. The [desktop planning studio](https://www.figma.com/design/nmz9ZsCI0MCvRQhySFsg10?node-id=3-947) and [mobile planning studio](https://www.figma.com/design/nmz9ZsCI0MCvRQhySFsg10?node-id=3-999) define the shell hierarchy. Use Concept A's explicit operational labels and Concept C's synchronized graph and path list where those workflows call for them.

## Tokens

| Role | Paper (default) | Graphite |
|---|---|---|
| Canvas | `#F6F7F9` | `#101218` |
| Surface | `#FFFFFF` | `#181B23` |
| Raised surface | `#EEF0F4` | `#20242E` |
| Decorative border | `#DDE1E8` | `#2E3442` |
| Input border | `#7A8394` | `#697386` |
| Text | `#171A21` | `#F2F4F8` |
| Secondary text | `#4F5869` | `#A6AEBF` |
| Action and focus | `#5B3FD1` | `#B9A5FF` |
| On primary | `#FFFFFF` | `#1B1233` |
| Royal Orbit gold | `#85560A` | `#E8BE72` |
| In progress | `#1A58B0` | `#6CB6FF` |
| Blocked | `#8F4700` | `#FFB86B` |
| Completed | `#0A654E` | `#5FD6B4` |
| Error | `#B42318` | `#FF8F8F` |

Keep semantic colors paired with their surface and text tokens. Give status a text label and a second visual cue such as an icon. Use gold only for Royal Orbit, blue for progress, violet for selection and focus, teal for evidence or confirmed completion, and amber for states that require attention. The same color never supplies the sole meaning of an action or status.

Self-host Geist Variable for interface and heading text and JetBrains Mono Variable for selected technical labels. Use a 4 px spacing rhythm. Favor 12–16 px control padding, 16–24 px between related groups, and 32–48 px across sections. Use a 10 px panel radius and 6 px control radius. Aim for 44 px touch targets on mobile. Keep borders understated except around focus or other actionable states.

Define paired paper and graphite variables in one stylesheet and expose semantic values to Tailwind. Components consume roles instead of hex values. Start in paper and remember the explicit choice locally. Keep authorization and application data out of theme storage.

Keep graph arrows visible across the reported impact. Animate the selected explanation path only when motion is allowed. Preserve the graph's space while its renderer loads, and provide equivalent task and relationship controls in reading order. Keep proposal comparisons and evidence citations readable after columns stack. Put visible actor names before audit timestamps when an authorized name is available, and keep IDs in event details.
