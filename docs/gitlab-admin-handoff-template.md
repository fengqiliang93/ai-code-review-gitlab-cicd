# GitLab ai-code-review Handoff Template

Use this document as a copy-paste template when you need help from a project maintainer or GitLab administrator to enable `ai-code-review` for a project.

---

## Request Summary

I want to enable `ai-code-review` for the following GitLab project:

- GitLab base URL: `________________`
- Project path: `________________`
- Default branch: `________________`
- Runner machine IP/hostname: `________________`
- AI gateway base URL: `________________`
- AI model: `________________`

The runner will be deployed on a machine in the same LAN as GitLab. I will manage the runner host and connectivity checks. I need help with the GitLab-side configuration.

---

## What I Need From the Project Maintainer

### 1. Create a Project Runner

GitLab UI path:

```text
Project -> Settings -> CI/CD -> Runners -> Create project runner
```

Please send me:

- the runner authentication token (`glrt-...`)

Recommended runner details:

- Description: `lan-ai-review-runner`
- Executor: `docker`

### 2. Create a Project Access Token

GitLab UI path:

```text
Project -> Settings -> Access tokens
```

Recommended settings:

| Setting | Recommended value |
|---|---|
| Name | `ai-code-review-bot` |
| Role | `Maintainer` |
| Scope | `api` |
| Expiration | according to project policy |

Please send me the token value securely so it can be configured as `GITLAB_TOKEN`.

### 3. Configure CI/CD Variables

GitLab UI path:

```text
Project -> Settings -> CI/CD -> Variables
```

Please create these variables:

| Variable | Value | Notes |
|---|---|---|
| `GITLAB_TOKEN` | project access token | masked, protected if appropriate |
| `AI_API_KEY` | `________________` | masked |
| `OPENAI_BASE_URL` | `________________` | required for gateway mode |
| `AI_MODEL` | `________________` | recommended |
| `AI_REVIEW_IMAGE` | `10.100.15.9:5000/ai-code-review:compat-cpu` | use this default unless a different registry is required |

If the runner machine is offline or LAN-only, please also confirm:

- the matching GitLab Runner helper image has been mirrored
- runner registration uses template-injected `pull_policy = ["if-not-present"]`

### 4. Confirm MR Pipeline Support

Please confirm:

- Merge Request pipelines are enabled
- project CI is allowed to run MR jobs

---

## What I Will Do

I will handle these tasks:

1. Prepare the LAN runner machine
2. Install Docker and `gitlab-runner`
3. Register the runner using the `glrt-...` token
4. Verify runner-to-GitLab and runner-to-gateway connectivity
5. Update the project `.gitlab-ci.yml` to include the review job template
6. Run the first end-to-end Merge Request test

---

## What I Need Only If Project-Level Setup Is Restricted

Please involve a GitLab administrator only if one of these is blocked:

- project runners are disabled
- project access tokens are disabled
- the runner machine cannot reach GitLab because of network or reverse-proxy policy
- a private CA or custom TLS trust chain must be installed for runner access

---

## Validation Checklist

After the setup is complete, success means:

- the project runner shows `online`
- an MR pipeline starts on MR creation or update
- `mr-auto-review` runs automatically
- `mr-manual-review` is available for manual retry
- AI review comments are posted back to the Merge Request

---

## Optional Notes for the Maintainer

- This setup does not require GitLab instance admin access if project runners and project access tokens are allowed.
- The preferred runner scope is `Project Runner`, not `Instance Runner`.
- The preferred trigger mode is `merge_request_event`, not direct pushes to `main`.

---

## References

- GitLab runner scope docs: <https://docs.gitlab.com/ci/runners/runners_scope/>
- GitLab runner registration docs: <https://docs.gitlab.com/runner/register/>
- GitLab project access token docs: <https://docs.gitlab.com/user/project/settings/project_access_tokens/>
