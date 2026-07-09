# GitLab Compose Deployment

This file is the quick reference next to the deployment assets. The canonical operator guide lives in `docs/gitlab-compose.md`.

## Bootstrap

1. Copy `deploy/gitlab/.env.example` to `deploy/gitlab/.env` and replace the IP, ports, and host paths.
   If you changed the example host or port, substitute the values from deploy/gitlab/.env in the commands below.
2. Start the stack:

```bash
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml up -d
```

3. Build the local CI image used by `uv` jobs. This avoids `uv` downloading a newer Python from GitHub during CI:

```bash
docker build -f deploy/gitlab/Dockerfile.python312-uv -t ai-code-review/python312-uv:local .
```

4. If the runner machine cannot access the public internet, mirror the helper image that matches the runner version and architecture:

```bash
docker pull registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0
docker tag registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0 \
  10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0
docker push 10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0
```

The helper image version must match the GitLab Runner version exactly.

5. Wait for GitLab readiness before proceeding. `/-/health` is only a lightweight liveness check.

```bash
curl -f http://192.168.1.10:8929/-/readiness
```

6. Wait until the GitLab web UI loads successfully in your browser, then fetch the initial root password:

```bash
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml \
  exec gitlab grep 'Password:' /etc/gitlab/initial_root_password
```

## Create the runner in GitLab

1. If you are a GitLab admin creating an instance runner, open `Admin Area -> CI/CD -> Runners`.
2. If you are creating a group runner, open `Build -> Runners` in that group.
3. If you are creating a project runner, open `Settings -> CI/CD -> Runners` in that project.
4. Copy the runner authentication token starting with `glrt-`.

## Register the runner

`RUNNER_TEMPLATE` is a path inside the `gitlab-runner` container because registration runs through `docker compose exec`.

```bash
export GITLAB_URL=http://192.168.1.10:8929
export RUNNER_AUTHENTICATION_TOKEN=glrt-xxxxxxxxxxxxxxxx
bash deploy/gitlab/register-runner.sh
```

`register-runner.sh` already passes `runner.template.toml` through `--template-config`. That is how `pull_policy = ["if-not-present"]` is applied. GitLab Runner does not expose a standalone `register` flag for Docker `pull_policy`.

For offline deployments, also set `helper_image` in the runner template or generated `config.toml`, for example:

```toml
helper_image = "10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0"
```

## Verify

```bash
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml ps
```

```bash
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml \
  exec gitlab-runner gitlab-runner list
```

Confirm the runner also appears as `Online` or `Available` in the GitLab runners UI after registration.
