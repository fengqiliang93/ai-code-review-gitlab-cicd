# GitLab + ai-code-review Setup Guide for Non-Admins

This guide is for the common situation where:

- you want to enable `ai-code-review` in an existing GitLab project
- you do not have GitLab instance admin permissions
- you may or may not have project `Maintainer` permissions
- you want the runner to live on a machine in the same LAN as GitLab
- you do not know how the target GitLab was originally deployed

The guide is split by role so you can use it yourself and also hand parts of it to the project administrator or GitLab administrator.

## 1. What You Are Building

```mermaid
flowchart TD
    A[Developer pushes feature branch] --> B[GitLab Merge Request]
    B --> C[MR pipeline starts]
    C --> D[GitLab Runner on LAN machine]
    D --> E[ai-code-review container]
    E --> F[AI gateway / OpenAI-compatible API]
    F --> E
    E --> G[Review posted back to MR]
```

## 2. Roles and Responsibilities

| Role | What they do |
|---|---|
| You | Prepare runner machine, verify network, update CI config, test end to end |
| Project Maintainer | Create project runner, create access token, configure CI/CD variables |
| GitLab Admin | Only needed if project runners or tokens are restricted, or if network/certificate policy blocks the setup |

## 3. Minimum Requirements

You need these four things to be true:

1. The runner machine can reach the GitLab web URL.
2. The runner machine can reach the AI gateway URL.
3. Someone with project `Maintainer` access can create a project runner.
4. Someone with project `Maintainer` access can set CI/CD variables.

## 4. Network Checklist

Run these commands from the runner machine before asking anyone to configure GitLab:

```bash
curl -I https://gitlab.example.com
curl https://gitlab.example.com/api/v4/version
curl http://ai-gateway.internal:18181/v1/models
```

Expected outcome:

- the first two commands prove the runner machine can reach GitLab
- the third command proves the runner machine can reach the AI gateway

If any of these fail, fix networking first. GitLab permissions will not help if the runner machine cannot reach the required endpoints.

## 5. Information to Collect Up Front

Ask the project maintainer for these items:

| Item | Example |
|---|---|
| GitLab base URL | `https://gitlab.example.com` |
| Project path | `group/project` |
| Default branch | `main` |
| Whether project runners are allowed | `yes` |
| Whether project access tokens are allowed | `yes` |
| Whether MR pipelines are enabled | `yes` |

Prepare these items yourself:

| Item | Example |
|---|---|
| Runner machine IP | `10.0.0.25` |
| AI gateway base URL | `http://10.0.0.10:18181/v1` |
| AI model name | `gpt-5.5` |
| AI API key | `sk-...` |
| Review image source | `10.100.15.9:5000/ai-code-review:compat-cpu` |

### 5.3 Extra requirements for offline or LAN-only environments

If the runner machine cannot access the public internet, prepare at least these three image classes in advance:

| Image | Purpose |
|---|---|
| `gitlab/gitlab-runner:*` | runner service image |
| `gitlab-runner-helper:*` | helper image used during clone, artifact, and cache steps |
| `10.100.15.9:5000/ai-code-review:compat-cpu` | AI review job image |

The helper image must match the runner version and CPU architecture exactly. For example, if the runner is `v18.8.0` on x86_64, mirror:

```text
registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0
```

Recommended mirroring commands:

```bash
docker pull registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0
docker tag registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0 \
  10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0
docker push 10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0
```

## 6. Architecture Choices

For this scenario, prefer:

- `Project Runner`, not `Instance Runner`
- a dedicated LAN machine, not the GitLab host
- Docker executor, not shell executor
- MR-triggered review jobs, not default-branch push jobs

Why:

- `Project Runner` is usually available to project maintainers and does not require GitLab admin access
- a dedicated LAN machine isolates CI execution from the GitLab host
- Docker executor gives a repeatable runtime for `ai-code-review`
- MR-triggered jobs match the normal review flow and avoid spamming `main`

GitLab documentation:

- Runner scope: <https://docs.gitlab.com/ci/runners/runners_scope/>
- Runner registration: <https://docs.gitlab.com/runner/register/>
- Project access tokens: <https://docs.gitlab.com/user/project/settings/project_access_tokens/>

## 7. Step-by-Step Implementation

### Step 1: Prepare the Runner Machine

Install Docker on the LAN machine.

Create a config directory:

```bash
mkdir -p /srv/gitlab-runner/config
```

Start the runner container:

```bash
docker run -d \
  --name gitlab-runner \
  --restart always \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  gitlab/gitlab-runner:latest
```

What this does:

- starts a runner service
- stores runner config on the host
- allows the runner to start Docker job containers

### Step 2: Ask the Project Maintainer to Create a Project Runner

GitLab UI path:

```text
Project -> Settings -> CI/CD -> Runners -> Create project runner
```

Ask them to send you the `Runner authentication token`, which typically starts with `glrt-`.

### Step 3: Register the Runner on the LAN Machine

Use the repository helper script on the runner machine:

```bash
export GITLAB_URL=https://gitlab.example.com
export RUNNER_AUTHENTICATION_TOKEN=glrt-xxxxxxxxxxxxxxxx
bash deploy/gitlab/register-runner.sh
```

After registration, the maintainer should see the runner as `online` in the project runner list.

Notes:

- `deploy/gitlab/register-runner.sh` already passes `--template-config`
- `pull_policy = ["if-not-present"]` is applied from `deploy/gitlab/runner.template.toml`
- GitLab Runner does not expose a dedicated `register` flag for Docker `pull_policy`
- For offline setups, also set this in the template or generated `config.toml`:

```toml
helper_image = "10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0"
```

```mermaid
sequenceDiagram
    participant M as Project Maintainer
    participant G as GitLab
    participant R as Runner Machine
    M->>G: Create project runner
    G-->>M: Return glrt token
    M->>R: Send glrt token
    R->>G: Register gitlab-runner with token
    G-->>M: Runner shows online
```

### Step 4: Ask the Project Maintainer to Create a Project Access Token

GitLab UI path:

```text
Project -> Settings -> Access tokens
```

Recommended settings:

| Setting | Value |
|---|---|
| Name | `ai-code-review-bot` |
| Role | `Maintainer` |
| Scope | `api` |
| Expiration | Follow local policy |

This token will be used as `GITLAB_TOKEN`.

### Step 5: Ask the Project Maintainer to Configure CI/CD Variables

GitLab UI path:

```text
Project -> Settings -> CI/CD -> Variables
```

Required variables:

| Variable | Example | Required |
|---|---|---|
| `GITLAB_TOKEN` | `glpat-...` or project access token | yes |
| `AI_API_KEY` | `sk-...` | yes |
| `OPENAI_BASE_URL` | `http://10.0.0.10:18181/v1` | yes for gateway mode |
| `AI_MODEL` | `gpt-5.5` | recommended |
| `AI_REVIEW_IMAGE` | `10.100.15.9:5000/ai-code-review:compat-cpu` | optional override |

Recommended flags for secrets:

- `Masked`
- `Protected` if your MR flow uses protected refs or protected variables safely

### Step 6: Add the CI Configuration to the Target Repository

Use the reusable GitLab template:

```yaml
include:
  - project: your-group/ai-code-review
    file: templates/gitlab/ai-review.yml

stages:
  - test
  - review

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_REF_NAME == $CI_DEFAULT_BRANCH'
```

If you need to override the review image:

```yaml
variables:
  AI_REVIEW_IMAGE: 10.100.15.9:5000/ai-code-review:compat-cpu
  AI_PROVIDER: openai
  AI_MODEL: gpt-5.5
```

The template used by this repository lives at:

- [`templates/gitlab/ai-review.yml`](templates/gitlab/ai-review.yml)

### Step 7: Understand When Review Triggers

The standard MR flow looks like this:

```mermaid
flowchart TD
    A[Push feature branch only] -->|no MR yet| B[No ai-code-review job]
    C[Create MR] --> D[mr-auto-review runs]
    E[Push more commits to MR branch] --> F[mr-auto-review runs again]
    G[Manual retry in pipeline UI] --> H[mr-manual-review runs]
    I[Direct push to main] --> J[No MR review job by default]
```

