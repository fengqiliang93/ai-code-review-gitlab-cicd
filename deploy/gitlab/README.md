# GitLab Compose Deployment

## Bootstrap

1. Copy `deploy/gitlab/.env.example` to `deploy/gitlab/.env` and replace the IP, ports, and host paths.
2. Start the stack:

```bash
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml up -d
```

3. Wait for GitLab to report healthy:

```bash
curl -f http://192.168.1.10:8929/-/health
```

4. Fetch the initial root password:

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

```bash
docker compose --env-file deploy/gitlab/.env -f deploy/gitlab/docker-compose.yml \
  exec gitlab-runner gitlab-runner list
```
