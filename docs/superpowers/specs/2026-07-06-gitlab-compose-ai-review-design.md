# GitLab Compose Deployment and AI Review Integration Design

Date: 2026-07-06
Status: Approved in conversation, pending user review of this written spec

## 1. Scope

This design covers a first-phase deployment and integration path for running:

- `gitlab/gitlab-ce:18.8.11-ce.0`
- `gitlab-runner`
- the existing `ai-code-review` project as a GitLab CI job

The target environment is a single host using `docker compose`, accessed over
`http://<internal-ip>:<port>` for local or internal-network testing.

The integration goal is to make AI code review appear inside GitLab merge
request workflows without modifying GitLab CE source code.

## 2. Goals

- Deploy GitLab CE on a single host with persistent storage.
- Deploy a GitLab Runner on the same host and register it to the GitLab
  instance.
- Trigger AI code review automatically for merge request pipelines.
- Provide a manual GitLab job to rerun AI review on demand.
- Provide a reusable GitLab CI template that other repositories can adopt with
  minimal changes.
- Reuse the current repository's existing GitLab MR review capabilities.
- Support an internal OpenAI-compatible gateway using the existing OpenAI
  provider and configurable `openai_base_url`.

## 3. Non-Goals

- No GitLab CE source-code modification.
- No GitLab plugin or embedded server-side GitLab extension.
- No HTTPS, reverse proxy, or public-domain setup in phase 1.
- No webhook-driven external review service in phase 1.
- No inline per-line GitLab review comments in phase 1.
- No requirement that AI review success blocks merges.

## 4. Existing Capability Baseline

The current `ai-code-review` project already provides the required integration
primitives:

- automatic platform detection for GitLab CI via `CI_PROJECT_PATH`,
  `CI_MERGE_REQUEST_IID`, and `CI_SERVER_URL`
- GitLab MR diff fetching
- GitLab discussion/comment context fetching
- posting AI review results back to GitLab merge requests
- configurable OpenAI-compatible API endpoint via `openai_base_url`

Because those capabilities already exist, the integration should be implemented
as external CI orchestration rather than a change to GitLab CE itself.

## 5. Recommended Architecture

### 5.1 High-Level Topology

Four logical roles participate in the solution:

1. `gitlab`
   Hosts repositories, merge requests, pipeline definitions, variables, and the
   web UI.
2. `gitlab-runner`
   Executes `.gitlab-ci.yml` jobs and provides the runtime for AI review.
3. `ai-code-review` job container
   Runs on demand inside CI and executes `ai-code-review --post`.
4. Internal OpenAI-compatible gateway
   Receives model requests from the CI job via `OPENAI_BASE_URL` and
   authentication variables.

### 5.2 Deployment Boundary

The design keeps GitLab CE and AI review loosely coupled:

- GitLab CE remains an unmodified off-the-shelf container.
- GitLab Runner is registered through GitLab's standard runner workflow.
- `ai-code-review` remains an external automation tool invoked by CI.
- AI review results are returned through the GitLab API as MR comments or
  discussion notes.

This minimizes maintenance risk and keeps future upgrades of GitLab CE and
`ai-code-review` independent.

## 6. Deployment Design

### 6.1 Compose Services

Phase 1 deployment should use a `docker compose` stack with at least:

- `gitlab`
- `gitlab-runner`

Optional future services such as reverse proxies, object storage, or monitoring
are intentionally excluded from the first phase.

### 6.2 GitLab Service Requirements

The GitLab service must provide:

- a fixed host port mapping for HTTP access
- persistent volumes for configuration, logs, and application data
- an `external_url` matching `http://<internal-ip>:<port>`

Example direction:

- browser access from user machines goes to `http://<internal-ip>:<port>`
- container-to-container traffic remains on the compose network

### 6.3 Runner Service Requirements

The Runner service must:

- run on the same host as GitLab in phase 1
- be registered to the GitLab instance created by this stack
- remain online across host restarts
- be able to run the AI review job image

