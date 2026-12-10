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
  legend:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 600
    lineHeight: 1.5
  button:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1
  detail-title:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 600
    lineHeight: 1.25
  description:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.6
rounded:
  base: "2px"
spacing:
  card-gap: "16px"
  card-pad-mobile: "18px"
  card-pad: "24px"
  list-top: "72px"
  list-bottom: "120px"
  list-max: "780px"
  list-max-wide: "1060px"
  sidebar: "216px"
  sidebar-gap: "48px"
  detail-panel: "480px"
  detail-gap: "32px"
  page-max-detail: "1520px"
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
  fit-ring-phone:
    size: "44px"
    typography: "{typography.score}"
  fit-ring-compact:
    size: "28px"
  button:
    textColor: "{colors.text}"
    typography: "{typography.button}"
    rounded: "{rounded.base}"
    height: "36px"
    padding: "0 14px"
  button-sheet-primary:
    backgroundColor: "{colors.glow}"
    textColor: "{colors.bg}"
    typography: "{typography.button}"
    rounded: "{rounded.base}"
    height: "44px"
    width: "100%"
  filter-toggle:
    textColor: "{colors.text-dim}"
    typography: "{typography.data}"
    rounded: "{rounded.base}"
    height: "30px"
    padding: "0 10px"
  filter-toggle-on:
    textColor: "{colors.text}"
  salary-field:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.text}"
    typography: "{typography.data}"
    rounded: "{rounded.base}"
    height: "36px"
    padding: "0 10px"
  filter-sheet:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.base}"
  job-detail-panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.base}"
    width: "480px"
  job-detail-sheet:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    width: "100%"
    height: "100%"
  button-sheet:
    textColor: "{colors.text}"
    typography: "{typography.button}"
    rounded: "{rounded.base}"
    height: "44px"
  status-message:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.text}"
    rounded: "{rounded.base}"
    padding: "10px 12px"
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
- **Lots of negative space.** Fewer, bigger elements. Don't fill the screen. The home list is a paged ranked list (25 per page) beside a
  narrow filter sidebar; the dark space around it stays.
- **Thin lines.** 1px hairline borders and dividers. No heavy shadows, no gradients on UI chrome. The one lift
  in the system is the soft white halo under the search field, the bright thing the eye lands on.
- **The One Filled Button Rule.** Buttons are hairline outlines on transparent black. The single filled button
  is the phone filter sheet's white "Show jobs" (`glow` fill, `bg` text), the one action that ends the sheet.
  Never add a second filled button, and never fill one with a hue. The job detail's actions (Open posting, Save,
  Hide) are all outline, in the panel and in the sheet.
- **Fit signal colours.** Green = strong fit (score 70+). Red = weak fit (under 40) or needs review (no score).
  40-69 stays white. Colour is never the only cue: blips also differ by size and brightness (better fit = larger,
  brighter, closer to the centre), and weak/unscored blips are hollow rings while scored ones are filled dots.
  The fit score is always also shown as a number.
- **Status without color.** Saved/hidden/applied use icons + text, never hue. The status filter is plain mono
  text options. Cards mark status in the mono meta row with a 14px line icon + lowercase word in `text`: an
  outline bookmark + "saved", an eye-off + "hidden" (seen and new carry no mark). In the detail, a pressed Save
  shows as a `glow` border and a filled bookmark, labelled "Saved"; Hide flips to "Unhide". Brightness and the
  icon carry the state, never a hue.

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
- **Score numeral:** Doto 800, 26px, `glow` (white, never a fit colour), under the fit ring from 640px up and
  beside it below 640px. `—` when unscored.
- **Card title:** Inter 600, 19px / 1.3 (17px under 640px), balanced wrap.
- **Section heading:** Inter 600, 15px, `text-dim` ("Best fits"; "Matches" when any filter is set). The filter
  sheet's "Filters" title uses the same size in `text`.
- **Filter legend:** Inter 600, 13px, `text-dim` (Seniority, Workplace, Status, Minimum fit, Minimum salary).
- **Button:** Inter 500, 14px, line-height 1.
- **Empty-state title:** Inter 600, 17px / 1.3, `text` ("No jobs match").
- **Detail title:** Inter 600, 24px / 1.25 (21px up to 520px), balanced wrap. The detail's "Description" heading
  uses the section-heading style; the "Why it fits" label is Inter 600 13px `text`; the sheet header's "Job" is the
  section heading in `text-dim`.
- **Description:** Inter 400, 15px / 1.6, max 65ch, `text`. Rendered as the server's normalized plain text with
  line breaks kept (`white-space: pre-line`); no HTML from the posting is ever rendered.
