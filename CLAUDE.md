# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A codelab plus starter kit for a six-agent Instagram campaign generator built on Google ADK, A2A, MCP, Cloud Run, and Vertex AI Agent Engine. All application code is in `workshop/starter/`; `docs/` is the published codelab.

The agents are **scaffolds with numbered `# TODO` markers**, not finished implementations. Missing instructions, empty `tools=[]`, and tools that return "incomplete" errors or `None` are exercises, not bugs. `grep -rn TODO workshop/starter/agents` shows what is still unimplemented. The deploy scripts are complete. The codelab (`docs/index.html`) is the reference for what each TODO should become.

## Commands

Run everything from `workshop/starter/`:

```bash
uv sync
cp .env.example .env                              # then fill in project values
gcloud auth application-default login

uv run adk web agents --allow_origins='*'         # dev UI; pick any agent
uv run python agents/copywriter/agent.py          # one specialist as an A2A server
                                                  # (port 8080; brand_strategist defaults to 8082; override with PORT)

uv run python deploy/deploy_all_specialists.py    # 5 Cloud Run services; writes *_AGENT_URL into .env
uv run python deploy/deploy_orchestrator.py --action deploy   # Agent Engine; writes AGENT_ENGINE_* into .env
uv run python deploy/deploy_orchestrator.py --action test
uv run run_campaign.py                            # end-to-end run against the deployed orchestrator
bash deploy/teardown_gcp.sh                       # deletes all cloud resources, including image buckets
```

There is no test suite, linter, or CI. A quick wiring check that makes no model calls is to import an agent:

```bash
cd agents && uv run --project .. python -c "from copywriter.agent import root_agent as a; print(a.name, a.tools)"
```

## Architecture

`creative_director` (Agent Engine) orchestrates five specialists (Cloud Run): `brand_strategist` → `copywriter` → `designer` → `critic` → `project_manager`.

- **Wiring is by environment variable.** The orchestrator reads `STRATEGIST_`, `COPYWRITER_`, `DESIGNER_`, `CRITIC_`, and `PM_AGENT_URL` at import time. Each URL that is set becomes a `RemoteA2aAgent` wrapped in an `AgentTool`, and a matching line is added to the prompt's `{available_agents}` placeholder. Unset specialists are simply absent.
- **The pipeline is prompt-driven, not code.** Sequencing, error handling, and the revision loop all live in `creative_director/prompt.py`. That string goes through `.format()`, so literal braces must be doubled. Specialists do not see the orchestrator's history, so the prompt has it pass all upstream output explicitly in each call.
- **The Critic's output format is a contract.** The orchestrator prompt looks for the `POSTS REVIEW` / `VISUALS REVIEW` / `OVERALL ASSESSMENT` headings and `Status: NEEDS_REVISION`. Change `critic/agent.py` and `creative_director/prompt.py` together. The Critic re-reviews after each revision, up to `MAX_REVISION_ROUNDS` (default 1); if work is still rejected, the campaign continues and says so.
- **Images travel as `gcs_uri` strings.** The Designer uploads to `GCS_IMAGES_BUCKET`, the Critic has Vertex read the URI server-side, and the orchestrator's local tools turn it into an ADK artifact (`display_image`) or a one-hour signed URL (`get_image_links`). `get_image_links` derives the concept name from the `{concept_name}-{8 hex}.{ext}` blob name.
- **The image model is called directly**, inside `generate_image`, because it does not support function calling and so cannot back an ADK agent.
- **Notion is optional.** `project_manager` only takes its Notion MCP branch when all three `NOTION_*` variables are set. The text timeline is always the primary deliverable.

## Constraints that are easy to break

