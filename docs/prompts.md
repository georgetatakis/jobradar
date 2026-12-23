# docs/prompts.md — reusable prompts

Copy, fill in the `<…>`, paste into Claude Code.

## Start of session
Read CLAUDE.md and docs/plan.md. Tell me which phase we're in, what's checked off, and the next
3 unchecked tasks. Don't write code yet.

## Implement a task
Use the `<ingestion|database|backend|frontend>` agent. Implement: `<task from docs/plan.md>`.
Write tests first, then the code. Run `.\tasks.ps1 lint` and `.\tasks.ps1 test`. Show me the diff summary
and check the box in docs/plan.md when it passes.

## Check the testing
Run `.\tasks.ps1 test` with coverage. List: failing tests, modules under 80% coverage, and any code
path with no test at all (especially error handling). Propose the 5 most valuable tests to add.
Don't write them until I say go.

## Code review before commit
Review the uncommitted changes against CLAUDE.md. Check: type hints, error handling,
no secrets, migrations for schema changes, tests for new behavior, naming. List problems
by severity. Don't fix anything yet.

## Add a new job source
Use the `ingestion` agent. Add a collector for `<source>`. Confirm first that its terms allow
API access. Implement BaseCollector, record a real response as a fixture, write tests,
register it in the worker, add any key to `.env.example`.

## Schema change
Use the `database` agent. I need `<change>`. Write the Alembic migration (up and down),
update the SQLAlchemy model, add indexes for new filter columns, and tell me which API
endpoints and frontend types need updating.

## Debug a pipeline run
Look at the latest rows in `pipeline_runs` and the worker logs. Tell me what failed, why,
and the smallest fix. Don't change code until I confirm.

## Tune the classifier
Pull 20 recent jobs where fit_score looks wrong (`<describe: too high / too low / wrong seniority>`).
Show the prompt, the input and the output for 5 of them. Suggest a prompt change, bump the
prompt version, and re-run classification on those 20 to compare.

## Commit
Stage and commit the current work with a conventional commit message. One concern per commit;
split if needed.

## End of session
Summarize what got done, update docs/plan.md checkboxes, and write the next 3 tasks at the top
of docs/plan.md under "Next up".

## README / portfolio pass
Update README.md: one-paragraph pitch, architecture diagram, stack table, how to run,
screenshots section, and a "Problems I solved" section with the 2 hardest bugs from git log.