- **Body:** Inter 400, 16px / 1.5.
- **Data:** JetBrains Mono 400, 13px / 1.4, `text-dim` (salary, date, tags, filter toggles, salary field, slider
  value, "Clear filters" link). Hero hints and the `page n` labels 12px. Radar labels 10px.
- **The Dot Face Rule.** Doto is the radar's voice: the wordmark and score numerals, nothing else. Never body,
  never headings, never buttons.

### Layout as shipped
- Hero: full width, 520px tall on phones, `min(92vh, 900px)` with a 600px floor from 601px up.
- List, 860px and below: one column, max 780px, 16px side padding, 16px between cards, 72px above, 120px below.
  The head row holds the section heading, `page n` and a "Filters · n" outline button that opens the filter sheet.
- List, 861px and up: max 1060px, two columns: a 216px filter sidebar (sticky, 24px from the top) and the list,
  48px apart. The "Filters" button is hidden.
- 25 jobs per page. A pager closes the list 24px below the last card: Previous, `page n`, Next, spread across the
  column. The API has no total, so Next is disabled on a short page. Changing page scrolls back to the head row.
- Filter state, page and the open job (`job`) live in the URL query string (`history.replaceState`), so any view
  is linkable.
- Job open, 1200px and up: three columns, the 216px filter sidebar, the list and a 480px detail panel, 32px
  apart, page max 1520px. The panel is sticky 24px from the top, at most the viewport height minus 48px, and
  its body scrolls inside it. From 861px to 1199px the open job does not dock; it opens as the sheet.
- Job open, below 1200px: a full-screen sheet (native `<dialog>`, `surface`, no radius, no backdrop visible).
  A header row ("Job" + close), the scrolling body, and the actions pinned at the bottom between a `line` hairline
  and the edge: a two-column grid, "Open posting" full width over Save and Hide, all 44px.
- Detail body: 24px padding, 20px between blocks (18px sides, 20px top on phones up to 520px).
- Cards: 24px padding (18px on phones); title and meta on the left, fit ring top-right (from 640px a column
  spanning the card; below it an absolutely placed 44px ring with the numeral beside it).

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
  - The radar keeps the unfiltered top 100 as its field. When any filter is set (the hero search is the `q`
    filter), blips missing from the server's filtered result (first 100) dim to 15% instead of disappearing,
    and the count line reads `n of N match`. Hidden jobs dim the same way, to 15% in place: the field never
    loses a dot. Matches, hidden ids and jobs reach the draw loop through refs, so filter and status changes
    never restart the sweep.
