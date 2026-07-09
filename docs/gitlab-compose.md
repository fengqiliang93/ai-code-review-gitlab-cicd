# GitLab Compose Deployment Guide

## What this guide covers

- starting `gitlab/gitlab-ce:18.8.11-ce.0`
- starting `gitlab-runner`
- waiting for GitLab readiness and retrieving the initial root password
- creating a runner and registering it with a `RUNNER_AUTHENTICATION_TOKEN`
- configuring `GITLAB_TOKEN`, `AI_API_KEY`, `OPENAI_BASE_URL`, and `AI_MODEL`
- using `mr-auto-review` and `mr-manual-review`
- reusing `templates/gitlab/ai-review.yml` in other GitLab projects

## Start the stack

```bash
cp deploy/gitlab/.env.example deploy/gitlab/.env
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml up -d
```

If you changed the example host or port in `deploy/gitlab/.env`, use those values in the commands below.

Build the local CI image used by `uv` jobs before opening merge requests. This keeps CI on the container's Python 3.12 runtime and avoids downloading standalone Python builds from GitHub:

```bash
docker build -f deploy/gitlab/Dockerfile.python312-uv -t ai-code-review/python312-uv:local .
```

Build and push the review image used by GitLab jobs:

```bash
docker build -f Containerfile.compat -t 10.100.15.9:5000/ai-code-review:compat-cpu .
docker push 10.100.15.9:5000/ai-code-review:compat-cpu
```

If the environment is offline or LAN-only, also mirror the exact helper image that matches the runner version and CPU architecture:

```bash
docker pull registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0
docker tag registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0 \
  10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0
docker push 10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0
```

The helper image version must match the runner version. If your runner is not `v18.8.0`, mirror the matching helper tag instead.

## Wait for GitLab readiness

`/-/health` is only a liveness check. Wait for `/-/readiness` and confirm the web UI loads successfully before moving on.

```bash
curl -f http://192.168.1.10:8929/-/readiness
```

Fetch the initial root password after the UI is reachable:

```bash
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml \
  exec gitlab grep 'Password:' /etc/gitlab/initial_root_password
```

Use that password to sign in as `root` and complete the initial setup in the GitLab UI.

## Create the runner in GitLab

Create a runner in the GitLab UI and copy the runner authentication token that starts with `glrt-`.

- Instance runner: `Admin Area -> CI/CD -> Runners`
- Group runner: `Build -> Runners`
- Project runner: `Settings -> CI/CD -> Runners`

## Register the runner

```bash
export GITLAB_URL=http://192.168.1.10:8929
export RUNNER_AUTHENTICATION_TOKEN=glrt-xxxxxxxxxxxxxxxx
bash deploy/gitlab/register-runner.sh
```

The register script already injects `deploy/gitlab/runner.template.toml` with `--template-config`. That is where `pull_policy = ["if-not-present"]` is defined. GitLab Runner does not provide a dedicated `register` flag for Docker `pull_policy`.

For offline deployments, set this in the runner template or generated `config.toml`:

```toml
helper_image = "10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0"
```

## Configure CI/CD variables

- `GITLAB_TOKEN`
- `AI_API_KEY`
- `OPENAI_BASE_URL`
- `AI_MODEL`

## Reuse the template in another repository

The reusable jobs in `templates/gitlab/ai-review.yml` run in `stage: review`. If the downstream project defines an explicit `stages:` list, it must include `review` or override the imported jobs to use a different stage.

```yaml
include:
  - project: your-group/ai-code-review
    file: templates/gitlab/ai-review.yml

stages:
  - test
  - review
  - deploy

variables:
  AI_REVIEW_IMAGE: 10.100.15.9:5000/ai-code-review:compat-cpu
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
