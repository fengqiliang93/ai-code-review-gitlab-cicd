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
