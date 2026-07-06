# GitLab Compose AI Review Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a single-host GitLab CE + GitLab Runner deployment, wire this repository's AI review into GitLab MR pipelines, and document how other GitLab repositories can reuse the same review template.

**Architecture:** Add a `deploy/gitlab/` deployment bundle for GitLab CE and Runner, add a reusable GitLab CI template under `templates/gitlab/`, and update the repository pipeline plus docs to use an OpenAI-compatible gateway by default. Keep GitLab unmodified and let `ai-code-review --post` remain the only integration point with MR comments.

**Tech Stack:** Docker Compose, GitLab CE 18.8.11, GitLab Runner, GitLab CI YAML, Python 3.12 with `uv`, Markdown docs

---

## File Structure

### New Files

- `deploy/gitlab/docker-compose.yml`
  Single-host GitLab CE and GitLab Runner stack for internal HTTP testing.
- `deploy/gitlab/.env.example`
  Required deployment variables for host paths, ports, and external URL.
- `deploy/gitlab/runner.template.toml`
  Runner template config for Docker executor and Docker socket mounting.
- `deploy/gitlab/register-runner.sh`
  Non-interactive helper that registers the runner with a GitLab runner authentication token.
- `deploy/gitlab/README.md`
  Bootstrap instructions for starting GitLab, creating a runner, registering it, and validating the stack.
- `templates/gitlab/ai-review.yml`
  Reusable GitLab CI template that exposes `mr-auto-review` and `mr-manual-review`.
- `docs/gitlab-compose.md`
  End-to-end operator guide for this repository and for downstream GitLab projects that want to reuse the template.

### Modified Files

- `.gitlab-ci.yml`
  Include the reusable template, remove the old one-off `ai-review` job, and set repository-specific defaults for the locally built image.
- `README.md`
  Add a concise self-hosted GitLab quick start and switch GitLab CI examples from Gemini-only variables to the OpenAI-compatible gateway flow.
- `docs/user-guide.md`
  Link to the dedicated compose deployment guide and update GitLab CI examples to match the new template and variable contract.
- `env.example`
  Add `OPENAI_BASE_URL` and a self-hosted OpenAI-compatible gateway example so docs, CI template, and environment file agree.

### Existing Files to Read Before Editing

- `.gitlab-ci.yml`
- `Containerfile`
- `README.md`
- `docs/user-guide.md`
- `env.example`
- `docs/superpowers/specs/2026-07-06-gitlab-compose-ai-review-design.md`

---

### Task 1: Add the GitLab CE + Runner compose stack

**Files:**
- Create: `deploy/gitlab/docker-compose.yml`
- Create: `deploy/gitlab/.env.example`
- Test: `docker compose --env-file deploy/gitlab/.env.example -f deploy/gitlab/docker-compose.yml config`

- [ ] **Step 1: Write the failing validation command**

```bash
docker compose \
  --env-file deploy/gitlab/.env.example \
  -f deploy/gitlab/docker-compose.yml \
  config
```

Expected: FAIL with `no such file or directory` because `deploy/gitlab/` assets do not exist yet.

- [ ] **Step 2: Run the validation command to verify it fails**

Run:

```bash
docker compose \
  --env-file deploy/gitlab/.env.example \
  -f deploy/gitlab/docker-compose.yml \
  config
```

Expected: FAIL because both files are missing.

- [ ] **Step 3: Write the minimal deployment assets**

Create `deploy/gitlab/.env.example`:

```dotenv
GITLAB_HOST=192.168.1.10
GITLAB_EXTERNAL_URL=http://192.168.1.10:8929
GITLAB_HTTP_PORT=8929
GITLAB_SSH_PORT=2224
GITLAB_HOME=/srv/gitlab
RUNNER_HOME=/srv/gitlab-runner
```

Create `deploy/gitlab/docker-compose.yml`:

```yaml
services:
  gitlab:
    image: gitlab/gitlab-ce:18.8.11-ce.0
    container_name: gitlab
    hostname: ${GITLAB_HOST}
    restart: unless-stopped
    shm_size: "256m"
    environment:
      GITLAB_OMNIBUS_CONFIG: |
        external_url '${GITLAB_EXTERNAL_URL}'
        gitlab_rails['gitlab_shell_ssh_port'] = ${GITLAB_SSH_PORT}
    ports:
      - "${GITLAB_HTTP_PORT}:80"
      - "${GITLAB_SSH_PORT}:22"
    volumes:
      - "${GITLAB_HOME}/config:/etc/gitlab"
      - "${GITLAB_HOME}/logs:/var/log/gitlab"
      - "${GITLAB_HOME}/data:/var/opt/gitlab"
    networks:
      - gitlab-stack

  gitlab-runner:
    image: gitlab/gitlab-runner:alpine
    container_name: gitlab-runner
    restart: unless-stopped
    depends_on:
      - gitlab
    volumes:
      - "${RUNNER_HOME}/config:/etc/gitlab-runner"
      - "./runner.template.toml:/etc/gitlab-runner/runner.template.toml:ro"
      - "/var/run/docker.sock:/var/run/docker.sock"
    networks:
      - gitlab-stack

networks:
  gitlab-stack:
    name: gitlab-stack
```

- [ ] **Step 4: Run the compose validation command to verify it passes**

Run:

```bash
docker compose \
  --env-file deploy/gitlab/.env.example \
  -f deploy/gitlab/docker-compose.yml \
  config >/tmp/gitlab-compose.rendered.yml

rg -n "gitlab-ce:18.8.11-ce.0|gitlab-runner:alpine|gitlab-stack" \
  /tmp/gitlab-compose.rendered.yml
```

Expected: PASS. `docker compose config` exits `0`, and `rg` prints the GitLab image, runner image, and network name.

- [ ] **Step 5: Commit**

```bash
git add deploy/gitlab/docker-compose.yml deploy/gitlab/.env.example
git commit -m "feat: add GitLab compose deployment stack"
```

### Task 2: Add runner registration assets and deployment bootstrap docs

**Files:**
- Create: `deploy/gitlab/runner.template.toml`
- Create: `deploy/gitlab/register-runner.sh`
- Create: `deploy/gitlab/README.md`
- Modify: `deploy/gitlab/docker-compose.yml`
- Test: `bash -n deploy/gitlab/register-runner.sh`

- [ ] **Step 1: Write the failing validation commands**

```bash
bash -n deploy/gitlab/register-runner.sh
rg -n "RUNNER_AUTHENTICATION_TOKEN|glrt-|docker compose up -d" \
  deploy/gitlab/README.md
```

Expected: FAIL because the helper script and bootstrap README do not exist yet.

- [ ] **Step 2: Run the validation commands to verify they fail**

Run:

```bash
bash -n deploy/gitlab/register-runner.sh
```

Expected: FAIL with `No such file or directory`.

- [ ] **Step 3: Write the runner config, registration helper, and deployment README**

Create `deploy/gitlab/runner.template.toml`:

```toml
[[runners]]
  name = "gitlab-compose-runner"
  executor = "docker"
  environment = ["FF_NETWORK_PER_BUILD=1"]

  [runners.docker]
    image = "registry.access.redhat.com/ubi10/ubi-minimal:latest"
    privileged = false
    disable_cache = false
    volumes = ["/cache", "/var/run/docker.sock:/var/run/docker.sock"]
    network_mode = "gitlab-stack"
```

Create `deploy/gitlab/register-runner.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

STACK_FILE="${STACK_FILE:-deploy/gitlab/docker-compose.yml}"
ENV_FILE="${ENV_FILE:-deploy/gitlab/.env}"
RUNNER_TEMPLATE="${RUNNER_TEMPLATE:-/etc/gitlab-runner/runner.template.toml}"

: "${GITLAB_URL:?Set GITLAB_URL to http://<internal-ip>:<port>}"
: "${RUNNER_AUTHENTICATION_TOKEN:?Set RUNNER_AUTHENTICATION_TOKEN to the glrt- token created in GitLab}"

docker compose --env-file "${ENV_FILE}" -f "${STACK_FILE}" exec -T gitlab-runner \
  gitlab-runner register \
  --non-interactive \
  --url "${GITLAB_URL}" \
  --token "${RUNNER_AUTHENTICATION_TOKEN}" \
  --template-config "${RUNNER_TEMPLATE}"
```

