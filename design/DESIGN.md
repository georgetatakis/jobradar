---
name: JobRadar
description: The job market drawn as a radar; the right jobs rise out of the noise.
colors:
  bg: "#000000"
  surface: "#0b0b0b"
  surface-2: "#141414"
  line: "#2a2a2a"
  line-strong: "#4a4a4a"
  text: "#f2f2f2"
  text-dim: "#9a9a9a"
  text-faint: "#5c5c5c"
  glow: "#ffffff"
  fit-strong: "#7fae8f"
  fit-weak: "#b8716c"
typography:
  wordmark:
    fontFamily: "Doto, JetBrains Mono, ui-monospace, monospace"
    fontSize: "22px"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "0.04em"
  score:
    fontFamily: "Doto, JetBrains Mono, ui-monospace, monospace"
    fontSize: "26px"
    fontWeight: 800
    lineHeight: 1
  title:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "19px"
    fontWeight: 600
    lineHeight: 1.3
  heading:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1
  body:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
  data:
    fontFamily: "JetBrains Mono, ui-monospace, monospace"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.4
  hint:
    fontFamily: "JetBrains Mono, ui-monospace, monospace"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.4
rounded:
  base: "2px"
spacing:
  card-gap: "16px"
  card-pad-mobile: "18px"
  card-pad: "24px"
  list-top: "72px"
  list-bottom: "120px"
components:
  job-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.base}"
    padding: "24px"
  search-field:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.text}"
    rounded: "{rounded.base}"
    height: "52px"
    width: "520px"
    padding: "0 16px"
  workplace-chip:
    textColor: "{colors.text}"
    typography: "{typography.data}"
    rounded: "{rounded.base}"
    padding: "1px 8px"
  fit-ring:
    size: "60px"
    typography: "{typography.score}"
---

# JobRadar design direction

Reference images: `design/refs/` (black-hole vortex with a lone figure; contour-line mountains under a dotted
ring). `images.jpg` lends motion energy only (the sweep and drift); take nothing else from it.

Tokens live in `frontend/src/styles/tokens.css` (the frontmatter above mirrors it). Fonts are self-hosted from
`frontend/src/assets/fonts/` via `frontend/src/styles/fonts.css`, latin subset only. No font CDN.

## The feel
Monochrome, deep black, white line work. Quiet and vast: one small subject against a lot of dark space.
The search is the "radar": you're one person scanning a huge field and the right jobs rise out of the noise.

## Rules
- **Black and white only, with one exception.** No brand color. Hierarchy comes from brightness, weight and
  space, not hue. The exception is fit signal: a muted green and a muted red, used only for radar blips, the
  legend that explains them, and the lit dots of the fit ring. Nothing else (buttons, links, chips, text, borders,
  status, the score numeral) ever takes a hue.
