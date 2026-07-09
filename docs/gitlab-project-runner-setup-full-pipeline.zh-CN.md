# GitLab + ai-code-review 完整接入文档（整条 Pipeline 版）

这份文档适用于下面这种情况：

- 你要给一个新的 GitLab 项目接入 `ai-code-review`
- 你希望不仅 AI 审查能跑，还希望整条 Pipeline 都能跑通
- 你没有 GitLab 全局管理员权限
- Runner 部署在与 GitLab 同一局域网的机器上
- 你不清楚这个 GitLab 的具体部署方式

这份文档是从 0 开始的完整基础版，重点目标不是“先跑一个 review job”，而是：

1. 格式检查通过
2. 静态检查通过
3. 类型检查通过
4. 安全扫描通过
5. 单元测试通过
6. AI 审查通过并回写 MR 评论

参考资料：

- GitLab Runner scope docs: <https://docs.gitlab.com/ci/runners/runners_scope/>
- GitLab Runner registration docs: <https://docs.gitlab.com/runner/register/>
- GitLab Project access token docs: <https://docs.gitlab.com/user/project/settings/project_access_tokens/>
- 本仓库模板：[`templates/gitlab/ai-review.yml`](templates/gitlab/ai-review.yml)
- 本仓库说明：[`docs/gitlab-compose.md`](docs/gitlab-compose.md)

## 1. 最终目标

当开发者创建或更新 Merge Request 时，GitLab 自动完成下面这些步骤：

1. `check-formatting`
2. `lint-source`
3. `type-check`
4. `security-scan`
5. `unit-tests`
6. `mr-auto-review`
7. 可选 `mr-manual-review`

并且把 AI 审查意见写回 MR 评论区。

## 2. 一图看懂

```mermaid
flowchart TD
    A[开发者 push 功能分支] --> B[创建 MR]
    B --> C[GitLab MR Pipeline]
    C --> D1[ruff 镜像: 格式/静态检查]
    C --> D2[python312-uv 镜像: 测试/类型检查/安全扫描]
    C --> D3[ai-code-review 镜像: AI 审查]
    D3 --> E[AI 网关 / OpenAI-compatible API]
    E --> D3
    D3 --> F[评论写回 GitLab MR]
```

## 3. 先理解 4 个镜像

这一节很重要，因为很多人会把这些镜像混在一起。

### 3.1 `gitlab/gitlab-runner:latest`

作用：

- 接收 GitLab 下发的 job
- 负责启动真正执行任务的容器

它是“执行器”和“调度员”，不是 `ai-code-review` 应用本身。

### 3.2 `ghcr.io/astral-sh/ruff:...`

作用：

- 跑 `check-formatting`
- 跑 `lint-source`

它只负责 Ruff 相关检查。

### 3.3 `ai-code-review/python312-uv:local`

作用：

- 跑 `type-check`
- 跑 `security-scan`
- 跑 `unit-tests`
- 某些项目里也可能跑 `publish-package`

这个镜像是“Python CI 基础环境镜像”。

### 3.4 `10.100.15.9:5000/ai-code-review:compat-cpu`

作用：

- 运行 `ai-code-review --post`
- 读取 MR 内容
- 调 AI 网关
- 生成审查意见
- 回写 GitLab MR 评论

这个镜像是“AI 审查业务镜像”。

### 3.5 一句话理解

- `gitlab-runner` 负责接活
- `ruff` 负责格式和 lint
- `python312-uv` 负责测试和检查
- `ai-code-review` 负责 AI 审查

## 4. 角色分工

| 角色 | 负责内容 |
|---|---|
| 你 | 准备 Runner 机器、构建镜像、注册 Runner、改 CI、验证 |
| 项目 Maintainer | 创建 Project Runner、创建项目 Token、配置 CI/CD Variables |
| GitLab Admin | 只有在权限、证书、网络策略受限时才介入 |

## 5. 完整部署必须满足的前提

要让整条 Pipeline 通过，至少满足这些条件：

1. Runner 机器能访问 GitLab
2. Runner 机器能访问 AI 网关
3. Runner 机器能拉取或本地拥有这些镜像
4. 项目允许创建 `Project Runner`
5. 项目允许配置 CI/CD Variables
6. 项目允许运行 MR Pipeline
7. 有一个可用的 GitLab Token 供 `ai-code-review` 读取和回写 MR

### 5.1 需要的镜像清单