- **Each agent directory is deployed on its own**: it is the whole Docker build context, or the `extra_packages` tarball for the orchestrator. Agents cannot import from each other or from a shared module, which is why `retry.py` is duplicated (`project_manager` and `creative_director` deliberately use different values).
- **Keep the `try: from .x import … / except ImportError: from x import …` pattern** for sibling imports. `adk web` loads agents as packages, while the containers run `python agent.py`.
- **Dependencies are declared in several places.** A new one goes in the agent's own `pyproject.toml` and the root `pyproject.toml` (for local runs). For the orchestrator, also add it to the `requirements` list in `deploy/deploy_orchestrator.py`. `google-adk[a2a]` is pinned to the same version in all of them.
- **New environment variables do not reach deployed agents automatically.** Add them to `deploy_single_agent` in `deploy_all_specialists.py`, or to `env_vars` in `deploy_orchestrator.py`.
- **`GOOGLE_CLOUD_LOCATION` is not `CLOUD_RUN_REGION`.** The first routes model calls and is usually `global` (needed for preview models); the second must be a real region and is used for Cloud Run and Agent Engine.
- **Adding a specialist** means updating `AGENTS` in `deploy_all_specialists.py`, both name mappings in `env_utils.py`, the URL handling in `deploy_orchestrator.py`, `creative_director/agent.py` and its prompt, and the service list in `teardown_gcp.sh`.
- `deploy_orchestrator.py --auto-deploy-specialists` does not write the specialist URLs to `.env`; running the two deploy scripts separately does.
- (Fixed on the capstone branch) `deploy_orchestrator.py --action cleanup` used `agent_engines.delete(resource_name=...)`; the locked SDK only accepts `name=`. Upstream still has the bug.
- (Fixed on the capstone branch) `teardown_gcp.sh` now also reads `GOOGLE_CLOUD_PROJECT` and `CLOUD_RUN_REGION`, as in `.env.example`. The original names (`GCP_PROJECT_ID`/`PROJECT_ID`, `GCP_REGION`/`LOCATION`) still take priority.

## Docs

- `docs/` is the GitHub Pages source, so changes go live on merge to `main`. It is `claat` output, but its `index.lab.md` source is gitignored, so edits are made to `docs/index.html` directly.
- The README cites many `file.py:Lx-Ly` ranges. Update them when edits shift lines in the starter code.


Goal: Interview Kickstart agentic AI capstone, Project 6 (Multi-Agent Creative Studio), built from workshop/starter by filling in the TODOs. Work on the capstone branch only.
Rules: Explain each file and design decision as you build. Plan before coding and wait for my approval. Never open, print or commit .env. Never hard-code project IDs, numbers, bucket names, URLs, tokens or keys; read them from environment variables and use placeholders in docs. Never run git add -A or git add . without showing git status first. Work one agent at a time and test locally in ADK web before deploying.
Stack: Google ADK, A2A, Cloud Run (specialists), Vertex AI Agent Engine (orchestrator), Gemini on Vertex AI.

## Project context
Capstone for Interview Kickstart's agentic AI course: Project 6, Multi-Agent Creative Studio, built from the starter in workshop/starter by filling in the TODOs, with minimal changes to the reference design. Deliverables: README (with a screenshot walkthrough of a real cloud run), code in a public GitHub repo, and the project files as a zip for the course form. The requirements doc accepts screenshots in place of a video.

## My goals
I'm new to this stack. I want to understand how everything works under the hood: what each agent does, its code, the logic, and how agents communicate over A2A. Explain as you build, and keep changes small enough for me to review.

## Decisions so far
- Work on the capstone branch only; origin is my own repo (public since 2026-12-31); upstream is the original repo (read-only). `main` was fast-forwarded to `capstone` for submission.
- Notion MCP integration: originally to be skipped, later implemented and tested in the Project Manager. It stays optional at run time (only used when the three `NOTION_*` variables are set).
- Test locally in ADK web before deploying anything.
- Agents use Gemini on Vertex AI in my own Google Cloud project (pay-as-you-go, budget alert set). Be careful with calls that cost money, and avoid unnecessary repeated runs.