Summary:

- feature branch push alone: no MR review
- MR creation: review runs
- push to existing MR branch: review runs again
- direct push to `main`: does not run the MR review job unless you add separate rules

## 8. Verification Procedure

Run the smallest possible end-to-end test.

### Step 1: Create a test branch

```bash
git checkout -b feat/test-ai-review
```

### Step 2: Make a small change and push it

```bash
git add .
git commit -m "test: trigger ai review"
git push -u origin feat/test-ai-review
```

### Step 3: Create a Merge Request in GitLab

Set:

- source branch: `feat/test-ai-review`
- target branch: `main`

### Step 4: Verify pipeline behavior

Check:

```text
Project -> CI/CD -> Pipelines
```

Expected result:

- `mr-auto-review` starts automatically
- `mr-manual-review` appears as a manual job

### Step 5: Verify comment write-back

Check:

```text
Project -> Merge Requests -> open the MR -> Overview
```

Expected result:

- the AI review appears as one or more MR comments/notes

## 9. Troubleshooting

### Problem: No "Create project runner" button

Possible causes:

- you are not a project `Maintainer`
- project runners are disabled by policy

Action:

- ask a project maintainer to create it
- if the button is absent for maintainers too, involve the GitLab admin

### Problem: Runner cannot register

Check:

- wrong GitLab URL
- wrong or expired `glrt-...` token
- runner machine cannot reach GitLab
- self-signed certificate trust issue

### Problem: MR pipeline has no review job

Check:

- there is an actual MR, not just a branch push
- `.gitlab-ci.yml` includes the review template
- MR pipeline rules are enabled

### Problem: Review job starts but fails before contacting AI

Check:

- `GITLAB_TOKEN` is present
- `AI_API_KEY` is present
- `OPENAI_BASE_URL` is present when using a gateway

### Problem: Review job starts but fails during generation

Check:

- runner machine can reach the gateway
- gateway accepts larger `chat/completions` requests, not just tiny probe requests
- the review image really contains the code version you expect

### Problem: Local tests pass, GitLab job still behaves like old code

This usually means the runner is still using an older cached image.

Fix:

- rebuild and replace the image tag used by `AI_REVIEW_IMAGE`
- retry the review job after the image update

## 10. Escalation Rules

Escalate to a project maintainer if you need:

- a project runner created
- CI/CD variables set
- a project access token created
- `.gitlab-ci.yml` merged

Escalate to a GitLab admin only if you hit:

- project runner creation disabled instance-wide
- project access tokens disabled by policy
- TLS certificate trust problems you cannot solve locally
- firewall or reverse-proxy restrictions between runner and GitLab

## 11. Ready-to-Send Request to a Project Maintainer

You can paste this as-is:

```text
I want to enable ai-code-review for this GitLab project using a runner on a LAN machine.

Please help with the project-side setup:

1. Create a Project Runner
   Path: Project -> Settings -> CI/CD -> Runners -> Create project runner
   Then send me the runner authentication token (glrt-...)

2. Create a Project Access Token
   Path: Project -> Settings -> Access tokens
   Recommended:
   - Name: ai-code-review-bot
   - Role: Maintainer
   - Scope: api

3. Configure these CI/CD variables
   Path: Project -> Settings -> CI/CD -> Variables
   - GITLAB_TOKEN
   - AI_API_KEY
   - OPENAI_BASE_URL
   - AI_MODEL
   - AI_REVIEW_IMAGE (only if we use an internal image override)

4. Confirm that Merge Request pipelines are enabled for this project

I will handle the runner machine, runner registration, network checks, and the repository CI changes.
```

## 12. Repository References

- [`docs/gitlab-compose.md`](docs/gitlab-compose.md) for the single-host self-managed reference setup
- [`templates/gitlab/ai-review.yml`](templates/gitlab/ai-review.yml) for the reusable MR review job template
- [`deploy/gitlab/register-runner.sh`](deploy/gitlab/register-runner.sh) for a registration example used in this repository
