# 新工程仓库接入 ai-code-review 清单（中文）

这份文档的目标很简单：

> 当一个新的业务工程仓库要接入 `ai-code-review` 时，团队里不同角色分别该做什么。

文档按 3 类角色拆分：

- 项目 Maintainer
- 运维 / 平台同学
- 开发者

这样可以减少“大家都以为别人会配”的问题。

---

## 1. 接入目标

一个新工程仓库完成接入后，理想状态应该是：

1. GitLab 能在合适的时机触发 review
2. Runner 能正常执行 review job
3. `ai-code-review` 能访问 AI 网关
4. review 结果能按预期写回 MR 评论区，或保存为 artifact
5. 每个工程仓库都具备自己的 `.ai_review/config.yml` 和 `.ai_review/project.md`

---

## 2. 三类角色分工总览

| 角色 | 主要职责 |
|---|---|
| 项目 Maintainer | 配项目变量、配置 `.gitlab-ci.yml`、确认 MR 流程 |
| 运维 / 平台同学 | 确保 Runner、镜像、网络、网关、权限可用 |
| 开发者 | 提供项目上下文、补齐 `.ai_review/project.md`、优化 review 规则 |

---

## 3. 项目 Maintainer 清单

> Maintainer 主要负责“让这个工程项目从 GitLab 视角可运行”。

### 3.1 基础权限确认

- 确认你对该项目有 `Maintainer` 权限
- 确认项目允许使用对应的 Runner
- 确认项目允许配置 CI/CD Variables

