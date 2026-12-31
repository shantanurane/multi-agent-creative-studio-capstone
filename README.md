# Multi-Agent Creative Studio

Turn one sentence ("Launch a campaign for EcoFlow, a smart water bottle that tracks hydration. Target health-conscious millennials.") into a complete Instagram campaign: audience research, three captions, three generated images, an automatic quality review with a revision loop, and a project plan that can be synced to Notion.

Six agents do the work. Five run as independent services on **Cloud Run**, and a sixth, the **Creative Director**, runs on **Vertex AI Agent Engine** and coordinates them over the **A2A** protocol. The Project Manager reaches Notion through **MCP**.

Built with Google ADK, A2A, MCP, Gemini on Vertex AI, Cloud Run, Agent Engine, Cloud Storage and Secret Manager.

## Demo

This is one real campaign run against the **deployed** system: five specialists on Cloud Run, the Creative Director on Agent Engine, images in Cloud Storage and a live Notion workspace. The screenshots are in [screenshots/](screenshots/). Project IDs, project numbers and service URLs have been cropped or masked.

**The brief** (typed into the Agent Engine playground):

> Launch campaign for EcoFlow, a smart water bottle that tracks hydration. Target: millennials. Every image must show the word EcoFlow clearly spelled on the bottle.

### 1. Starting state

Notion's Projects and Tasks databases are empty before the run, so everything you see afterwards was created by the agents.

![Notion databases before the run](screenshots/01-notion-before.png)

### 2. The deployed specialists

Five Cloud Run services, one per specialist, all healthy and scaled to zero when idle.

![Five specialists on Cloud Run](screenshots/02-cloud-run-services.png)

### 3. A2A agent cards

