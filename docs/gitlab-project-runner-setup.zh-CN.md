# GitLab 项目接入 ai-code-review 教程（无管理员权限版）

这份文档适用于下面这种常见情况：

- 你想给一个现有 GitLab 项目接入 `ai-code-review`
- 你没有 GitLab 全局管理员权限
- 你可能有项目 `Maintainer` 权限，也可能没有
- 你希望 Runner 部署在与 GitLab 同一局域网的机器上
- 你不清楚这个 GitLab 最初是怎么部署的

这份文档按角色拆分，既可以给你自己用，也可以拆给项目管理员或 GitLab 管理员配合操作。

## 1. 你最终要搭出来的东西

```mermaid
flowchart TD
    A[开发者 push 功能分支] --> B[GitLab Merge Request]
    B --> C[MR Pipeline 启动]
    C --> D[局域网中的 GitLab Runner]
    D --> E[ai-code-review 容器]
    E --> F[AI 网关 / OpenAI-compatible API]
    F --> E
    E --> G[把审查意见写回 MR 评论区]
```

## 2. 角色分工

| 角色 | 负责什么 |
|---|---|
| 你 | 准备 Runner 机器、检查网络、修改 CI 配置、做端到端测试 |
| 项目 Maintainer | 创建 Project Runner、创建项目 Token、配置 CI/CD Variables |
| GitLab 管理员 | 只有在 Project Runner、Token、证书、网络策略受限时才需要介入 |

## 3. 最低要求

要让这个方案跑起来，至少要满足下面 4 条：

1. Runner 机器能访问 GitLab Web 地址
2. Runner 机器能访问 AI 网关地址
3. 项目里有人有 `Maintainer` 权限，能创建 Project Runner
4. 项目里有人有 `Maintainer` 权限，能配置 CI/CD Variables

## 4. 先做网络检查

在 Runner 机器上先执行：

```bash
curl -I https://gitlab.example.com
curl https://gitlab.example.com/api/v4/version
curl http://ai-gateway.internal:18181/v1/models
```

结果解释：

- 前两条通，说明 Runner 机器能访问 GitLab
- 第三条通，说明 Runner 机器能访问 AI 网关

如果这里不通，先解决网络。权限再高也没用。

## 5. 部署前要收集的信息

### 5.1 向项目管理员确认的信息

| 项目 | 示例 |
|---|---|
| GitLab 根地址 | `https://gitlab.example.com` |
| 项目路径 | `group/project` |
| 默认分支 | `main` |
| 是否允许创建 Project Runner | `yes` |
| 是否允许创建 Project Access Token | `yes` |
| 是否允许 MR Pipeline | `yes` |

### 5.2 你自己要准备的信息

| 项目 | 示例 |
|---|---|
| Runner 机器 IP | `10.0.0.25` |
| AI 网关地址 | `http://10.0.0.10:18181/v1` |
| AI 模型名 | `gpt-5.5` |
| AI API Key | `sk-...` |
| Review 镜像来源 | `10.100.15.9:5000/ai-code-review:compat-cpu` |

### 5.3 离线或内网环境额外要求

如果 Runner 机器不能直接访问公网，你至少要提前准备 3 类镜像：

| 镜像 | 作用 |
|---|---|
| `gitlab/gitlab-runner:*` | Runner 服务本体 |
| `gitlab-runner-helper:*` | Runner 在 clone、artifact、cache 阶段使用的辅助镜像 |
| `10.100.15.9:5000/ai-code-review:compat-cpu` | AI 审查 job 运行镜像 |

其中 helper image 必须和 Runner 版本、CPU 架构严格匹配。例如 Runner 实际版本是 `v18.8.0`，x86_64 架构就需要：

```text
registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0
```

建议提前镜像化到内网仓库：

```bash
docker pull registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0
docker tag registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v18.8.0 \
  10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0
docker push 10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0
```

## 6. 推荐架构

建议使用下面这套组合：

- 用 `Project Runner`，不要先上来就申请 `Instance Runner`
- 用独立的局域网机器，不要和 GitLab 宿主机混用
- 用 Docker executor，不要用 shell executor
- 只在 MR 流程触发 Review，不要默认盯 `main` 分支 push

原因：

- `Project Runner` 一般由项目 Maintainer 就能创建，不依赖 GitLab 全局管理员
- 独立 Runner 机器能把 CI 执行环境和 GitLab 主机隔离开
- Docker executor 环境更稳定、可重复
- MR 触发最符合代码审查流程，不会把 `main` 分支的日常 push 全刷一遍

官方参考：

- Runner scope: <https://docs.gitlab.com/ci/runners/runners_scope/>
- Runner registration: <https://docs.gitlab.com/runner/register/>
- Project access tokens: <https://docs.gitlab.com/user/project/settings/project_access_tokens/>

## 7. 从 0 到 1 操作步骤

### 第 1 步：准备 Runner 机器

先在局域网机器上安装 Docker。

创建配置目录：

```bash
mkdir -p /srv/gitlab-runner/config
```

启动 Runner 容器：