The first implementation should optimize for simplicity rather than isolation.
If Docker executor setup proves cumbersome in the target environment, the
initial runner configuration may use a shell executor as long as the
documentation is explicit about host prerequisites. The preferred target
remains a container-based execution path because it matches the project's
existing image-based usage model.

## 7. GitLab CI Integration Design

### 7.1 Job Model

The integration will define two executable jobs plus one reusable template
artifact:

1. `mr-auto-review`
   Automatically runs on merge request pipelines and posts AI review output to
   the current MR.
2. `mr-manual-review`
   Uses the same execution logic but must be triggered manually from the GitLab
   UI.
3. `ai-review` template
   A reusable CI definition stored in this repository for adoption by other
   GitLab projects.

### 7.2 Automatic Review Trigger

`mr-auto-review` should run only when:

- the pipeline source is `merge_request_event`

It should not run for ordinary branch pushes, tags, or scheduled pipelines in
phase 1. This prevents unnecessary model usage and keeps the signal tied to MR
review workflows.

### 7.3 Manual Review Trigger

`mr-manual-review` exists for these cases:

- the automatic review failed because of transient infrastructure issues
- the user changed AI-related variables and wants a rerun
- the team wants an explicit user-controlled rerun after significant MR updates

The manual job must share the same variable contract and command path as the
automatic job. The only difference is the trigger mode.

### 7.4 Execution Command

The CI job execution path is intentionally simple:

- use the `ai-code-review` container image
- run `ai-code-review --post`

The existing CLI already reads GitLab CI environment variables and resolves the
target project, MR number, and server URL automatically.

### 7.5 Template Reuse Strategy

Phase 1 should store the reusable GitLab CI template in this repository so it
can be:

- copied directly into another repository
- referenced later through GitLab `include` after the template is promoted into
  a shared CI templates repository

The template must not depend on hidden local state. A consuming project should
only need to provide the documented CI variables and choose whether to use the
automatic job, manual job, or both.

## 8. Data Flow

### 8.1 Automatic MR Review Flow

1. A developer pushes changes and opens or updates a merge request.
2. GitLab creates a merge request pipeline.
3. GitLab Runner picks up the AI review job.
4. The job container starts and executes `ai-code-review --post`.
5. `ai-code-review` reads GitLab CI variables such as `CI_PROJECT_PATH`,
   `CI_MERGE_REQUEST_IID`, and `CI_SERVER_URL`.
6. `ai-code-review` calls the GitLab API to fetch MR metadata, diffs, and
   review context.
7. `ai-code-review` calls the internal OpenAI-compatible gateway using the
   configured OpenAI provider settings.
8. `ai-code-review` renders the review and posts the result back to the merge
   request using the GitLab API.
9. The MR page shows the AI review as a discussion note or comment thread.

### 8.2 Manual Rerun Flow

1. A user opens the MR pipeline view in GitLab.
2. The user manually starts `mr-manual-review`.
3. The same runtime path as the automatic review executes.
4. A fresh AI review result is posted back to the MR.

## 9. Configuration Design

### 9.1 Configuration Layers

The design uses three configuration layers:

1. GitLab deployment configuration
2. Runner registration and execution configuration
3. Per-project or per-group CI/CD variables

Each layer has a distinct responsibility and should be documented separately.

### 9.2 Required GitLab CI Variables

The reusable template should expect these variables:

- `GITLAB_TOKEN`
- `AI_PROVIDER=openai`
- `AI_API_KEY`
- `OPENAI_BASE_URL`
- `AI_MODEL`

Optional variables may be supported later, but the first implementation should
document a minimal required set that is sufficient to run against the internal
OpenAI-compatible gateway.

### 9.3 Variable Ownership

- `GITLAB_TOKEN` should be stored as a GitLab CI/CD variable, ideally at the
  project or group level depending on reuse scope.
- `AI_API_KEY` and `OPENAI_BASE_URL` should also be CI/CD variables, not
  committed to the repository.
- Shared AI gateway settings should prefer group-level variables if multiple
  repositories are expected to reuse the template.

### 9.4 Token Scope Principle

The design requires minimum necessary permissions:

