# JobRadar design direction

Reference images: `design/refs/` (black-hole vortex with a lone figure; contour-line mountains under a dotted ring).

## The feel
Monochrome, deep black, white line work. Quiet and vast: one small subject against a lot of dark space.
The search is the "radar": you're one person scanning a huge field and the right jobs rise out of the noise.

## Rules
- **Black and white only.** No brand color. Hierarchy comes from brightness, weight and space, not hue.
- **Art stays out of the way of data.** Textures (starfield grain, contour lines, the radial ring) live in the
  header, empty states, loading states and backgrounds behind *nothing readable*. Job cards and tables sit on
  flat dark surfaces so text stays sharp.
- **Lots of negative space.** Fewer, bigger elements. Don't fill the screen.
- **Thin lines.** 1px hairline borders and dividers, echoing the contour lines. No heavy shadows, no gradients
  on UI chrome.
- **Status without color.** Fit score is a number plus a fill bar or dotted ring (like the ref's ring), never
  green/red. Saved/hidden/applied use icons + text.

## Tokens (starting point, tune in Phase 3)
```css
--bg:          #000000;   /* page */
--surface:     #0b0b0b;   /* cards, panels */
--surface-2:   #141414;   /* hover, inputs */
--line:        #2a2a2a;   /* hairline borders */
--line-strong: #4a4a4a;
--text:        #f2f2f2;   /* primary */
--text-dim:    #9a9a9a;   /* secondary */
--text-faint:  #5c5c5c;   /* meta, placeholders */
--glow:        #ffffff;   /* focus rings, the one bright thing per screen */

--radius: 2px;            /* near-square, precise */
--font-sans: "Inter", system-ui, sans-serif;
--font-mono: "JetBrains Mono", ui-monospace, monospace;  /* scores, salaries, dates */
```

## Signature elements
- **Radar ring:** concentric dotted circles (from the mountain ref). Used as the loading spinner, the
  empty-state graphic, and the fit-score indicator (more filled rings = better fit).
- **Vortex hero:** the home header shows a subtle radial streak texture with the search bar where the lone
  figure stands. Static SVG/canvas, low opacity.
- **Contour dividers:** section breaks drawn as a few wavy hairlines instead of a flat rule.

## Accessibility
- Body text contrast ≥ 7:1 (`--text` on `--bg` passes easily). `--text-faint` only for non-essential meta.
- Visible focus: 1px `--glow` outline + 2px offset.
- Respect `prefers-reduced-motion`: textures stay static, no spinning rings.