## Plan (original 12-day plan; everything below is now done, see the progress log)
Day 1 setup and smoke test: DONE.
Day 2 Brand Strategist and Copywriter. Day 3 Designer and Critic. Day 4 Project Manager (no Notion) plus A2A check.
Day 5 deploy specialists to Cloud Run. Day 6 wire and deploy the orchestrator. Day 7 run a full campaign.
Day 8 revision loop (force a NEEDS_REVISION case). Day 9 tests and error handling. Day 10 README and architecture diagram.
Day 11 demo recording. Day 12 final checks.
Keep the Critic gate and revision loop working; they are the core of the architecture.

## Progress log
Update this section at the end of each work session with what was done and what is next.
- 2026-12-19: All six agents' TODOs filled in (Notion skipped). Each specialist tested in ADK web. Full campaign run locally over A2A passed, including one Critic-triggered Designer revision. Not deployed yet.
  - Next: fix the two deploy script bugs above, deploy specialists to Cloud Run, then the orchestrator.
  - Open: the Critic can report a visual score when `review_image` returns an error; README line ranges need updating.

- 2026-12-25: Added configurable revision loop (`MAX_REVISION_ROUNDS`, default 1; Critic re-reviews after each revision), Notion MCP in the Project Manager (tested locally: project plus 4 linked tasks created), Critic hardening (retries, and a failed image review is reported as NOT_REVIEWED, never scored), and fixed the two script bugs above.
  - Tested: Notion run, Critic failure case, Critic on a real image. NOT yet tested: the new re-review loop in a full campaign run.
  - Requirements doc (in Downloads, not in the repo) says: public repo, every TODO done, revisions re-checked by the Critic, inspect deployed agent cards with the A2A Inspector.
  - Next: one full local campaign to see the re-review loop, then deploy specialists, then orchestrator.

- 2026-12-27: Full local campaign passed with the Critic re-review loop. Notion failed once in that run (title property sent with quote marks in its name); added a schema-name rule and a `validation_error` hint, then a standalone Project Manager test passed. Director prompt now keeps the Project Manager's Notion Status line in the final answer.
  - Deployed: 5 specialists on Cloud Run (agent cards verified) and the Creative Director on Agent Engine. Needed in the project (not in the repo): `roles/run.builder` and `roles/aiplatform.user` on the default compute service account, plus a `<project>-agent-staging` bucket created by hand.
  - Next: first full campaign in the Agent Engine playground; expect possible permission errors for image links (signing) or bucket reads. Then A2A Inspector screenshot, README, demo, zip.

- 2026-12-27 (later): Cloud run passed after fixing IAM (`aiplatform.user` for specialists; Token Creator on the compute account for the Agent Engine service agent, so signed image links work). Added a `Status = Planning` rule for new Notion projects, `workshop/starter/tests/` (offline checks and a live Critic format check; both pass), and a new README.md written for the submission (old starter README replaced).
  - Next: record the demo (final cloud run), A2A Inspector screenshot, add screenshots, fill in `<DEMO_VIDEO_URL>` in README, build the zip with `git archive`, decide when to make the repo public, tear down after grading.

- 2026-12-31: Final cloud campaign passed in the Agent Engine playground (16 events, Critic approved 9/10 and 9/10 at the first review, so the revision loop did not fire in this run; it was exercised in earlier runs). `get_image_links` worked inside the campaign (signed links), and Notion got the project with Status = Planning plus 8 linked tasks. A2A Inspector reported "No problems" for the deployed Copywriter. The demo is now a screenshot walkthrough in the README (`screenshots/`, with project IDs and URLs cropped or masked) instead of a video. History was scanned for secrets (none), `main` was fast-forwarded to `capstone`, the repo was made public, and the submission zip was built with `git archive`.
  - Public access was removed from the five Cloud Run services (anonymous calls now return 403), so campaigns cannot run until it is restored: `gcloud run services add-iam-policy-binding <service> --member=allUsers --role=roles/run.invoker --region <CLOUD_RUN_REGION> --project <PROJECT_ID>` for each specialist, then wait a minute or two.
  - Next: restore access only if the reviewers ask for a live run. Tear down with `deploy/teardown_gcp.sh` after grading.