- **Search over the radar:** the search field sits over the lower radar, followed by a mono status line
  (`Scanning…`, `N jobs on the radar`, or the error), a one-line reading hint ("Each dot is a job. Closer and
  brighter means a better fit."), and a legend: a filled green dot "strong fit, 70+" and a hollow red ring
  "weak or unscored". Once there is a query, a 24px clear button (14px hairline ×, `text-dim`, `text` on hover)
  sits at the field's right end; the native search cancel button is hidden.
- **Fit ring:** five concentric dotted rings, 60px. Lit rings = `ceil(score / 20)`; lit dots take the score's
  band colour and shimmer gently, unlit dots are `line-strong`. On cards the score is always printed in Doto:
  beneath a 60px ring from 640px up, beside a 44px ring below 640px. The compact 28px variant (no numeral) is the
  minimum-fit slider's readout; the slider's mono value prints the number next to it. The stacked variant keeps
  the 60px ring with the numeral beneath at every width; it leads the detail's "Why it fits" box.
  Still to build from the original direction: the dotted ring as loading spinner.
- **Empty radar:** when filters return nothing, a hairline-bordered panel (64px vertical padding) holds a 120px
  dotted five-ring radar with a white dot sweep turning once every 7s (still under reduced motion), "No jobs
  match", a dim hint, and an outline "Clear filters" button. With no filters and no jobs, a plain dim line
  instead ("No jobs yet. The next scan will fill the radar.").
- **Filter controls:** seniority and workplace are multi-select toggles; status is a single choice (any, new,
  saved, seen, hidden). Each option is a 30px hairline box (`line-strong` border, 10px side padding) in lowercase
  mono 13px `text-dim`, led by a 7px marker: square for multi-select, round for single choice. On: border and
  label turn `glow`/`text` and the marker fills white. No hue, no fill on the box. Minimum fit is a native range
  (0-100, step 10, white accent) with the compact fit ring left and the value (`any` at 0) right. Minimum salary
  is a 36px `surface-2` field with a dim `$` prefix, grouped with thousands separators, border `glow` on focus.
  A mono underlined "Clear filters" link appears when any filter is set. Filters apply live.
- **Filter sheet (860px and below):** a native `<dialog>` anchored to the bottom, full width, max 85vh, `surface`
  with a `line-strong` top hairline over a 70% black backdrop. Header row (title + 36px hairline close button),
  the same filter controls scrolling between hairlines, and the full-width 44px white "Show jobs" button, which
  only closes the sheet. 18px side padding throughout.
- **Job card as target:** the title is a button whose hit area stretches over the whole card. The focus ring is
  drawn on the card (1px `glow`, 2px offset), not the title. The open job's card takes a `glow` border.
- **Job detail:** the panel is a `surface` box with a `line-strong` hairline and 2px radius; the sheet fills
  the screen. In the panel, the action bar sits on top (Open posting, Save, Hide, then a 36px icon-only close at
  the far right), split from the body by a `line` hairline. Body order: title; company · location in `text-dim`;
  the mono meta row (workplace and seniority chips, salary or "Salary not listed", "posted" date); the
  "Why it fits" box (`line` hairline, 16px padding, stacked fit ring left, label and `fit_reason` in 15px
  `text-dim` right, "No fit explanation yet." when empty); tags in mono; then "Description". Loading and failure
  are one dim line ("Loading job…", "Could not load this job.") with the actions disabled.
- **Status message:** a failed status change shows "Couldn't save this job. Your change was undone." directly
  under the action bar (the sheet: under its header): `surface-2`, `line-strong` hairline, 2px radius, a 14px
  line circle-i icon, Inter 14px `text`, `role="status"`, gone after 5s. No hue: weight and the boxed surface
  carry it. Status changes apply at once and roll back on failure.
- **Buttons:** 36px outline buttons: transparent, `line-strong` hairline, Inter 500 14px `text`; border turns
  `glow` on hover; disabled drops to `line` border and `text-faint`. Icons are 16px 1.5-stroke line drawings
  (14px inside the detail's action buttons). Pressed toggles (`aria-pressed`) take a `glow` border. In the job
  sheet the same outline buttons grow to 44px.
- **Hero/list break:** a flat 1px `line` hairline under the hero. (The earlier contour-divider idea was dropped.)
- **Themed scrollbars:** every scroll surface (page, detail body, filter sheet) uses a thin scrollbar with a
  `line-strong` thumb on a transparent track, set globally in `tokens.css`. Never a default light browser
  scrollbar on the black.

## Motion
- Card entrance: `rise` (fade up 14px, 0.9s, expo-out), staggered 110ms per card, capped at the sixth card.
- Empty radar: dot sweep turns once every 7s, linear.
- Fit ring: lit dots shimmer (opacity to 0.35 and back, 2.4s, staggered around the ring).
- Radar: 7s sweep, beam flare on blips, star drift, mouse parallax. All on one requestAnimationFrame loop.

## Accessibility
- Body text contrast ≥ 7:1 (`--text` on `--bg` passes easily). `--text-faint` only for non-essential meta.
- Visible focus: 1px `--glow` outline + 2px offset. The search field's border turns `glow` while focused.
- The radar canvas is `aria-hidden`; everything it says is also in text (count line, legend, cards).
  The fit ring is `role="img"` with "Fit score N of 100" or "Fit score unavailable".
- Filter toggles are real checkboxes and radios in fieldsets with legends; the focus outline moves to the
  visible box. The sidebar is an `aside` labelled "Filters"; the pager is a `nav` labelled "Pages"; the list
  is `aria-busy` while loading; icon-only buttons carry labels ("Close filters", "Clear search", "Close job
  detail").
- Job detail: the panel is an `aside` labelled "Job detail", the sheet a modal `<dialog>` with the same label;
  both are `aria-busy` while loading. The card's open button carries `aria-expanded`; Save is `aria-pressed`.
  Opening moves focus to the close button; Esc or close returns focus to the card's button (or the list head).
- Respect `prefers-reduced-motion`: the radar draws one still frame. The sweep is frozen (beam at a fixed
  bearing with its static trail), stars don't drift, there is no mouse parallax, and blips are static (no
  flare as a beam passes; their glow is fixed by the frozen beam). Card fade-in and ring shimmer are off
  (all CSS animations and transitions disabled), and the empty radar's sweep stands still. Filters still dim
  non-matching blips, redrawn when the match set changes.
