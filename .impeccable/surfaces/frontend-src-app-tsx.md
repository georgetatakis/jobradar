---
version: 1
slug: "frontend-src-app-tsx"
primary_target: "frontend/src/App.tsx"
related_targets: []
---

# Surface: home (sample page)

Mode: Operate. Audience: George scanning daily (desktop + phone), and recruiters seeing screenshots; equal weight.
Job: see the best-fit jobs first, search. Constraints: B&W + fit-signal green/red only on blips and fit accent; 390px; reduced motion.

## Direction contract
THESIS: The job market drawn as a radar: every job a blip, distance from the centre is fit. Refuses the category default of a search box over a plain list.
OWN-WORLD: Deep black, white particle line work, starfield grain in three parallax layers. Doto dot-matrix for wordmark and score numerals, Inter for text, JetBrains Mono for data. 1px hairlines, 2px radius, flat #0b0b0b cards. Muted green #7fae8f / red #b8716c only on blips and fit-ring dots.
STORY: The visitor sees how many jobs landed and how close the best are, reads the top 3 cards below, and searches.
FIRST VIEWPORT: Full-width hero, wordmark top-left. A dotted 5-ring radar tilted back in 3D, centred at 40% height; a sweep beam turns every 7s with a fading particle wedge; up to 100 real jobs as blips that flare as the beam passes, top 3 labelled. Search bar over the lower radar with a one-line reading hint and a green/hollow-red legend. Cards begin below the fold.
FORM: User-pinned direction (design/refs + iterations to mock d-radar.html); seed: none (pinned) "Rework the hero into a radar made of dots/particles ... Blips ... real top jobs from GET /jobs".
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

Approved mock: .impeccable/approved/radar/d-radar.html
