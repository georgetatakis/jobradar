# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
George, a junior backend developer looking for entry-level Python/SQL roles, who checks the app
daily from any device on the home network (desktop and phone) to see what new jobs fit.
Equally weighted second audience: recruiters and interviewers who meet the product through
README screenshots, a demo GIF, or a walkthrough, and judge the craft behind it.

## Product Purpose
Collect postings from official job APIs on a schedule, have a local LLM score and tag each one,
and show the best fits first so the daily scan takes minutes, not an hour of job boards.
Success: George finds roles worth applying to without opening a job board, and the project reads
as real backend work to someone hiring.

## Positioning
A self-hosted pipeline (collectors, normalizer, dedupe, local Qwen classifier on an RTX 3090,
MySQL, FastAPI) that ranks jobs against one person's profile. No scraping of sites that forbid it.

## Operating Context
The worker runs every few hours on an always-on desktop. The web app is read mostly: scan the
ranked list, open a posting, save or hide it. Later phases add an application tracker and
cover-letter phrasing drawn only from `profile/experience.md`.

## Capabilities and Constraints
- Job fields available from `GET /jobs`: title, company, location, seniority, workplace_type,
  status, fit_score (0-100 or null), salary_min/max/currency (often null), tags, posted_at.
- Stack is fixed: React + TypeScript + Vite + Tailwind + TanStack Query; API types generated
  from the OpenAPI schema.
- Every screen must be usable at 390px phone width.

## Brand Commitments
- Name: JobRadar.
- Black and white only, except a muted green (fit 70+) and muted red (fit under 40 or unscored) on
  radar blips and the fit-score accent; colour never the only cue (user decision, `docs/DESIGN.md`).
- Visual references the user made binding: `docs/design/refs/` (particle figures, black-hole vortex,
  contour mountain under a dotted ring). `docs/design/refs/images.jpg` lends motion energy only; its
  colours and the image itself never ship.

## Evidence on Hand
Real jobs in the local database via the API. No testimonials, users, or metrics exist; none
should be invented.

## Product Principles
- The ranking is the product: best fit is the first thing read.
- Atmosphere frames the data and never sits under it.
- Honest data: show what is missing (no salary, no score) instead of hiding or guessing it.

## Accessibility & Inclusion
Body text contrast at least 7:1, visible focus, all motion off under `prefers-reduced-motion`.