- **Art stays out of the way of data.** Textures (starfield grain, the radar's dotted rings and particle field)
  live in the header, empty states, loading states and backgrounds behind *nothing readable*. Job cards sit on
  flat `surface` panels so text stays sharp. Text that must sit over the radar (the search hints) carries a
  black text-shadow halo so it never fights the dots.
- **Lots of negative space.** Fewer, bigger elements. Don't fill the screen. The home list shows three cards.
- **Thin lines.** 1px hairline borders and dividers. No heavy shadows, no gradients on UI chrome. The one lift
  in the system is the soft white halo under the search field, the bright thing the eye lands on.
- **Fit signal colours.** Green = strong fit (score 70+). Red = weak fit (under 40) or needs review (no score).
  40-69 stays white. Colour is never the only cue: blips also differ by size and brightness (better fit = larger,
  brighter, closer to the centre), and weak/unscored blips are hollow rings while scored ones are filled dots.
  The fit score is always also shown as a number.
- **Status without color.** Saved/hidden/applied use icons + text, never hue. (Not built yet; holds when it is.)

## Tokens
```css
--color-bg:          #000;      /* page */
--color-surface:     #0b0b0b;   /* cards, panels */
--color-surface-2:   #141414;   /* inputs, hover */
--color-line:        #2a2a2a;   /* hairline borders, hero/list break */
--color-line-strong: #4a4a4a;   /* hover border, input border, chip border, unlit ring dots */
--color-text:        #f2f2f2;   /* primary */
--color-text-dim:    #9a9a9a;   /* secondary, meta, placeholders, hints */
--color-text-faint:  #5c5c5c;   /* non-essential meta only */
--color-glow:        #fff;      /* focus rings, radar line work, score numerals, mid-fit blips */
--color-fit-strong:  #7fae8f;   /* muted green: blips, legend, lit ring dots; score 70+ */
--color-fit-weak:    #b8716c;   /* muted red: blips, legend, lit ring dots; score < 40 or unscored */

--radius: 2px;                  /* near-square, precise; the only radius */
--font-sans: "Inter", system-ui, sans-serif;                          /* text */
--font-mono: "JetBrains Mono", ui-monospace, monospace;               /* radar labels, salaries, dates, tags, hints */
--font-dot:  "Doto", "JetBrains Mono", ui-monospace, monospace;       /* wordmark and score numerals only */
--ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1);
--animate-rise: rise 0.9s var(--ease-out-expo) both;                 /* card entrance */
```

### Type as shipped
- **Wordmark:** Doto 800, 22px, tracking 0.04em, `text`, top-left of the hero.
- **Score numeral:** Doto 800, 26px, `glow` (white, never a fit colour), under the fit ring. `—` when unscored.
- **Card title:** Inter 600, 19px / 1.3 (17px under 640px), balanced wrap.
- **Section heading:** Inter 600, 15px, `text-dim` ("Best fits" / "Matches").
- **Body:** Inter 400, 16px / 1.5.
- **Data:** JetBrains Mono 400, 13px / 1.4, `text-dim` (salary, date, tags). Hero hints 12px. Radar labels 10px.
- **The Dot Face Rule.** Doto is the radar's voice: the wordmark and score numerals, nothing else. Never body,
  never headings, never buttons.

### Layout as shipped
- Hero: full width, 520px tall on phones, `min(92vh, 900px)` with a 600px floor from 601px up.
- List: one column, max 780px, 16px side padding, 16px between cards, 72px above, 120px below.
- Cards: 24px padding (18px on phones); title and meta on the left, fit ring top-right.

## Signature elements
- **Radar hero:** the home header is a canvas radar made of dots. Five dotted rings tilted back in 3D
  (perspective, steeper on phones), centred at 40% height, with a dim crosshair, a bearing ring of ticks every 5°
  (longer every 30°, numbered `000`-`330` above 600px) and fit-scale labels 80/60/40/20 on the rings, each on a
  black backing so blips never collide with them. A sweep beam of dots turns once every 7s, trailing a fading
  particle wedge. Behind it, a starfield in three parallax layers (far/dim/slow, mid, near/bright/fast) drifts
  upward; the disc yaws and the stars shift slightly with the mouse. All radar line work is `glow` at low alpha.
- **Radar encoding:** every job (up to 100) is one blip.
  - Distance from centre = `1 - fit` (score 100 sits at the centre, floor 8% of the radius), with slight jitter.
  - Size and brightness scale with fit (radius 1 to 2.8px, base alpha 0.2 to 0.8).
  - Colour by band: green 70+, white 40-69, red under 40. Weak and unscored blips are hollow red rings,
    scored strong/mid blips are filled dots.
  - A blip flares with a soft glow of its own colour as the beam passes, fading over ~1.4s.
  - The top 3 are labelled `Company score` in mono.
  - Search dims non-matching blips to 15% instead of removing them; the count line reads `n of N match`.
- **Search over the radar:** the search field sits over the lower radar, followed by a mono status line
  (`Scanning…`, `N jobs on the radar`, or the error), a one-line reading hint ("Each dot is a job. Closer and
  brighter means a better fit."), and a legend: a filled green dot "strong fit, 70+" and a hollow red ring
  "weak or unscored".
- **Fit ring:** five concentric dotted rings, 60px. Lit rings = `ceil(score / 20)`; lit dots take the score's
  band colour and shimmer gently, unlit dots are `line-strong`. The score is always printed beneath in Doto.
  Still to build from the original direction: the dotted ring as loading spinner and empty-state graphic.
- **Hero/list break:** a flat 1px `line` hairline under the hero. (The earlier contour-divider idea was dropped.)

## Motion
- Card entrance: `rise` (fade up 14px, 0.9s, expo-out), staggered 110ms per card.
- Fit ring: lit dots shimmer (opacity to 0.35 and back, 2.4s, staggered around the ring).
- Radar: 7s sweep, beam flare on blips, star drift, mouse parallax. All on one requestAnimationFrame loop.

## Accessibility
- Body text contrast ≥ 7:1 (`--text` on `--bg` passes easily). `--text-faint` only for non-essential meta.
- Visible focus: 1px `--glow` outline + 2px offset. The search field's border turns `glow` while focused.
- The radar canvas is `aria-hidden`; everything it says is also in text (count line, legend, cards).
  The fit ring is `role="img"` with "Fit score N of 100" or "Fit score unavailable".
- Respect `prefers-reduced-motion`: the radar draws one still frame. The sweep is frozen (beam at a fixed
  bearing with its static trail), stars don't drift, there is no mouse parallax, and blips are static (no
  flare as a beam passes; their glow is fixed by the frozen beam). Card fade-in and ring shimmer are off
  (all CSS animations and transitions disabled). Search still dims non-matching blips, redrawn on input.