| 镜像 | 用途 |
|---|---|
| `gitlab/gitlab-runner:latest` | Runner 本体 |
| `registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0` | Runner helper 镜像，负责 clone、artifact、cache 等辅助动作 |
| `ghcr.io/astral-sh/ruff:0.12.11-alpine` | Ruff 格式检查 / lint |
| `ai-code-review/python312-uv:local` | 测试、类型检查、安全扫描 |
| `10.100.15.9:5000/ai-code-review:compat-cpu` | AI 审查 |

## 6. 第一步：先检查网络

在 Runner 机器上执行：

```bash
curl -I https://gitlab.example.com
curl https://gitlab.example.com/api/v4/version
curl http://ai-gateway.internal:18181/v1/models
```

结果解释：

- 前两条通，说明 Runner 机器能访问 GitLab
- 第三条通，说明 Runner 机器能访问 AI 网关

如果这一步不通，先解决网络，不要继续往下做。

### 6.1 如果还需要拉公网镜像

再补做这些检查：

```bash
docker pull gitlab/gitlab-runner:latest
docker pull registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0
docker pull ghcr.io/astral-sh/ruff:0.12.11-alpine
docker pull 10.100.15.9:5000/ai-code-review:compat-cpu
```

如果公网拉不通，你后面就要：

- 做镜像代理
- 或者导入到内网镜像仓库
- 或者提前在 Runner 机器上构建并缓存

注意：

- helper image 必须和 GitLab Runner 版本、CPU 架构严格一致
- 例如 Runner 实际版本是 `v18.8.0` 且架构是 `x86_64`，helper image 就必须是 `x86_64-v18.8.0`
- 如果要走纯内网，请至少镜像化 `gitlab-runner`、`gitlab-runner-helper`、`10.100.15.9:5000/ai-code-review:compat-cpu` 和 `ruff`

## 7. 第二步：收集必要信息

### 7.1 向项目 Maintainer 确认的信息

| 项目 | 示例 |
|---|---|
| GitLab 根地址 | `https://gitlab.example.com` |
| 项目路径 | `group/project` |
| 默认分支 | `main` |
| 是否允许创建 Project Runner | `yes` |
| 是否允许创建 Project Access Token | `yes` |
| 是否允许 MR Pipeline | `yes` |

### 7.2 你自己要准备的信息

| 项目 | 示例 |
|---|---|
| Runner 机器 IP | `10.0.0.25` |
| AI 网关地址 | `http://10.0.0.10:18181/v1` |
| AI API Key | `sk-...` |
| 模型名 | `gpt-5.5` |
| 本仓库源码 | 已在本地 |
| Docker 环境 | 已安装 |

## 8. 第三步：准备 Runner 机器

### 8.1 创建 Runner 配置目录

```bash
mkdir -p /srv/gitlab-runner/config
```

### 8.2 启动 GitLab Runner 容器

```bash
docker run -d \
  --name gitlab-runner \
  --restart always \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  gitlab/gitlab-runner:latest
```

### 8.3 检查 Runner 容器状态

```bash
docker ps
```

你应该能看到 `gitlab-runner` 容器正在运行。

## 9. 第四步：准备整条 Pipeline 需要的镜像

这是“整条 Pipeline 跑通”的关键步骤。

### 9.1 准备 Ruff 镜像

如果可以拉公网：

```bash
docker pull ghcr.io/astral-sh/ruff:0.12.11-alpine
```

### 9.2 构建 `python312-uv` 镜像

在 `ai-code-review` 仓库根目录执行：

```bash
docker build \
  -f deploy/gitlab/Dockerfile.python312-uv \
  -t ai-code-review/python312-uv:local .
```

这个镜像用于：

- `type-check`
- `security-scan`
- `unit-tests`

### 9.3 构建 `ai-code-review` 审查镜像

在仓库根目录执行：

```bash
docker build \
  -f Containerfile.compat \
  -t 10.100.15.9:5000/ai-code-review:compat-cpu .
```

这个镜像用于：

- `mr-auto-review`
- `mr-manual-review`

### 9.4 检查本地镜像是否齐全

```bash
docker images | grep -E 'gitlab-runner|ruff|python312-uv|ai-code-review'
```

## 10. 第五步：请项目 Maintainer 在 GitLab 上完成配置

