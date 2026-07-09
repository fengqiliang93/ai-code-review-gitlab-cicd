# GitLab ai-code-review 交接模板（发给项目管理员/平台管理员）

这份文档可以直接复制给项目 Maintainer 或 GitLab 管理员，帮助他们理解你要做什么、需要他们配合什么。

---

## 一、需求说明

我要给下面这个 GitLab 项目接入 `ai-code-review`：

- GitLab 根地址：`________________`
- 项目路径：`________________`
- 默认分支：`________________`
- Runner 机器 IP/主机名：`________________`
- AI 网关地址：`________________`
- AI 模型：`________________`

说明：

- Runner 会部署在与 GitLab 同一局域网的机器上
- Runner 机器、网络连通性、CI 配置修改由我负责
- 我需要你协助完成 GitLab 项目侧配置

---

## 二、我需要项目 Maintainer 帮忙完成的事情

### 1. 创建 Project Runner

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Runners -> Create project runner
```

创建完成后，请把下面这个 token 发给我：

- Runner authentication token（通常以 `glrt-...` 开头）

推荐 Runner 信息：

- Description：`lan-ai-review-runner`
- Executor：`docker`

### 2. 创建 Project Access Token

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
| Expiration | 按项目规范设置 |

请把生成的 token 通过安全方式发给我，后面会配置成：

```text
GITLAB_TOKEN
```

### 3. 配置 CI/CD Variables

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Variables
```

请创建以下变量：

| 变量名 | 值 | 说明 |
|---|---|---|
| `GITLAB_TOKEN` | project access token | 建议 masked；合适时 protected |
| `AI_API_KEY` | `________________` | 建议 masked |
| `OPENAI_BASE_URL` | `________________` | 网关模式必需 |
| `AI_MODEL` | `________________` | 推荐 |
| `AI_REVIEW_IMAGE` | `10.100.15.9:5000/ai-code-review:compat-cpu` | 如无特殊说明可直接用默认值 |

如果 Runner 机器是离线或纯内网环境，还请同时确认：

- 已镜像化与 Runner 版本匹配的 helper image
- Runner 配置中已通过模板注入 `pull_policy = ["if-not-present"]`

### 4. 确认项目允许 MR Pipeline 运行

请确认：

- 项目允许 Merge Request pipeline
- 项目允许运行 MR job

---

## 三、我这边会负责的事情

我会自己完成下面这些：

1. 准备局域网中的 Runner 机器
2. 安装 Docker 和 `gitlab-runner`
3. 使用 `glrt-...` token 注册 Runner
4. 验证 Runner 到 GitLab、Runner 到 AI 网关的网络连通性
5. 修改项目 `.gitlab-ci.yml`，接入 review 模板
6. 发起第一轮 MR 测试并做结果验证

---

## 四、只有在受限时才需要 GitLab 管理员介入

只有在下面这些情况发生时，才需要找 GitLab 管理员：

- 项目级 Runner 被禁用
- Project Access Token 被禁用
- Runner 机器访问 GitLab 受到网络或反向代理限制
- GitLab 使用私有 CA 证书，需要额外安装信任链

---

## 五、验收标准

配置完成后，成功标准是：

- 项目 Runner 显示为 `online`
- 创建或更新 MR 时会触发 Pipeline
- `mr-auto-review` 自动运行
- `mr-manual-review` 可手动点击重试
- AI 审查意见能回写到 Merge Request 评论区

---

## 六、给 Maintainer 的补充说明

- 这个方案优先使用 `Project Runner`，不依赖 GitLab 全局管理员
- 默认触发方式是 `merge_request_event`
- 默认不监听直接 push 到 `main`

---

## 七、相关参考

- GitLab runner scope 文档：<https://docs.gitlab.com/ci/runners/runners_scope/>
- GitLab runner 注册文档：<https://docs.gitlab.com/runner/register/>
- GitLab project access token 文档：<https://docs.gitlab.com/user/project/settings/project_access_tokens/>