```bash
docker run -d \
  --name gitlab-runner \
  --restart always \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  gitlab/gitlab-runner:latest
```

这一步做了什么：

- 启动一个 GitLab Runner 服务
- 把 Runner 配置持久化到宿主机
- 允许 Runner 用 Docker 启动 CI Job 容器

### 第 2 步：让项目 Maintainer 创建 Project Runner

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Runners -> Create project runner
```

让对方把 `Runner authentication token` 发给你，这个 token 通常以 `glrt-` 开头。

### 第 3 步：在 Runner 机器上注册 Runner

推荐直接使用本仓库的注册脚本：

```bash
export GITLAB_URL=https://gitlab.example.com
export RUNNER_AUTHENTICATION_TOKEN=glrt-xxxxxxxxxxxxxxxx
bash deploy/gitlab/register-runner.sh
```

注册成功后，项目 Maintainer 在项目的 Runner 页面里应该能看到它是 `online`。

说明：

- `deploy/gitlab/register-runner.sh` 内部已经使用 `--template-config`
- `pull_policy = ["if-not-present"]` 是通过 `deploy/gitlab/runner.template.toml` 注入的
- GitLab Runner 的 `register` 命令本身没有单独的 `pull_policy` 参数
- 如果是离线环境，还要在模板或生成后的 `config.toml` 里配置：

```toml
helper_image = "10.100.15.9:5000/gitlab/gitlab-runner-helper:x86_64-v18.8.0"
```

```mermaid
sequenceDiagram
    participant M as 项目 Maintainer
    participant G as GitLab
    participant R as Runner 机器
    M->>G: 创建 Project Runner
    G-->>M: 返回 glrt token
    M->>R: 把 glrt token 发给你
    R->>G: 用 token 注册 gitlab-runner
    G-->>M: Runner 显示 online
```

### 第 4 步：让项目 Maintainer 创建 Project Access Token

GitLab 页面路径：

```text
Project -> Settings -> Access tokens
```

建议配置：

| 配置项 | 建议值 |
|---|---|
| Name | `ai-code-review-bot` |
| Role | `Maintainer` |
| Scope | `api` |
| Expiration | 按你们的内部规范设置 |

这个 token 后面会作为：

```text
GITLAB_TOKEN
```

### 第 5 步：让项目 Maintainer 配置 CI/CD Variables

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Variables
```

至少要配这些：

| 变量名 | 示例 | 是否必需 |
|---|---|---|
| `GITLAB_TOKEN` | `glpat-...` 或 project access token | 必需 |
| `AI_API_KEY` | `sk-...` | 必需 |
| `OPENAI_BASE_URL` | `http://10.0.0.10:18181/v1` | 网关模式下必需 |
| `AI_MODEL` | `gpt-5.5` | 推荐 |
| `AI_REVIEW_IMAGE` | `10.100.15.9:5000/ai-code-review:compat-cpu` | 可选覆盖 |

敏感变量建议勾选：

- `Masked`
- `Protected`  
如果你们的 MR 流程和保护变量策略兼容，再开 `Protected`

### 第 6 步：给目标项目加入 CI 配置

最简单方式是引入复用模板：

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

如果你要覆盖 review 镜像：

```yaml
variables:
  AI_REVIEW_IMAGE: 10.100.15.9:5000/ai-code-review:compat-cpu
  AI_PROVIDER: openai
  AI_MODEL: gpt-5.5
```

本仓库使用的模板位置：

- [`templates/gitlab/ai-review.yml`](templates/gitlab/ai-review.yml)

### 第 7 步：理解什么时候会触发 Review

标准触发流程如下：

```mermaid
flowchart TD
    A[只 push 功能分支] -->|还没建 MR| B[不会触发 ai-code-review]
    C[创建 MR] --> D[mr-auto-review 自动运行]
    E[继续往 MR 分支 push] --> F[mr-auto-review 再次运行]
    G[在 Pipeline 页面手动点击] --> H[mr-manual-review 运行]
    I[直接 push 到 main] --> J[默认不会触发 MR review job]
```

一句话总结：

- 只 push 分支，不建 MR：不会触发
- 创建 MR：会触发
- MR 分支再 push：会再次触发
- 直接 push 到 `main`：默认不会触发这个 MR review job

## 8. 小白版：页面按钮一步一步点击

这一节专门给第一次接 GitLab CI 的同学。

### 8.1 项目 Maintainer 要点哪里

#### A. 创建 Project Runner

1. 登录 GitLab
2. 进入目标项目
3. 左侧点击 `Settings`
4. 点击 `CI/CD`
5. 找到 `Runners`
6. 点击 `Create project runner`
7. 创建完成后，把页面里显示的 `glrt-...` token 发给你

页面路径图：

```text
项目首页
 └─ Settings
    └─ CI/CD
       └─ Runners
          └─ Create project runner
```

#### B. 创建 Project Access Token

1. 进入目标项目
2. 左侧点击 `Settings`
3. 点击 `Access tokens`
4. 新建 token
5. 把生成的 token 发给你

页面路径图：