### 10.1 创建 Project Runner

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Runners -> Create project runner
```

创建完成后，你需要拿到：

```text
glrt-xxxxxxxxxxxxxxxx
```

### 10.2 创建 Project Access Token

GitLab 页面路径：

```text
Project -> Settings -> Access tokens
```

建议：

- Name: `ai-code-review-bot`
- Role: `Maintainer`
- Scope: `api`

这个 token 会用作：

```text
GITLAB_TOKEN
```

### 10.3 配置 CI/CD Variables

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Variables
```

至少配置这些：

| 变量名 | 示例 | 说明 |
|---|---|---|
| `GITLAB_TOKEN` | `glpat-...` | GitLab API 访问与评论回写 |
| `AI_API_KEY` | `sk-...` | AI 网关 Key |
| `OPENAI_BASE_URL` | `http://10.0.0.10:18181/v1` | OpenAI-compatible 网关地址 |
| `AI_MODEL` | `gpt-5.5` | 模型名 |
| `CI_UV_IMAGE` | `ai-code-review/python312-uv:local` | Python UV 环境镜像 |
| `AI_REVIEW_IMAGE` | `10.100.15.9:5000/ai-code-review:compat-cpu` | AI 审查镜像，可选显式覆盖 |

建议把敏感变量设置成：

- `Masked`
- 如策略允许，再考虑 `Protected`

## 11. 第六步：注册 Project Runner

在 Runner 机器上执行：

```bash
export GITLAB_URL=https://gitlab.example.com
export RUNNER_AUTHENTICATION_TOKEN=glrt-xxxxxxxxxxxxxxxx
bash deploy/gitlab/register-runner.sh
```

补充说明：

- `pull_policy = ["if-not-present"]` 不是 `register` 命令单独的参数
- 本仓库通过 `deploy/gitlab/register-runner.sh` + `deploy/gitlab/runner.template.toml` 注入这项配置
- 如果是离线环境，建议同时在模板或最终 `config.toml` 中设置：

```toml
helper_image = "10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0"
```

注册完成后，到 GitLab 页面确认：

```text
Project -> Settings -> CI/CD -> Runners
```

你应该看到状态是：

```text
online
```

## 12. 第七步：配置目标项目的 `.gitlab-ci.yml`

如果目标项目就是当前仓库，可以复用现有配置思路。

如果是一个新的项目，最少需要这些内容：

```yaml
include:
  - project: your-group/ai-code-review
    file: templates/gitlab/ai-review.yml

stages:
  - static-analysis
  - review

variables:
  CI_UV_IMAGE: "ai-code-review/python312-uv:local"
  AI_REVIEW_IMAGE: "10.100.15.9:5000/ai-code-review:compat-cpu"
  AI_PROVIDER: openai
  AI_MODEL: gpt-5.5

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

如果你要“完整静态检查 + 测试 + AI review”，可以在项目里加入下面这些 job：

```yaml
check-formatting:
  image: ghcr.io/astral-sh/ruff:0.12.11-alpine
  stage: static-analysis
  script:
    - ruff format --diff .

lint-source:
  image: ghcr.io/astral-sh/ruff:0.12.11-alpine
  stage: static-analysis
  script:
    - ruff check .

type-check:
  image: $CI_UV_IMAGE
  stage: static-analysis
  script:
    - uv sync --all-extras
    - uv run mypy src/

security-scan:
  image: $CI_UV_IMAGE
  stage: static-analysis
  script:
    - uv sync --all-extras
    - uv run bandit -r src/ -c .bandit

unit-tests:
  image: $CI_UV_IMAGE
  stage: static-analysis
  script:
    - uv sync --all-extras
    - uv run pytest