### 3.2 配置 CI/CD Variables

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Variables
```

至少确认这些变量：

- `GITLAB_TOKEN`
- `AI_API_KEY`
- `OPENAI_BASE_URL`

推荐补充：

- `AI_MODEL`
- `AI_REVIEW_IMAGE`

默认建议值：

- `AI_REVIEW_IMAGE=10.100.15.9:5000/ai-code-review:compat-cpu`

如果是离线或纯内网 Runner，还要额外确认：

- 与 Runner 版本匹配的 `gitlab-runner-helper` 镜像已经镜像化
- Runner 配置通过模板注入了 `pull_policy = ["if-not-present"]`

### 3.3 选择并接入 `.gitlab-ci.yml` 模板

根据项目场景从这些模板里选一个：

- [examples/gitlab-ci/mr-review-only.gitlab-ci.yml](../examples/gitlab-ci/mr-review-only.gitlab-ci.yml)
- [examples/gitlab-ci/existing-test-build-plus-review.gitlab-ci.yml](../examples/gitlab-ci/existing-test-build-plus-review.gitlab-ci.yml)
- [examples/gitlab-ci/full-pipeline-with-review.gitlab-ci.yml](../examples/gitlab-ci/full-pipeline-with-review.gitlab-ci.yml)

如果你不确定选哪个，先从：

- `mr-review-only.gitlab-ci.yml`

开始最稳。

### 3.4 把 `.ai_review/` 目录加到工程仓库

建议业务仓库至少包含：

```text
.gitlab-ci.yml
.ai_review/config.yml
.ai_review/project.md
```

可以从以下模板复制：

- [.ai_review/config.yml.example.zh-CN](../.ai_review/config.yml.example.zh-CN)
- [.ai_review/project.md.example.zh-CN](../.ai_review/project.md.example.zh-CN)

### 3.5 首次接入验证

Maintainer 需要至少完成一次真实验证：

1. 创建一个测试分支
2. 提交一个小改动
3. 发起 MR
4. 观察 pipeline 是否出现 review job
5. 检查 review 是否成功写回 MR 评论区

---

## 4. 运维 / 平台同学清单

> 运维 / 平台同学主要负责“让执行环境真的跑得起来”。

### 4.1 Runner 可用性确认

确认这些项：

- Runner 在线
- Runner tag 与 `.gitlab-ci.yml` 一致
- Runner 能拉到 `ai-code-review` 镜像
- Runner 执行环境能运行 Docker job

### 4.2 镜像可用性确认

确认：

- 自定义 `ai-code-review` 镜像已经 build 完成
- 如果不是本机共用 Docker，则镜像已推送到私有 registry
- 项目使用的 `AI_REVIEW_IMAGE` 地址是可拉取的

### 4.3 网络可达性确认

至少确认 Runner 机器能够访问：

- GitLab Web 地址
- GitLab API 地址
- OpenAI-compatible 网关地址

### 4.4 证书与 SSL 确认

如果是内网自签证书场景，确认：

- Runner 容器能信任企业 CA
- 如有需要，配置 `ssl_cert_path`

### 4.5 故障排查职责

如果 review job 跑不起来，运维优先排查：

- Runner 是否匹配到 job
- 镜像是否能拉取
- 网关是否连通
- DNS / 代理 / SSL 是否异常
- CI 运行环境是否缺少依赖

---

## 5. 开发者清单

> 开发者主要负责“让 AI 真正理解项目，而不是只做通用审查”。

### 5.1 补充 `.ai_review/project.md`

最少建议补这些：

- 项目用途
- 关键模块
- Review 重点
- 高风险区域
- 测试要求

这是提升 review 质量最有性价比的一步。

### 5.2 按项目实际情况优化 `.ai_review/config.yml`

常见优化方向：

- 排除 lock 文件
- 排除生成目录
- 调整 `max_files`
- 调整 `max_chars`
- 是否跳过 doc-only 改动

### 5.3 根据评论效果持续迭代

如果你发现 AI：

- 总在提无关建议
- 总在看噪音文件
- 不够关注关键业务风险

优先做这些事：

1. 改 `exclude_patterns`
2. 补充 `project.md`
3. 增加团队上下文文件

不要一上来就改 prompt 或源码。

---

## 6. 新工程仓库最小接入清单

如果你只想快速上线一个最小可用版本，至少做这几件事：

### Maintainer

- 配置 `GITLAB_TOKEN`
- 配置 `AI_API_KEY`
- 配置 `OPENAI_BASE_URL`
- 接入 `.gitlab-ci.yml`

### 运维

- 保证 Runner 在线
- 保证镜像能拉取
- 保证 GitLab / 网关可访问

### 开发者

- 放入 `.ai_review/config.yml`
- 放入 `.ai_review/project.md`

---

## 7. 推荐标准接入清单

如果你想做得更规范，建议所有新工程仓库都统一满足：

### 仓库内文件

```text
.gitlab-ci.yml
.ai_review/config.yml
.ai_review/project.md
```

### GitLab 变量

- `GITLAB_TOKEN`
- `AI_API_KEY`
- `OPENAI_BASE_URL`
- `AI_MODEL`
- `AI_REVIEW_IMAGE`

### 执行环境

- 可用 Runner
- 可拉取镜像
- 可访问网关

---

## 8. 首次联调时最常见的问题

### 8.1 job 一直 pending

常见原因：

- Runner tag 不匹配
- Runner 离线

### 8.2 job 启动就失败

常见原因：

- 镜像地址错误
- Runner 拉不到镜像

### 8.3 AI 调用失败

常见原因：

- `AI_API_KEY` 没配
- `OPENAI_BASE_URL` 写错
- 网关不可达

### 8.4 review 没写回 MR

常见原因：

- `GITLAB_TOKEN` 没配
- token 权限不足
- 当前不是 MR 场景

### 8.5 review 质量差

常见原因：

- 没有 `.ai_review/project.md`
- 没有排除噪音文件
- diff 太大，超出合理范围

---

## 9. 推荐落地顺序

建议按下面顺序推进新仓库接入：

1. 运维先确认 Runner、镜像、网络
2. Maintainer 接入 `.gitlab-ci.yml`
3. Maintainer 配 CI/CD Variables
4. 开发者补 `.ai_review/config.yml`
5. 开发者补 `.ai_review/project.md`
6. 发一个测试 MR
7. 根据实际 review 结果做微调

---

## 10. 推荐配套阅读

- [docs/gitlab-ci-templates-usage.zh-CN.md](gitlab-ci-templates-usage.zh-CN.md)
- [docs/gitlab-ci-diff-targets.zh-CN.md](gitlab-ci-diff-targets.zh-CN.md)
- [docs/review-scope-customization.zh-CN.md](review-scope-customization.zh-CN.md)
- [.ai_review/README.zh-CN.md](../.ai_review/README.zh-CN.md)
- [.ai_review/config.yml.example.zh-CN](../.ai_review/config.yml.example.zh-CN)
- [.ai_review/project.md.example.zh-CN](../.ai_review/project.md.example.zh-CN)