Every specialist publishes an A2A agent card at `/.well-known/agent.json`. This is the card the Creative Director reads to discover it. The first image is the Brand Strategist's raw card. The second is the Copywriter's card loaded in the [A2A Inspector](https://github.com/a2aproject/a2a-inspector), which reports **"No problems"** against the A2A specification and lists the agent's skills (including the ADK skill tools it uses to load copywriting guidance on demand).

![Brand Strategist agent card](screenshots/03-agent-card.png)

![Copywriter card in the A2A Inspector](screenshots/04-a2a-inspector.png)

### 4. The pipeline in the playground

The event list shows the Director calling each specialist as a tool over A2A, in order: `brand_strategist`, `copywriter`, `designer` (three images, shown through `display_image`), then `critic`, then `get_image_links` and `project_manager`. Sixteen events in total.

![Events 1 to 6: plan, research, copywriting, designer call](screenshots/05a-playground-events.png)

![Events 7 to 14: images, Critic review, signed image links, project manager call](screenshots/05b-playground-events.png)

![Events 15 to 16: project plan and final answer](screenshots/05c-playground-events.png)

**Quality gate.** In this run the Critic scored the posts 9/10 and the visuals 9/10 and returned `APPROVED` at the first review, so the revision loop did not need to fire. The Critic checked the generated images themselves (Vertex reads them from Cloud Storage), including the requirement that "EcoFlow" be spelled correctly on the bottle. The revision path (the Critic returns `NEEDS_REVISION`, the Director sends the feedback to the Designer or Copywriter, and the Critic re-reviews the new version) was exercised in earlier local and cloud runs. Whether it fires depends on the model's judgement, so a run can go either way. See [The quality gate and revision loop](#the-quality-gate-and-revision-loop) for how it works.

### 5. The final answer

The Director's last message combines research, captions, visual concepts, the Critic's verdict, the project timeline, the Notion status and links to the generated images.

![Final answer with timeline, Notion status and image links](screenshots/06-final-answer.png)

### 6. A generated image

One of the three images (the "Purity Baseline" concept), opened from the one-hour signed link in the final answer. The bottle carries the requested "EcoFlow" wordmark.

<img src="screenshots/07-generated-image.png" alt="Generated EcoFlow bottle image" width="420">

### 7. The result in Notion

The Project Manager created the project (Status set to **Planning**) and eight linked tasks with due dates, through the Notion MCP server.

![Notion project and linked tasks after the run](screenshots/08-notion-after.png)

## Contents

1. [How it works](#how-it-works)
2. [The six agents](#the-six-agents)
3. [The quality gate and revision loop](#the-quality-gate-and-revision-loop)
4. [Repository layout](#repository-layout)
5. [Prerequisites](#prerequisites)
6. [Configuration](#configuration)
7. [Run locally](#run-locally)
8. [Deploy to Google Cloud](#deploy-to-google-cloud)
9. [Verify](#verify)
10. [Tear down](#tear-down)
11. [Sample briefs](#sample-briefs)
12. [Reliability and security](#reliability-and-security)
13. [Troubleshooting](#troubleshooting)
14. [What was changed from the starter](#what-was-changed-from-the-starter)
15. [Known limitations](#known-limitations)
16. [Acknowledgments and license](#acknowledgments-and-license)

## How it works

The user talks only to the Creative Director. It treats each specialist as a remote tool: it sends a request over A2A, waits for the answer, and passes that answer to the next specialist. Specialists never call each other.

```mermaid
flowchart LR
    User["User brief"] --> CD["Creative Director<br/>Vertex AI Agent Engine"]

    CD -- "A2A" --> BS["Brand Strategist<br/>Cloud Run"]
    CD -- "A2A" --> CW["Copywriter<br/>Cloud Run"]
    CD -- "A2A" --> DS["Designer<br/>Cloud Run"]
    CD -- "A2A" --> CR["Critic<br/>Cloud Run"]
    CD -- "A2A" --> PM["Project Manager<br/>Cloud Run"]

    BS --> Search["Google Search"]
    CW --> Skill["instagram-copywriting Skill"]
    DS --> Img["Gemini image model"]
    DS --> GCS[("Cloud Storage<br/>generated images")]
    CR --> GCS
    CD -- "signed links" --> GCS
    PM -- "MCP" --> NMCP["Notion MCP server"]
    NMCP --> Notion["Notion workspace"]
    SM["Secret Manager"] -. "Notion token and IDs" .-> PM

    BS & CW & DS & CR & PM & CD --> Gemini["Gemini on Vertex AI"]
```

### One campaign run

```mermaid
sequenceDiagram
    participant U as User
    participant CD as Creative Director
    participant BS as Brand Strategist
    participant CW as Copywriter
    participant DS as Designer
    participant CR as Critic
    participant PM as Project Manager

    U->>CD: campaign brief
    CD->>BS: brief
    BS-->>CD: audience, competitors, trends
    CD->>CW: brief + research
    CW-->>CD: 3 captions
    CD->>DS: brief + captions
    DS-->>CD: concepts + gcs_uri per image
    CD->>CR: captions + gcs_uri values
    CR-->>CD: POSTS / VISUALS / OVERALL review

    loop while NEEDS_REVISION and rounds remain (MAX_REVISION_ROUNDS)
        CD->>CW: revise captions with the Critic's feedback (if posts failed)
        CD->>DS: revise visuals with the Critic's feedback (if visuals failed)
        CD->>CR: re-review the latest captions and images
        CR-->>CD: new verdict
    end

    CD->>PM: approved campaign + image links
    PM-->>CD: timeline, tasks, budget, milestones (+ Notion project)
    CD-->>U: finished campaign
```

Two design points worth knowing:

- **The pipeline is written in the Director's prompt, not in code.** Order, error handling and the revision loop are plain-English rules in [`creative_director/prompt.py`](workshop/starter/agents/creative_director/prompt.py). Specialists don't see the Director's history, so the prompt tells it to pass all earlier output explicitly in each call.
- **Images travel as `gs://` addresses, never as bytes.** The Designer uploads each image to Cloud Storage and returns the address. The Critic has Vertex AI read the image from that address. The Director turns addresses into one-hour signed web links for the final answer.

## The six agents

| Agent | Runs on | What it does |
|---|---|---|
| **Brand Strategist** | Cloud Run | Research only. Uses Google Search (always with the current year) to produce *Audience Insights*, *Competitive Analysis*, *Trending Topics* and *Key Strategic Insights*. Its instruction forbids writing copy or designs. |
| **Copywriter** | Cloud Run | Writes exactly three captions in different tones, each with a hook, hashtags and a call to action. It loads the `instagram-copywriting` **ADK Skill** (formulas, platform rules, voice examples) on demand. |
| **Designer** | Cloud Run | Writes a visual concept per caption, then calls `generate_image`, which calls a Gemini image model directly and uploads the result to Cloud Storage. The image model can't use tools, so it is called from inside the tool and not as an agent. |
| **Critic** | Cloud Run | Scores captions and images from 1 to 10 and returns `APPROVED` or `NEEDS_REVISION` in a strict format. For images it calls `review_image`, which makes Gemini look at the real picture. |
| **Project Manager** | Cloud Run | Produces a timeline, task list, budget and milestones. When Notion is configured, it also creates the project and its tasks through the Notion **MCP** server. |
| **Creative Director** | Agent Engine | The orchestrator. Calls the five specialists in order, carries context forward, runs the revision loop and assembles the final campaign. |

## The quality gate and revision loop

The Critic's output is a contract. The Director looks for the headings `POSTS REVIEW`, `VISUALS REVIEW` and `OVERALL ASSESSMENT`, and for `Status: NEEDS_REVISION`. If the Critic's wording changes, the loop breaks, so change [`critic/agent.py`](workshop/starter/agents/critic/agent.py) and the Director's prompt together.

When a deliverable is `NEEDS_REVISION`:

1. The Director sends the original brief, the first version and the Critic's feedback to the Copywriter (posts) or the Designer (visuals).
2. It sends the **latest** captions and images back to the Critic for a **re-review**.
3. It repeats until the work is approved or `MAX_REVISION_ROUNDS` is reached (default `1`). Then it continues to the Project Manager and states which deliverable is still not approved.

If an image review itself fails (for example an unreadable address), the Critic reports `NOT_REVIEWED` with the exact error and `All Approved: NO`. It never invents a score for an image it did not see, and the Director asks the Critic again instead of regenerating images.

## Repository layout

```
.
├── README.md                  This file
├── CLAUDE.md                  Working notes for AI coding assistants (architecture, constraints, progress log)
├── docs/                      The original published codelab (GitHub Pages source)
└── workshop/
    └── starter/
        ├── .env.example       Every setting, with placeholders
        ├── run_campaign.py    Runs a campaign against the deployed Director
        ├── agents/
        │   ├── brand_strategist/     agent.py, Dockerfile, retry.py
        │   ├── copywriter/           agent.py, Dockerfile, skills/instagram-copywriting/
        │   ├── designer/             agent.py, image_gen_tool.py, Dockerfile
        │   ├── critic/               agent.py, image_review_tool.py, Dockerfile
        │   ├── project_manager/      agent.py (optional Notion MCP), Dockerfile
        │   └── creative_director/    agent.py, prompt.py, image tools (no Dockerfile: Agent Engine)
        ├── deploy/
        │   ├── deploy_all_specialists.py   five Cloud Run services; writes their URLs to .env
        │   ├── deploy_orchestrator.py      Director to Agent Engine; writes its resource name to .env
        │   ├── env_utils.py                reads and updates .env
        │   └── teardown_gcp.sh             deletes everything created
        └── tests/
            ├── offline_checks.py           no cloud calls, no cost
            └── check_critic_format.py      two small Gemini calls
```

Each agent folder is deployed on its own (it is the whole Docker build context), so agents cannot import from one another. That is why `retry.py` is repeated in each folder.

## Prerequisites

- A Google Cloud project with billing enabled
- Python 3.11 or 3.12, [`uv`](https://docs.astral.sh/uv/), and the [`gcloud` CLI](https://cloud.google.com/sdk/docs/install)
- Node.js and npm, only for the optional Notion integration
- A Notion account, only for the optional Notion integration

Enable the APIs once:

```bash
gcloud services enable \
  aiplatform.googleapis.com run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com generativelanguage.googleapis.com iam.googleapis.com \
  cloudresourcemanager.googleapis.com storage.googleapis.com secretmanager.googleapis.com \
  apphub.googleapis.com
```

Create the image bucket and log in for local runs:

```bash
gcloud storage buckets create gs://<PROJECT_ID>-campaign-images --location=us-central1
gcloud auth application-default login
```

## Configuration

All settings come from environment variables. Nothing important is hard-coded.

```bash
cd workshop/starter
uv sync
cp .env.example .env     # then edit .env; it is git-ignored and must never be committed
```

| Variable | Meaning |
|---|---|
| `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_PROJECT_NUMBER` | Your project ID and number |
| `GOOGLE_CLOUD_LOCATION` | Where model calls go. Use `global` for preview models. **Not** the Cloud Run region |
| `CLOUD_RUN_REGION` | Region for Cloud Run and Agent Engine, for example `us-central1`. Never `global` |
| `GCS_IMAGES_BUCKET` | Bucket for generated images, name only (no `gs://`) |
| `GEMINI_MODEL`, `GEMINI_IMAGE_MODEL` | Text model and image model |
| `MAX_REVISION_ROUNDS` | How many revise-and-re-review rounds the Director may run. Default `1` |
| `*_AGENT_URL` (five) | Filled in automatically by the deploy script. Locally, set them to `http://localhost:<port>` |
| `AGENT_ENGINE_ID`, `AGENT_ENGINE_RESOURCE_NAME` | Filled in automatically by the orchestrator deploy |
| `NOTION_TOKEN`, `NOTION_PROJECT_DATABASE_ID`, `NOTION_TASKS_DATABASE_ID` | Optional. All three must be set to enable Notion. At deploy time they are stored in Secret Manager |

**Note:** if a deployed agent needs a new variable, add it to `deploy_single_agent` in `deploy_all_specialists.py` or to `env_vars` in `deploy_orchestrator.py`. Changing `.env` alone doesn't change a deployed service, and you must redeploy.

### Optional: Notion

1. Add the Notion *Projects & Tasks* template to your workspace and delete its sample entries.
2. Create a connection (integration) with read, update and insert content access, and share both databases with it.
3. Put the token and the two database IDs (the 32 characters before `?v=` in each database's address) in `.env`.
4. Install the connector: `npm install -g @notionhq/notion-mcp-server@1.9.1`

Without these three values the Project Manager still returns a full text plan.

## Run locally

Run one agent in the ADK dev UI (pick it from the dropdown):

```bash
cd workshop/starter
uv run adk web agents --allow_origins='*'
```

Run the whole pipeline locally, with the specialists as real A2A servers on your machine:

```bash
cd workshop/starter

PORT=8001 uv run python agents/brand_strategist/agent.py &
PORT=8002 uv run python agents/copywriter/agent.py &
PORT=8003 uv run python agents/designer/agent.py &
PORT=8004 uv run python agents/critic/agent.py &
PORT=8005 uv run python agents/project_manager/agent.py &

export STRATEGIST_AGENT_URL=http://localhost:8001
export COPYWRITER_AGENT_URL=http://localhost:8002
export DESIGNER_AGENT_URL=http://localhost:8003
export CRITIC_AGENT_URL=http://localhost:8004
export PM_AGENT_URL=http://localhost:8005

sleep 15
uv run adk web agents --allow_origins='*'    # pick creative_director
```

Stop everything with Ctrl+C, then `kill %1 %2 %3 %4 %5`. A campaign makes real Gemini and image calls, so it costs money.

## Deploy to Google Cloud

**1. Permissions (once per project).** New projects don't give the default compute service account the access that builds and runtime need:

```bash
PROJECT_ID=$(gcloud config get-value project)
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
COMPUTE_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"

# build Cloud Run services from source
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:${COMPUTE_SA}" --role="roles/run.builder"
# let the specialists call Gemini
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:${COMPUTE_SA}" --role="roles/aiplatform.user"
# let the Director (Agent Engine) sign image links as that account
gcloud iam service-accounts add-iam-policy-binding "$COMPUTE_SA" \
  --member="serviceAccount:service-${PROJECT_NUMBER}@gcp-sa-aiplatform-re.iam.gserviceaccount.com" \
  --role="roles/iam.serviceAccountTokenCreator"
```

**2. Staging bucket for the Director:**

```bash
gcloud storage buckets create gs://${PROJECT_ID}-agent-staging --location=us-central1
```

**3. Deploy the five specialists** (several minutes; builds run one after another):

```bash
cd workshop/starter
uv run python deploy/deploy_all_specialists.py
```

**4. Deploy the Creative Director:**

```bash
uv run python deploy/deploy_orchestrator.py --action deploy
```

**5. Run a campaign.** Open the Director in the Google Cloud console under *Vertex AI, Agent Engine* and use its **Playground** tab, or run:

```bash
uv run run_campaign.py
```

## Verify

| What | How |
|---|---|
| A specialist is alive | Open `<service URL>/.well-known/agent.json`. It returns that agent's **agent card** (name, description, skills) |
| Cards in a friendlier view | Use the [A2A Inspector](https://github.com/a2aproject/a2a-inspector) (`workshop/setup_inspector.sh`) and connect it to a service URL |
| Tool logic without cloud calls | `uv run python tests/offline_checks.py` |
| The Critic's output contract | `uv run python tests/check_critic_format.py` (two small Gemini calls): a good sample must be approved and a bad one rejected, with the three headings present |
| Images are stored | `gcloud storage ls gs://<PROJECT_ID>-campaign-images/campaign-images/` |
| The revision loop | Run a campaign and watch for: Critic rejects, one specialist runs again, then a second Critic call |
| Notion | A new project with linked tasks appears. The final answer ends the plan with a **Notion Status** line |
| Logs | Cloud Run: `gcloud run services logs read <service> --region us-central1`. Director: Logs Explorer with `resource.type="aiplatform.googleapis.com/ReasoningEngine"` |

## Tear down

```bash
bash deploy/teardown_gcp.sh
```

It asks for confirmation, then deletes the Cloud Run services, the Agent Engine, the Artifact Registry repository, **the storage buckets including your generated images**, and the Notion secrets. Download any images you want to keep first. The two IAM grants above are left in place. Remove them in IAM if you want to undo them.

## Sample briefs

- `Launch campaign for EcoFlow, a smart water bottle that tracks hydration. Target health-conscious millennials.`
- `Just do market research for a standing desk brand aimed at remote workers.` (calls only the Strategist)
- `Write 3 Instagram captions for a cold-brew coffee subscription.` (calls only the Copywriter)
- `Create a complete campaign with a 4-week timeline for a reusable-notebook startup.`

## Reliability and security

**Reliability**

- Every agent's model calls retry with exponential backoff on 429 and 5xx errors. The Director (five attempts) retries more than most specialists (three), since it depends on all of them. The Project Manager, which runs last, also uses five.
- The Designer's image call and the Critic's image review each carry their own retry settings.
- The Director has a 120-second model timeout and an output limit, so a stuck call gives up.
- A Notion `400 validation_error` is rewritten into a specific recovery hint (re-read the schema and copy property names exactly), and the plan never depends on Notion: the text timeline is always produced.
- A rate-limit failure of a specialist is retried once by the Director. A Project Manager failure doesn't discard the finished campaign.

**Security**

- Never commit `.env`. Only `.env.example` (placeholders) is tracked. Notion values live in Secret Manager when deployed.
- Use `gcloud auth application-default login` for local access. Do not create or commit service-account key files.
- **The specialists are deployed with public access** so that agent cards can be fetched, and the Director calls them without a login. Anyone who has a service address can send it requests, which would use your Gemini quota. Keep the addresses private. To limit exposure: lower `--max-instances` in `deploy_all_specialists.py`, set Vertex AI quotas and a budget alert, and for real use put the services behind IAM authentication (the Director would then need to send an identity token). The Director itself has no public address and needs a Google login with access to the project.
- Image links are signed, expire after one hour, and are created on demand.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `Bucket not found` or a 404 mentioning a placeholder bucket name | `GCS_IMAGES_BUCKET` still holds the sample value, or the server was started before `.env` was saved. Fix the value and restart |
| Cloud Run deploy fails with `403 ... storage.objects.get` | The compute service account lacks `roles/run.builder`. See *Permissions* above |
| A specialist returns `403 PERMISSION_DENIED ... aiplatform.endpoints.predict` | The compute service account lacks `roles/aiplatform.user` |
| `get_image_links` fails with `iam.serviceAccounts.signBlob` denied | The Agent Engine service agent needs the Token Creator role on the compute service account |
| Notion `400` about a property that doesn't exist | The model quoted a property name. The instruction and the error hint now guard against this. Check the Notion connection has access to both databases |
| `deploy_orchestrator.py` cannot find the staging bucket | Create `gs://<PROJECT_ID>-agent-staging` first |
| The Director run ends with `503 UNAVAILABLE` while saving the session | A temporary Google-side fault. Start a new session and retry |
| Specialist deploy lists 0 of 5 services | Read the first error in the output. The usual causes are missing APIs or the permissions above |
| Image links don't open when running locally | Signing needs a service account. Set `SIGNING_SERVICE_ACCOUNT` and grant your account the Token Creator role on it. They work in the cloud deployment |

## What was changed from the starter

The starter is a scaffold with numbered `# TODO` markers. This repository completes all of them and adds the following. Added code is marked with `>>> ADDED CODE START` and `<<< ADDED CODE END` comments, and original starter lines that were replaced are kept as comments.

- **All six agents implemented:** the Strategist's instruction and `google_search`; the Copywriter's Skill loading; the Designer's image generation, extraction and upload; the Critic's image review; the Project Manager's instruction, plain agent and Notion MCP agent; the Director's remote A2A wiring and context compaction.
- **Critic re-review after every revision** and a configurable limit, `MAX_REVISION_ROUNDS` (the starter's prompt stopped after one revision with no re-review).
- **Critic hardening:** retries on image review, and a failed review is reported as `NOT_REVIEWED`, never scored.
- **Notion fixes:** a rule and an error hint for property names, and a default project Status of Planning. The Director keeps the Notion Status line in the final answer.
- **Deploy script fixes:** the `--action cleanup` argument (`name=`), and `teardown_gcp.sh` now reads the variable names used in `.env.example`.
- **Tests and this README.**

One detail worth knowing: the starter's hint for the compaction summarizer names the model setting `model_id`, but the field is `model` (`model_id` is silently ignored), so the code uses `model` and reads the name from `GEMINI_MODEL`.

## Known limitations

- Each campaign run creates a **new** Notion project. It does not look for an existing one.
- Context compaction summarizes after every three user messages, so it doesn't shorten a campaign run from a single request.
- The Agent Engine playground may not show images inline (it asks for an artifact feature the deployment doesn't provide). The final answer contains signed links instead.
- The revision limit defaults to one round. If the Critic still rejects the revised work, the campaign continues and says so.
- Specialist addresses are public (see Security).

## Acknowledgments and license

This project is built from the *AI Creative Studio* codelab and starter by Saoussen Chaabnia and Mete Atamel, adapted by Animesh ([ANI-IN/Multi-Agent-Creative-Studio](https://github.com/ANI-IN/Multi-Agent-Creative-Studio)). Thanks to the maintainers of [Google ADK](https://google.github.io/adk-docs/), the [A2A protocol](https://github.com/a2aproject), the [Model Context Protocol](https://modelcontextprotocol.io/) and the [Notion MCP server](https://github.com/makenotion/notion-mcp-server).

Licensed under the Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). The original copyright notices are retained, and modifications are marked in the code.