```

## 13. 第八步：理解什么时候会触发

| 场景 | 是否触发 |
|---|---|
| 只 push 分支，还没创建 MR | 否 |
| 创建 MR | 是 |
| 往已有 MR 分支继续 push | 是 |
| 手动点击 `mr-manual-review` | 是 |
| 直接 push 到 `main` | 默认否 |

也就是说，这套接入默认盯的是：

- **MR 流程**

默认不盯：

- **直接 push 主分支**

## 14. 第九步：做一次完整验证

### 14.1 新建测试分支

```bash
git checkout -b feat/test-ai-review
```

### 14.2 做一个小改动并提交

```bash
git add .
git commit -m "test: trigger full pipeline"
git push -u origin feat/test-ai-review
```

### 14.3 在 GitLab 页面创建 MR

页面路径：

```text
Project -> Merge Requests -> New merge request
```

设置：

- Source branch: `feat/test-ai-review`
- Target branch: `main`

### 14.4 查看 Pipeline

页面路径：

```text
Project -> CI/CD -> Pipelines
```

预期结果：

- `check-formatting` 成功
- `lint-source` 成功
- `type-check` 成功
- `security-scan` 成功
- `unit-tests` 成功
- `mr-auto-review` 成功
- `mr-manual-review` 显示为手动可执行

### 14.5 查看 MR 评论

页面路径：

```text
Project -> Merge Requests -> 进入 MR -> Overview
```

预期结果：

- AI 审查意见出现在 MR discussion / notes 中

## 15. 小白版：页面一步一步点

### 15.1 项目 Maintainer 要点哪里

#### A. 创建 Project Runner

```text
项目首页
 └─ Settings
    └─ CI/CD
       └─ Runners
          └─ Create project runner
```

#### B. 创建 Project Access Token

```text
项目首页
 └─ Settings
    └─ Access tokens
       └─ Create token
```

#### C. 配置 Variables

```text
项目首页
 └─ Settings
    └─ CI/CD
       └─ Variables
          └─ Add variable
```

### 15.2 你自己查看结果的路径

#### 查看 Runner 是否在线

```text
Project -> Settings -> CI/CD -> Runners
```

#### 查看 Pipeline

```text
Project -> CI/CD -> Pipelines
```

#### 查看 MR 评论

```text
Project -> Merge Requests -> 进入 MR -> Overview
```

## 16. 最常见故障

### 16.1 没有 `Create project runner`

原因：

- 你不是 `Maintainer`
- 项目策略禁用了 Project Runner

### 16.2 Runner 注册失败

检查：

- GitLab URL 是否正确
- `glrt-...` token 是否正确
- Runner 机器能否访问 GitLab

### 16.3 `python312-uv` 相关 job 失败

检查：

- `CI_UV_IMAGE` 是否已配置
- `ai-code-review/python312-uv:local` 是否已在 Runner 机器上存在
- Runner 是否使用了 Docker executor

### 16.4 AI review job 失败

检查：

- `AI_REVIEW_IMAGE` 是否正确
- `GITLAB_TOKEN` 是否可用
- `AI_API_KEY` 是否可用
- `OPENAI_BASE_URL` 是否可访问
- AI 网关是否能处理较大的请求，不只是小探测

### 16.5 本地代码修好了，但 GitLab 还在跑旧逻辑

最常见原因：

- `ai-code-review` 镜像没有重建
- Runner 还在用旧镜像缓存

处理：

- 重新构建 `10.100.15.9:5000/ai-code-review:compat-cpu`
- 再 retry review job

## 17. 什么时候该找谁

找项目 Maintainer：

- 创建 Project Runner
- 创建 Project Access Token
- 配置 CI/CD Variables
- 合并 `.gitlab-ci.yml`

找 GitLab Admin：

- Project Runner 被实例策略禁用
- Project Access Token 被实例策略禁用
- GitLab 私有证书问题
- Runner 到 GitLab 的网络策略受限

## 18. 可直接发给项目管理员的简版需求

你可以把下面这段直接发给项目 Maintainer：

```text
我要给这个 GitLab 项目接入 ai-code-review，并要求整条 Pipeline 正常跑通（格式检查、类型检查、安全扫描、单元测试、MR AI 审查）。

请协助我完成以下项目侧配置：

1. 创建 Project Runner
   路径：Project -> Settings -> CI/CD -> Runners -> Create project runner
   然后把 glrt-... token 发给我

2. 创建 Project Access Token
   路径：Project -> Settings -> Access tokens
   建议：
   - Name: ai-code-review-bot
   - Role: Maintainer
   - Scope: api

3. 配置项目 CI/CD Variables
   路径：Project -> Settings -> CI/CD -> Variables
   - GITLAB_TOKEN
   - AI_API_KEY
   - OPENAI_BASE_URL
   - AI_MODEL
   - CI_UV_IMAGE
   - AI_REVIEW_IMAGE

4. 确认项目允许 Merge Request pipeline

我这边负责：
- 部署 Runner 机器
- 注册 gitlab-runner
- 构建并准备 python312-uv 与 ai-code-review 镜像
- 修改 .gitlab-ci.yml
- 做首轮 MR 验证
```