```text
项目首页
 └─ Settings
    └─ Access tokens
       └─ Create token
```

#### C. 配置 CI/CD Variables

1. 进入目标项目
2. 左侧点击 `Settings`
3. 点击 `CI/CD`
4. 找到 `Variables`
5. 依次新增变量

页面路径图：

```text
项目首页
 └─ Settings
    └─ CI/CD
       └─ Variables
          └─ Add variable
```

### 8.2 你自己要点哪里

#### A. 查看 Runner 是否在线

```text
项目首页
 └─ Settings
    └─ CI/CD
       └─ Runners
```

看状态是不是：

```text
online
```

#### B. 查看 Pipeline

```text
项目首页
 └─ CI/CD
    └─ Pipelines
```

看有没有：

- `mr-auto-review`
- `mr-manual-review`

#### C. 查看 MR 评论

```text
项目首页
 └─ Merge Requests
    └─ 进入某个 MR
       └─ Overview
```

AI 审查意见通常会写在 MR 的 discussion / notes 里。

## 9. 验证流程

### 第 1 步：新建测试分支

```bash
git checkout -b feat/test-ai-review
```

### 第 2 步：做一个很小的改动并 push

```bash
git add .
git commit -m "test: trigger ai review"
git push -u origin feat/test-ai-review
```

### 第 3 步：在 GitLab 页面创建 MR

设置：

- Source branch: `feat/test-ai-review`
- Target branch: `main`

### 第 4 步：检查 Pipeline

页面路径：

```text
Project -> CI/CD -> Pipelines
```

预期结果：

- `mr-auto-review` 自动开始跑
- `mr-manual-review` 作为手动按钮存在

### 第 5 步：检查 MR 评论是否回写

页面路径：

```text
Project -> Merge Requests -> 进入对应 MR -> Overview
```

预期结果：

- AI review 会出现在 MR 评论区

## 10. 常见故障排查

### 问题 1：看不到 `Create project runner` 按钮

可能原因：

- 你不是项目 `Maintainer`
- 项目级 Runner 被策略禁用了

处理：

- 让项目 Maintainer 操作
- 如果 Maintainer 也看不到，再找 GitLab 管理员

### 问题 2：Runner 注册失败

检查：

- GitLab URL 是否写成了实例根地址
- `glrt-...` token 是否复制错或过期
- Runner 机器能否访问 GitLab
- 是否存在私有证书信任问题

### 问题 3：MR Pipeline 里没有 Review Job

检查：

- 是否真的创建了 MR，而不是只 push 了分支
- `.gitlab-ci.yml` 是否 include 了 review 模板
- MR pipeline 规则是否生效

### 问题 4：Review Job 启动了，但还没调用 AI 就失败

检查：

- `GITLAB_TOKEN` 是否存在
- `AI_API_KEY` 是否存在
- 使用网关时 `OPENAI_BASE_URL` 是否存在

### 问题 5：Review Job 启动了，但生成阶段失败

检查：

- Runner 机器是否能访问 AI 网关
- 网关是否能处理较大的 `chat/completions` 请求，不只是小探测请求
- Runner 实际拉到的镜像是否真的是你期望的版本

### 问题 6：本地测试通过，但 GitLab Job 像在跑旧代码

这通常意味着：

- Runner 还在使用旧镜像缓存

处理：

- 重新构建并替换 `AI_REVIEW_IMAGE` 对应的镜像标签
- 再重试 Review Job

## 11. 什么时候该找谁

找项目 Maintainer：

- 创建 Project Runner
- 配置 CI/CD Variables
- 创建 Project Access Token
- 合并 `.gitlab-ci.yml`

找 GitLab 管理员：

- 项目级 Runner 被实例策略禁用
- Project Access Token 被实例策略禁用
- 私有 CA 证书或 TLS 信任链问题
- GitLab 与 Runner 机器之间有防火墙或反向代理限制

## 12. 可直接发给项目 Maintainer 的消息

你可以直接复制下面这段：

```text
我想给这个 GitLab 项目接入 ai-code-review，并把 Runner 部署在与 GitLab 同一局域网的机器上。

请帮我完成项目侧配置：

1. 创建 Project Runner
   路径：Project -> Settings -> CI/CD -> Runners -> Create project runner
   然后把 glrt-... runner token 发给我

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
   - AI_REVIEW_IMAGE（如果我们需要覆盖默认镜像）

4. 确认项目允许 Merge Request Pipeline 运行

我这边负责：
- 准备 Runner 机器
- 注册 gitlab-runner
- 做网络检查
- 修改仓库 CI 配置
- 做第一轮 MR 测试
```

## 13. 仓库内参考资料

- [`docs/gitlab-compose.md`](docs/gitlab-compose.md)  
  单机自建 GitLab 参考部署文档
- [`templates/gitlab/ai-review.yml`](templates/gitlab/ai-review.yml)  
  复用的 GitLab MR Review 模板
- [`deploy/gitlab/register-runner.sh`](deploy/gitlab/register-runner.sh)  
  本仓库使用的 Runner 注册脚本示例
