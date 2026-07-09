# GitLab 接入 ai-code-review 极简 SOP

这份文档是 1 页以内的快速执行版，适合你自己操作或发给同事快速对齐。

关联完整文档：

- [`docs/gitlab-project-runner-setup.zh-CN.md`](docs/gitlab-project-runner-setup.zh-CN.md)
- [`docs/gitlab-admin-handoff-template.zh-CN.md`](docs/gitlab-admin-handoff-template.zh-CN.md)

## 1. 目标

让 GitLab 在 Merge Request 创建或更新时：

1. 自动触发 `mr-auto-review`
2. 调用 `ai-code-review`
3. 将 AI 审查意见写回 MR 评论区

## 2. 角色分工

| 角色 | 负责内容 |
|---|---|
| 你 | 准备 Runner 机器、注册 Runner、接入 `.gitlab-ci.yml`、做验证 |
| 项目 Maintainer | 创建 Project Runner、创建 Project Access Token、配置 CI/CD Variables |
| GitLab 管理员 | 仅在 Runner 权限、Token 权限、证书或网络策略受限时介入 |

## 3. 先决条件

必须满足：

- Runner 机器能访问 GitLab
- Runner 机器能访问 AI 网关
- 项目允许创建 `Project Runner`
- 项目允许配置 CI/CD Variables

快速检查：

```bash
curl -I https://gitlab.example.com
curl https://gitlab.example.com/api/v4/version
curl http://ai-gateway.internal:18181/v1/models
```

## 4. 项目管理员要给你的东西

### A. Project Runner token

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Runners -> Create project runner
```

拿到：

```text
glrt-xxxxxxxxxxxxxxxx
```

### B. Project Access Token

GitLab 页面路径：

```text
Project -> Settings -> Access tokens
```

建议：

- Name: `ai-code-review-bot`
- Role: `Maintainer`
- Scope: `api`

这个 token 后面会配置成：

```text
GITLAB_TOKEN
```

### C. CI/CD Variables

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Variables
```

至少配置：

| 变量名 | 示例 |
|---|---|
| `GITLAB_TOKEN` | `glpat-...` |
| `AI_API_KEY` | `sk-...` |
| `OPENAI_BASE_URL` | `http://10.0.0.10:18181/v1` |
| `AI_MODEL` | `gpt-5.5` |
| `AI_REVIEW_IMAGE` | 可选覆盖 |

## 5. 你要做的事情

### A. 启动 Runner 容器

```bash
mkdir -p /srv/gitlab-runner/config

docker run -d \
  --name gitlab-runner \
  --restart always \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  gitlab/gitlab-runner:latest
```

### B. 注册 Runner

```bash
export GITLAB_URL=https://gitlab.example.com
export RUNNER_AUTHENTICATION_TOKEN=glrt-xxxxxxxxxxxxxxxx
bash deploy/gitlab/register-runner.sh
```

补充：

- `pull_policy = ["if-not-present"]` 不是单独写在 register 命令里，而是通过 `deploy/gitlab/runner.template.toml` 注入
- 离线环境还需要镜像化并配置 helper image，例如 `10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0`

### C. 修改目标项目 `.gitlab-ci.yml`

最小接入示例：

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
```

可选覆盖：

```yaml
variables:
  AI_PROVIDER: openai
  AI_MODEL: gpt-5.5
  AI_REVIEW_IMAGE: 10.100.15.9:5000/ai-code-review:compat-cpu
```

## 6. 触发规则

| 场景 | 是否触发 |
|---|---|
| 只 push 分支，还没建 MR | 否 |
| 创建 MR | 是 |
| 往已有 MR 分支继续 push | 是 |
| 手动点击 `mr-manual-review` | 是 |
| 直接 push 到 `main` | 默认否 |

## 7. 验证步骤

### A. 新建测试分支

```bash
git checkout -b feat/test-ai-review
git add .
git commit -m "test: trigger ai review"
git push -u origin feat/test-ai-review
```

### B. 在 GitLab 创建 MR

页面路径：

```text
Project -> Merge Requests -> New merge request
```

### C. 看 Pipeline

页面路径：

```text
Project -> CI/CD -> Pipelines
```

预期：

- `mr-auto-review` 自动运行
- `mr-manual-review` 可手动点击

### D. 看 MR 评论

页面路径：

```text
Project -> Merge Requests -> 进入 MR -> Overview
```

预期：

- AI 审查意见写回 MR 评论区

## 8. 最常见故障

### 1. 看不到 `Create project runner`

原因：

- 你不是 `Maintainer`
- 项目禁用了 Project Runner

### 2. Runner 注册失败

检查：

- GitLab URL 是否正确
- `glrt-...` token 是否正确
- Runner 机器能否访问 GitLab

### 3. Review Job 不出现

检查：

- 是否真的创建了 MR
- `.gitlab-ci.yml` 是否 include 了 review 模板
- MR pipeline 规则是否生效

### 4. Review Job 调模型失败

检查：

- `AI_API_KEY`
- `OPENAI_BASE_URL`
- Runner 到 AI 网关是否连通

## 9. 升级处理

找项目 Maintainer：

- 创建 Project Runner
- 创建 Project Access Token
- 配置 CI/CD Variables

找 GitLab 管理员：

- 项目级 Runner 被禁用
- Project Access Token 被禁用
- GitLab 私有证书/网络策略阻塞
