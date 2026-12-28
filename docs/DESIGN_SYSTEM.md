# Design system — सहज (Design A)

Selected Design A defines the customer-facing visual language: warm paper, botanical ink, terracotta actions and Marathi-first typography.

## Foundations
| Token | Value | Use |
|---|---|---|
| Background | `#F7F0E4` | App canvas |
| Ink | `#26372E` | Primary text and navigation |
| Accent | `#B94D35` | Primary actions, links, focus |
| Gold | `#E7B85B` | Secondary emphasis |
| Surface | `#FFFAF1` | Cards, panels and fields |
| Muted | `#6C746B` | Supporting text |
| Line | `#DCE3D8` | Borders and separators |
| Success | `#287B57` | Confirmed/saved state |
| Danger | `#A63E35` | Errors and destructive actions |

## Typography
- UI/body: Noto Sans Devanagari, weights 400–900.
- Display accent: Rozha One, reserved for the brand mark.
- Marathi-first copy; short, readable controls.
- Body 13–16px; labels 11–13px; section headings 18–28px; hero 28–48px responsive.

## Spacing and shape
- 4px base scale: 4, 8, 12, 16, 20, 24, 32, 40px.
- Radii: 10px small, 16px medium, 24px large.
- Content max width 1240px; mobile gutters at least 16px.
- Prefer whitespace and grouping over heavy borders and shadows.

## Components
- Primary button: terracotta fill, white bold label, 12–14px radius, visible focus ring.
- Secondary button: warm surface, ink label, neutral border; hover shifts toward terracotta.
- Success/WhatsApp action: accessible green with white text.
- Inputs/selects/textareas: warm white, 1px neutral border, 11px radius, terracotta focus ring and explicit invalid border.
- Cards/panels: warm surface, subtle line, 16–24px radius and low-elevation shadow.
- Disabled controls: reduced opacity; no hover/press movement.

## States
- Loading: preserve layout, expose `aria-busy="true"`, show an inline spinner.
- Empty: concise Marathi explanation and a clear next action; dashed neutral surface.
- Error: concise Marathi message, danger border/text and a safe retry path.
- Saved/success: green status; warning uses muted amber. Never announce success before persistence completes.

## Responsive behavior
- At 360px, stack hero copy and poster preview; retain a readable two-column sample grid.
- Desktop uses a two-column hero with the large poster preview beside the copy.
- Respect reduced-motion preferences and visible keyboard focus.


## Heritage Luxe 2026 visual layer
The public home, content and poster-gallery surfaces now use a warm heritage layer on top of Design A:
- Page canvas: warm ivory `#fbf5e8` with a faint dot motif and soft saffron/peacock glows.
- Primary: sindoor maroon `#8e2637` to `#6d1728` for calls to action.
- Secondary: deep peacock `#0f4650` to `#0a323a` for headers, heros and footer.
- Accent: saffron gold `#d99a2b` / `#eac585` for borders, badges and highlights.
- Display type: Tiro Devanagari Marathi for hero and page titles; Noto Sans Devanagari 800 for UI headings.
- Cards use warm ivory surfaces, thin gold borders, rounded 20–28px corners and layered shadows.

## Festive Editorial 2026 (public pages, high-impact layer)

A second, bolder layer sits after the Heritage Luxe block in `css/experience.css`, `css/content-pages.css` and `css/poster-gallery.css`.

- **Palette:** deep plum `#1a0a2e` / `#2a1040`, marigold `#ffb020` / `#ffd166`, orange `#ff7a1a`, crimson `#e6395a` / `#b21e46`, teal `#0f8b8d` / `#0c4e57`, ivory `#fff7e9`, card `#fffdf8`.
- **Display type:** Rozha One for hero, guide and section titles; Noto Sans Devanagari stays on UI and body text.
- **Home:** plum-to-teal mesh hero with dotted pattern, desktop poster fan (`.hx-hero-fan`, shown at 1200px and wider), glass studio tabs with marigold active state, gradient slogan ticker (`.hx-ticker`, pauses for reduced motion), mobile two-row header.
- **Gallery:** taller festival header with gradient underline, dark label bars under poster cards, warm hover lift.
- **Content pages:** gradient-border reading card, gold eyebrow pills, crimson section markers, warm guide cards.
- Manifest and `theme-color` use `#1a0a2e` / `#fff7e9`.
