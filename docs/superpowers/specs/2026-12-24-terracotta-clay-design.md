# NAVigate restyle: Terracotta clay

Approved 24 Dec 2026.

## Why
Give the private dashboard (two users) its own identity instead of a generic look: a soft clay feel in orange and black.

## Decided
- **Theme:** Terracotta. Light: stone `#EDE6DF` base, card `#F4EEE8`, ink `#2A211C`, muted `#6E6058`, accent `#C8562A`. Dark: base `#1A1512`, card `#231C18`, ink `#F1E8E0`, muted `#A8988C`, accent `#E07040`. Mode follows the device, as today.
- **Clay where:** the frame only (top bar, nav, tabs, cards, buttons, pickers, score grooves). Tables stay flat for readability.
- **Accent use:** scores, the selected tab and the primary button only. Text on the accent is dark (white on orange fails contrast).
- **Logo:** the zigzag: orange A with crossbar sharing its right leg with an ink V, reading as an N. Used in the top bar and as the favicon.
- **Type:** Outfit for text; numbers keep tabular digits.

## Approaches
- **Restyle in place (picked):** swap token values, add clay surfaces in the existing CSS, replace font, logo and favicon. Views and layout unchanged.
- Rebuild with a component library: rejected, no gain for a restyle.

## Non-goals
No layout or feature changes; no new views.

## Left to the builder
Exact shadow values per surface, focus styles on clay controls, chart colours in Trends (fund line in accent or ink), checking contrast in both modes.