Create `deploy/gitlab/README.md`:

````markdown
# GitLab Compose Deployment

## Bootstrap

1. Copy `deploy/gitlab/.env.example` to `deploy/gitlab/.env` and replace the IP, ports, and host paths.
2. Start the stack:

```bash
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml up -d
```

3. Wait for GitLab to become healthy, then fetch the initial root password:

```bash
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml \
  exec gitlab grep 'Password:' /etc/gitlab/initial_root_password
```

## Create the runner in GitLab

1. Open `Admin Area -> CI/CD -> Runners`.
2. Create a new project or instance runner.
3. Copy the runner authentication token starting with `glrt-`.

## Register the runner

```bash
export GITLAB_URL=http://192.168.1.10:8929
export RUNNER_AUTHENTICATION_TOKEN=glrt-xxxxxxxxxxxxxxxx
bash deploy/gitlab/register-runner.sh
```

## Verify

```bash
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml ps
```
````

Update `deploy/gitlab/docker-compose.yml` to add a working directory for the mounted helper assets:

```yaml
  gitlab-runner:
    image: gitlab/gitlab-runner:alpine
    container_name: gitlab-runner
    restart: unless-stopped
    depends_on:
      - gitlab
    working_dir: /etc/gitlab-runner
    volumes:
      - "${RUNNER_HOME}/config:/etc/gitlab-runner"
      - "./runner.template.toml:/etc/gitlab-runner/runner.template.toml:ro"
      - "/var/run/docker.sock:/var/run/docker.sock"
```

- [ ] **Step 4: Run validation to verify the runner bootstrap assets pass**

Run:

```bash
bash -n deploy/gitlab/register-runner.sh
docker compose \
  --env-file deploy/gitlab/.env.example \
  -f deploy/gitlab/docker-compose.yml \
  config >/tmp/gitlab-compose.rendered.yml
rg -n "working_dir: /etc/gitlab-runner|runner.template.toml|glrt-" \
  deploy/gitlab/README.md /tmp/gitlab-compose.rendered.yml
```

Expected: PASS. `bash -n` exits `0`, compose config still renders, and `rg` finds the runner token instructions and mounted template.

- [ ] **Step 5: Commit**

```bash
git add deploy/gitlab/docker-compose.yml \
  deploy/gitlab/runner.template.toml \
  deploy/gitlab/register-runner.sh \
  deploy/gitlab/README.md
git commit -m "feat: add GitLab runner bootstrap assets"
```

### Task 3: Extract a reusable GitLab AI review template and wire this repository to it

**Files:**
- Create: `templates/gitlab/ai-review.yml`
- Modify: `.gitlab-ci.yml`
- Test: `uv run python - <<'PY'`

- [ ] **Step 1: Write the failing CI template validation**

```bash
uv run python - <<'PY'
from pathlib import Path
import yaml

template = yaml.safe_load(Path("templates/gitlab/ai-review.yml").read_text())
root = Path(".gitlab-ci.yml").read_text()

assert "mr-auto-review" in template
assert "mr-manual-review" in template
assert "include:" in root
PY
```

Expected: FAIL because `templates/gitlab/ai-review.yml` does not exist and the root pipeline does not include it yet.

- [ ] **Step 2: Run the validation to verify it fails**

Run:

```bash
uv run python - <<'PY'
from pathlib import Path
Path("templates/gitlab/ai-review.yml").read_text()
PY
```

Expected: FAIL with `FileNotFoundError`.

- [ ] **Step 3: Write the reusable template and update the repository pipeline**

Create `templates/gitlab/ai-review.yml`:

```yaml
.ai-review-base:
  stage: review
  image: $AI_REVIEW_IMAGE
  allow_failure: true
  before_script:
    - test -n "$GITLAB_TOKEN"
    - test -n "$AI_API_KEY"
    - test -n "$OPENAI_BASE_URL"
  script:
    - ai-code-review --post
  variables:
    AI_REVIEW_IMAGE: registry.gitlab.com/redhat/edge/ci-cd/ai-code-review:latest
    AI_PROVIDER: openai
    AI_MODEL: gpt-5-mini

mr-auto-review:
  extends: .ai-review-base
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

mr-manual-review:
  extends: .ai-review-base
  when: manual
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Update `.gitlab-ci.yml`:

```yaml
include:
  - local: templates/gitlab/ai-review.yml

stages:
  - static-analysis
  - build
  - review
  - deploy

variables:
  AI_REVIEW_IMAGE: "${CI_REGISTRY_IMAGE}:${CI_COMMIT_REF_SLUG}"

.static-analysis-base:
  stage: static-analysis
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: always
      changes:
        - src/**/*.py
        - tests/**/*.py
        - pyproject.toml
        - .gitlab-ci.yml
        - templates/gitlab/*.yml
        - deploy/gitlab/*
        - env.example
```

Remove the old one-off review job:

```yaml
# Delete this block entirely:
ai-review:
  stage: review
  image: "${CI_REGISTRY_IMAGE}:${CI_COMMIT_REF_SLUG}"
  allow_failure: true
  script:
    - ai-code-review --post
  variables:
    AI_API_KEY: $GEMINI_API_KEY
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

- [ ] **Step 4: Run the template validation to verify it passes**

Run:

```bash
uv run python - <<'PY'
from pathlib import Path
import yaml

template = yaml.safe_load(Path("templates/gitlab/ai-review.yml").read_text())
root = Path(".gitlab-ci.yml").read_text()

assert "mr-auto-review" in template
assert "mr-manual-review" in template
assert template[".ai-review-base"]["variables"]["AI_PROVIDER"] == "openai"
assert "include:" in root
assert "templates/gitlab/ai-review.yml" in root
assert "\nai-review:\n" not in root
PY
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add templates/gitlab/ai-review.yml .gitlab-ci.yml
git commit -m "feat: add reusable GitLab AI review template"
```

### Task 4: Align environment examples and README quick start with the OpenAI-compatible GitLab flow

**Files:**
- Modify: `env.example`
- Modify: `README.md`
- Test: `rg -n "OPENAI_BASE_URL|deploy/gitlab|mr-manual-review|AI_PROVIDER: openai" env.example README.md`

- [ ] **Step 1: Write the failing docs validation**

```bash
rg -n "OPENAI_BASE_URL|deploy/gitlab|mr-manual-review|AI_PROVIDER: openai" \
  env.example README.md
```

Expected: FAIL because `env.example` does not document `OPENAI_BASE_URL`, and `README.md` still shows Gemini-only GitLab CI examples.

- [ ] **Step 2: Run the docs validation to verify it fails**

Run:

```bash
rg -n "OPENAI_BASE_URL" env.example README.md
```

Expected: FAIL with exit code `1`.

- [ ] **Step 3: Update the environment example and README**

Add this block to `env.example` under the OpenAI section:

```dotenv
# OpenAI-compatible API base URL override
# Example for an internal gateway: http://10.0.0.20:8000/v1
# Leave empty to use the default OpenAI API endpoint
OPENAI_BASE_URL=
```

Replace the GitLab CI section in `README.md` with a template-based example:

```yaml
include:
  - local: templates/gitlab/ai-review.yml

variables:
  AI_REVIEW_IMAGE: registry.gitlab.com/redhat/edge/ci-cd/ai-code-review:latest
  AI_PROVIDER: openai
  AI_MODEL: gpt-5-mini
```

Add this README quick-start section:

```markdown
### Self-Hosted GitLab (Docker Compose)

This repository includes a single-host GitLab CE and GitLab Runner deployment in `deploy/gitlab/`.

1. Copy `deploy/gitlab/.env.example` to `deploy/gitlab/.env`
2. Start GitLab and Runner with `docker compose`
3. Register a runner with a `glrt-...` authentication token
4. Set `GITLAB_TOKEN`, `AI_API_KEY`, and `OPENAI_BASE_URL` in GitLab CI/CD variables
5. Reuse `templates/gitlab/ai-review.yml` in MR pipelines

For the full setup and downstream-project instructions, see `docs/gitlab-compose.md`.
```

Add this manual-job note near the GitLab CI example:

```markdown
The reusable template creates both `mr-auto-review` and `mr-manual-review`, so teams can keep automatic MR reviews while still supporting one-click reruns from the GitLab UI.
```

- [ ] **Step 4: Run the docs validation to verify it passes**

Run:

```bash
rg -n "OPENAI_BASE_URL|deploy/gitlab|mr-manual-review|AI_PROVIDER: openai" \
  env.example README.md
```

Expected: PASS. `rg` finds the new environment variable, compose deployment mention, manual review job note, and OpenAI provider example.

- [ ] **Step 5: Commit**

```bash
git add env.example README.md
git commit -m "docs: update GitLab quick start for self-hosted OpenAI flow"
```

### Task 5: Add the full operator guide and link the user guide to it

**Files:**
- Create: `docs/gitlab-compose.md`
- Modify: `docs/user-guide.md`
- Test: `uv run python - <<'PY'`

- [ ] **Step 1: Write the failing documentation-link validation**

```bash
uv run python - <<'PY'
from pathlib import Path

compose_guide = Path("docs/gitlab-compose.md").read_text()
user_guide = Path("docs/user-guide.md").read_text()

required = [
    "RUNNER_AUTHENTICATION_TOKEN",
    "mr-auto-review",
    "mr-manual-review",
    "OPENAI_BASE_URL",
    "deploy/gitlab/docker-compose.yml",
]

for item in required:
    assert item in compose_guide, item

assert "docs/gitlab-compose.md" in user_guide
PY
```

Expected: FAIL because `docs/gitlab-compose.md` does not exist and `docs/user-guide.md` does not link to it.

- [ ] **Step 2: Run the validation to verify it fails**

Run:

```bash
uv run python - <<'PY'
from pathlib import Path
Path("docs/gitlab-compose.md").read_text()
PY
```

Expected: FAIL with `FileNotFoundError`.

- [ ] **Step 3: Write the operator guide and update the user guide**

Create `docs/gitlab-compose.md`:

````markdown
# GitLab Compose Deployment Guide

## What this guide covers

- starting `gitlab/gitlab-ce:18.8.11-ce.0`
- starting `gitlab-runner`
- registering the runner with a `RUNNER_AUTHENTICATION_TOKEN`
- configuring `GITLAB_TOKEN`, `AI_API_KEY`, `OPENAI_BASE_URL`, and `AI_MODEL`
- using `mr-auto-review` and `mr-manual-review`
- reusing `templates/gitlab/ai-review.yml` in other GitLab projects

## Start the stack

```bash
cp deploy/gitlab/.env.example deploy/gitlab/.env
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml up -d
```

## Register the runner

```bash
export GITLAB_URL=http://192.168.1.10:8929
export RUNNER_AUTHENTICATION_TOKEN=glrt-xxxxxxxxxxxxxxxx
bash deploy/gitlab/register-runner.sh
```

## Configure CI/CD variables

- `GITLAB_TOKEN`
- `AI_API_KEY`
- `OPENAI_BASE_URL`
- `AI_MODEL`

## Reuse the template in another repository

```yaml
include:
  - project: your-group/ai-code-review
    file: templates/gitlab/ai-review.yml

variables:
  AI_REVIEW_IMAGE: registry.gitlab.com/redhat/edge/ci-cd/ai-code-review:latest
  AI_PROVIDER: openai
  AI_MODEL: gpt-5-mini
```

## Verify

1. Open GitLab over HTTP.
2. Confirm the runner is online.
3. Open a merge request.
4. Confirm `mr-auto-review` runs.
5. Manually trigger `mr-manual-review`.
6. Confirm the MR receives AI feedback.
````

Update `docs/user-guide.md` by adding a dedicated note in the GitLab CI section:

```markdown
For self-hosted GitLab CE plus Runner deployment on a single host, see [GitLab Compose Deployment Guide](gitlab-compose.md). That guide covers `deploy/gitlab/docker-compose.yml`, runner registration with `RUNNER_AUTHENTICATION_TOKEN`, OpenAI-compatible gateway variables, and how to reuse `templates/gitlab/ai-review.yml` in other repositories.
```

Also update the GitLab CI variable examples in `docs/user-guide.md` from:

```yaml
variables:
  AI_API_KEY: $GEMINI_API_KEY
```

to:

```yaml
variables:
  AI_PROVIDER: openai
  AI_MODEL: gpt-5-mini
```

and add prose immediately below explaining that `AI_API_KEY`, `OPENAI_BASE_URL`, and `GITLAB_TOKEN` should be configured in GitLab CI/CD variables.

- [ ] **Step 4: Run the documentation-link validation to verify it passes**

Run:

```bash
uv run python - <<'PY'
from pathlib import Path

compose_guide = Path("docs/gitlab-compose.md").read_text()
user_guide = Path("docs/user-guide.md").read_text()

required = [
    "RUNNER_AUTHENTICATION_TOKEN",
    "mr-auto-review",
    "mr-manual-review",
    "OPENAI_BASE_URL",
    "deploy/gitlab/docker-compose.yml",
]

for item in required:
    assert item in compose_guide, item

assert "GitLab Compose Deployment Guide" in user_guide
assert "OPENAI_BASE_URL" in user_guide
PY
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add docs/gitlab-compose.md docs/user-guide.md
git commit -m "docs: add self-hosted GitLab deployment guide"
```

### Task 6: Run the final verification sweep for stack assets, template wiring, and docs consistency

**Files:**
- Modify: none unless a verification failure requires a targeted fix
- Test: `docker compose`, `uv run python`, `rg`

- [ ] **Step 1: Write the final verification commands**

```bash
docker compose \
  --env-file deploy/gitlab/.env.example \
  -f deploy/gitlab/docker-compose.yml \
  config >/tmp/gitlab-compose.rendered.yml

uv run python - <<'PY'
from pathlib import Path
import yaml

template = yaml.safe_load(Path("templates/gitlab/ai-review.yml").read_text())
root = Path(".gitlab-ci.yml").read_text()

assert "mr-auto-review" in template
assert "mr-manual-review" in template
assert template[".ai-review-base"]["variables"]["AI_PROVIDER"] == "openai"
assert "templates/gitlab/ai-review.yml" in root
assert "\nai-review:\n" not in root
PY

rg -n "OPENAI_BASE_URL|RUNNER_AUTHENTICATION_TOKEN|mr-manual-review|deploy/gitlab" \
  README.md docs/user-guide.md docs/gitlab-compose.md env.example deploy/gitlab/README.md
```

Expected: PASS after all implementation tasks are complete.

- [ ] **Step 2: Run the verification sweep**

Run exactly:

```bash
docker compose \
  --env-file deploy/gitlab/.env.example \
  -f deploy/gitlab/docker-compose.yml \
  config >/tmp/gitlab-compose.rendered.yml

bash -n deploy/gitlab/register-runner.sh

uv run python - <<'PY'
from pathlib import Path
import yaml

template = yaml.safe_load(Path("templates/gitlab/ai-review.yml").read_text())
root = Path(".gitlab-ci.yml").read_text()
compose_guide = Path("docs/gitlab-compose.md").read_text()

assert "mr-auto-review" in template
assert "mr-manual-review" in template
assert template[".ai-review-base"]["variables"]["AI_PROVIDER"] == "openai"
assert "templates/gitlab/ai-review.yml" in root
assert "\nai-review:\n" not in root
assert "RUNNER_AUTHENTICATION_TOKEN" in compose_guide
assert "OPENAI_BASE_URL" in compose_guide
PY

rg -n "OPENAI_BASE_URL|RUNNER_AUTHENTICATION_TOKEN|mr-manual-review|deploy/gitlab" \
  README.md docs/user-guide.md docs/gitlab-compose.md env.example deploy/gitlab/README.md
```

Expected: PASS. All commands exit `0`.

- [ ] **Step 3: Fix any failures with the smallest possible edit**

If the failure is a missing string or stale example, update only the affected file. Use this decision table:

```text
compose config fails        -> fix deploy/gitlab/docker-compose.yml or deploy/gitlab/.env.example
bash -n fails               -> fix deploy/gitlab/register-runner.sh
template assertion fails    -> fix templates/gitlab/ai-review.yml or .gitlab-ci.yml
missing docs string         -> fix README.md, docs/user-guide.md, docs/gitlab-compose.md, or env.example
```

Example targeted rerun after a docs fix:

```bash
uv run python - <<'PY'
from pathlib import Path
assert "OPENAI_BASE_URL" in Path("docs/gitlab-compose.md").read_text()
PY
```

- [ ] **Step 4: Re-run the verification sweep until it passes**

Run:

```bash
docker compose \
  --env-file deploy/gitlab/.env.example \
  -f deploy/gitlab/docker-compose.yml \
  config >/tmp/gitlab-compose.rendered.yml

bash -n deploy/gitlab/register-runner.sh

uv run python - <<'PY'
from pathlib import Path
import yaml

template = yaml.safe_load(Path("templates/gitlab/ai-review.yml").read_text())
root = Path(".gitlab-ci.yml").read_text()
compose_guide = Path("docs/gitlab-compose.md").read_text()

assert "mr-auto-review" in template
assert "mr-manual-review" in template
assert template[".ai-review-base"]["variables"]["AI_PROVIDER"] == "openai"
assert "templates/gitlab/ai-review.yml" in root
assert "\nai-review:\n" not in root
assert "RUNNER_AUTHENTICATION_TOKEN" in compose_guide
assert "OPENAI_BASE_URL" in compose_guide
PY

rg -n "OPENAI_BASE_URL|RUNNER_AUTHENTICATION_TOKEN|mr-manual-review|deploy/gitlab" \
  README.md docs/user-guide.md docs/gitlab-compose.md env.example deploy/gitlab/README.md
```

Expected: PASS with all exit codes `0`.

- [ ] **Step 5: Commit**

```bash
git add deploy/gitlab \
  templates/gitlab/ai-review.yml \
  .gitlab-ci.yml \
  README.md \
  docs/user-guide.md \
  docs/gitlab-compose.md \
  env.example
git commit -m "feat: integrate AI review into self-hosted GitLab workflows"
```

---

## Spec Coverage Check

- Single-host GitLab CE + Runner compose deployment: Task 1 and Task 2
- MR auto-review and manual rerun job: Task 3
- Reusable template for other GitLab repositories: Task 3 and Task 5
- Internal OpenAI-compatible gateway defaults: Task 3, Task 4, and Task 5
- Deployment docs, verification, and troubleshooting path: Task 2, Task 5, and Task 6

## Placeholder Scan

- No `TBD`, `TODO`, or "implement later" placeholders remain.
- Every task names exact files and exact validation commands.
- Each code-changing step includes concrete YAML, TOML, Bash, dotenv, or Markdown content.

## Type and Naming Consistency

- Template job names are consistently `mr-auto-review` and `mr-manual-review`.
- Deployment variables consistently use `GITLAB_EXTERNAL_URL`, `GITLAB_HTTP_PORT`, `GITLAB_SSH_PORT`, `GITLAB_URL`, and `RUNNER_AUTHENTICATION_TOKEN`.
- AI gateway variables consistently use `AI_PROVIDER`, `AI_MODEL`, `AI_API_KEY`, and `OPENAI_BASE_URL`.
