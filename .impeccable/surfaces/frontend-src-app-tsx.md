---
version: 1
slug: "frontend-src-app-tsx"
primary_target: "frontend/src/pages/HomePage.tsx"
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
FORM: User-pinned direction (docs/design/refs + iterations to mock d-radar.html); seed: none (pinned) "Rework the hero into a radar made of dots/particles ... Blips ... real top jobs from GET /jobs".
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

Approved mock: .impeccable/approved/radar/d-radar.html

## Job list extension (approved 2026-12-09)
Below the hero hairline, the 3 "Best fits" cards become the full ranked list, 25 per page, Previous / page n / Next (API has no total; Next disabled on a short page). Heading "Best fits", "Matches" when any filter is set.
Filter sidebar 216px, sticky, left of the list from 861px up: seniority and workplace as multi-select mono toggles (white border + filled square when on), status as single choice (any = API default, hides hidden), minimum fit slider 0-100 step 10 with a 28px fit ring readout, minimum salary field with `$` prefix. "Clear filters" when any are set. At 860px and below: a "Filters · n" button opens a native-dialog bottom sheet with the same controls; filters apply live, "Show jobs" closes it.
Hero search box is the q filter. All filter state and page live in the URL query string.
The radar keeps the unfiltered top 100 as its field and dims blips missing from the server's filtered result to 15%; match set and jobs reach the draw loop through refs, so filter changes never restart the sweep.
Empty state: 120px dotted radar with a turning sweep (still under reduced motion), "No jobs match", a hint, "Clear filters".
Approved mock: .impeccable/mocks/job-list/list.html
Adaptation: below 640px the job card keeps the score numeral beside the fit ring (shipped and approved with the radar page in PR #16); the mock's stacked numeral was a simplification.

## Job detail extension (approved 2026-12-09)
Clicking a card (its title is a full-card button) or Enter opens the job from GET /jobs/{id}. From 1200px up a 480px panel docks right of the list (page widens to 1520px, filters stay, selected card gets a glow border); below 1200px the same content opens as a full-screen sheet with actions pinned at the bottom. Esc and a close button close it; focus returns to the card. Open job lives in the URL as `job`, alongside filters.
Panel: action bar (Open posting in a new tab, Save toggle, Hide toggle, all outline), title 24px, company · location, workplace/seniority chips, salary, posted date, a "Why it fits" box with the 60px fit ring and fit_reason, tags, plain-text description at 65ch.
Status: Save toggles saved/seen, Hide toggles hidden/seen, opening a "new" job sets it to "seen" (never downgrades saved/hidden). All three are optimistic client overrides; a failed PATCH rolls back and shows "Couldn't save this job. Your change was undone." under the action bar. Cards mark saved/hidden with an icon + text, no colour. Hidden jobs leave the default list; their radar blip stays in place, dimmed to 15% like a non-match.
Approved mock: .impeccable/mocks/job-detail/detail.html

## Status pages extension (approved 2026-12-09)
Two read-only pages beside Home: `/pipeline` and `/profiles`, plus a main nav (Home, Pipeline, Profiles). No router: links use `history.pushState` and a `popstate` listener picks the page; the Home link restores the last Home query (filters, page, open job). Titles "JobRadar", "Pipeline · JobRadar", "Search profiles · JobRadar". On Home the nav sits in the hero's top-right, level with the wordmark; the status pages get a 64px top bar with the wordmark and nav, no radar canvas.
Health rule: last success = latest finished success or partial run; the worker runs every 6h and is stale after 7h without one (or with none). Home shows an outline "Worker stale" link before the nav links, only when stale, opening Pipeline.
Pipeline: health box (120px dot radar, headline, last successful run, note); stale gives it a glow border, role=alert, a warning icon, a stopped dimmed sweep and the `docker compose ps worker` check. Then "Latest run per source" as one hairline strip, and "Recent runs", the last 30 runs as a table with expandable error messages; at 720px and below each run stacks as a small grid. Run status is icon + word in mono, never hue (success check, partial half-filled, failed x + bold, running dashed clock).
Search profiles: one card per profile from GET /search-profiles, read-only (config/search_profiles.yaml syncs on every run): name and active/paused, include and exclude keyword chips, regions, experience, then seniority, workplace and minimum salary marked "not applied by the prefilter yet" in text-dim.
Nav and both pages switch at 720/721px. The empty state's radar became the shared dot radar, also used by the health box.
Approved mock: .impeccable/mocks/status/status.html