- the GitLab token must be able to read MR metadata and post review notes in
  the target repository
- the AI gateway credential must be limited to model access required by the job

The implementation and docs must avoid printing secret values to logs.

## 10. Error Handling and Operational Behavior

### 10.1 Pipeline Behavior

The automatic AI review job should default to:

- `allow_failure: true`

This preserves developer throughput when model access, network access, or AI
provider behavior is temporarily degraded.

### 10.2 Expected Failure Categories

The design explicitly plans for these operational failures:

- GitLab Runner is offline or not registered
- GitLab token permissions are insufficient
- the AI gateway is unreachable or rejects credentials
- container-to-container network paths are broken
- the review job image cannot be pulled or started

### 10.3 Troubleshooting Design

The documentation produced during implementation should include a shortest-path
troubleshooting sequence:

1. confirm the GitLab web UI is reachable
2. confirm the runner is online in GitLab
3. confirm a test repository can start a pipeline
4. confirm the AI review job starts successfully
5. confirm the merge request receives a posted AI review

## 11. Security Boundary

Phase 1 is intentionally limited to local or internal-network testing over
plain HTTP. That is acceptable only because the intended environment is not a
public deployment.

Security assumptions for phase 1:

- GitLab is only exposed inside a controlled local or internal network
- Runner is colocated on the same host
- credentials are stored in GitLab variables rather than in repository files
- review output is posted as a normal MR note by default

This design does not claim suitability for public-internet exposure. A later
phase must add HTTPS, certificate handling, and stronger network isolation if
the deployment scope expands.

## 12. Testing and Verification Design

The implementation phase must include a documented verification path, even if
full end-to-end automation is not possible in this repository alone.

### 12.1 Deployment Verification

- GitLab container starts successfully
- GitLab UI is reachable at `http://<internal-ip>:<port>`
- persistent data survives a container restart

### 12.2 Runner Verification

- Runner registers successfully
- GitLab shows the runner as online
- a minimal test job can execute on the runner

### 12.3 AI Review Verification

- a test project with the provided `.gitlab-ci.yml` can start MR pipelines
- automatic review runs on MR events
- manual review can be triggered from the UI
- review output is posted back to the MR
- misconfigured AI variables produce diagnosable job failures

## 13. Deliverables for Implementation

The implementation phase should produce these repository artifacts:

- a `docker compose` deployment definition for GitLab CE and GitLab Runner
- setup documentation for GitLab initialization and runner registration
- a reusable GitLab CI template for AI review
- example `.gitlab-ci.yml` usage in this repository
- integration documentation for this repository
- reuse documentation for other GitLab projects

## 14. Recommended Rollout Order

Implementation should proceed in this order:

1. stand up GitLab CE with persistent storage
2. stand up and register GitLab Runner
3. verify a trivial CI job runs
4. add reusable AI review CI template
5. add repository-level example `.gitlab-ci.yml`
6. document required variables and setup
7. verify end-to-end MR auto review and manual rerun behavior

This order isolates infrastructure risk before AI integration details are
introduced.

## 15. Acceptance Criteria

The design is considered successfully implemented when all of the following are
true:

- GitLab CE runs from `docker compose` on a single host
- GitLab Runner is online and executes CI jobs
- a merge request pipeline can automatically run AI review
- a user can manually rerun AI review from GitLab
- AI review results are posted back to the merge request
- another GitLab repository can reuse the provided template by supplying the
  documented variables

## 16. Recommendation Summary

The recommended phase-1 solution is:

- deploy `gitlab/gitlab-ce:18.8.11-ce.0` with `docker compose`
- run a colocated GitLab Runner on the same host
- integrate the existing `ai-code-review` CLI as a GitLab MR pipeline job
- use the current GitLab API-based posting behavior rather than modifying
  GitLab CE
- keep the initial environment internal-only and HTTP-based
- provide both automatic and manual review jobs, plus a reusable CI template

This is the lowest-risk path that matches the repository's current
capabilities, keeps GitLab upgrades simple, and delivers visible AI review
results inside merge request workflows.
