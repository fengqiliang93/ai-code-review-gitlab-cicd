# GitLab 接入 ai-code-review 截图占位版

这份文档用于做“图文并茂”的最终交付版。

用法：

- 按章节把你自己 GitLab 页面截图贴进来
- 每个截图位都已经预留说明文字
- 不需要改整体结构，只要补图即可

建议截图规范：

- 用红框标出关键按钮
- 用编号标出点击顺序
- 截图里尽量保留页面路径和项目名
- 避免把真实 Token、密钥、邮箱暴露在图里

关联文档：

- [`docs/gitlab-project-runner-setup.zh-CN.md`](docs/gitlab-project-runner-setup.zh-CN.md)
- [`docs/gitlab-admin-handoff-template.zh-CN.md`](docs/gitlab-admin-handoff-template.zh-CN.md)
- [`docs/gitlab-project-runner-setup.zh-CN.sop.md`](docs/gitlab-project-runner-setup.zh-CN.sop.md)

---

## 第 1 章：整体流程图

建议插入一张总览图，说明从 `push` 到 MR 评论回写的完整链路。

```text
开发者 push 分支
  -> 创建 MR
  -> GitLab Pipeline
  -> Runner 执行 ai-code-review
  -> 调 AI 网关
  -> 评论写回 MR
```

**截图占位：整体流程图**

> 在这里插入你的流程图截图

说明：

- 这张图用于给小白建立整体认识
- 推荐标出 GitLab、Runner、AI 网关三者关系

---

## 第 2 章：确认项目权限

说明文字：

- 先确认你是不是项目 `Maintainer`
- 如果不是，则需要项目管理员协助

**截图占位：项目成员权限页面**

> 在这里插入 `Project -> Manage -> Members` 或等效页面截图

建议标注：

- 你的账号
- 当前角色
- `Maintainer` 或 `Owner` 所在位置

---

## 第 3 章：创建 Project Runner

页面路径：

```text
Project -> Settings -> CI/CD -> Runners
```

操作说明：

1. 进入项目
2. 点击 `Settings`
3. 点击 `CI/CD`
4. 找到 `Runners`
5. 点击 `Create project runner`

**截图占位：进入 Runners 页面**

> 在这里插入 `Settings -> CI/CD -> Runners` 页面截图

建议标注：

- `Settings`
- `CI/CD`
- `Runners`

**截图占位：Create project runner 按钮**

> 在这里插入 `Create project runner` 按钮截图

建议标注：

- 按钮位置
- 如果按钮不存在，也应截图说明

**截图占位：Runner token 页面**

> 在这里插入创建完成后的 token 页面截图

建议标注：

- `glrt-...` token 所在位置
- 提醒不要把真实 token 发到公开群聊

---

## 第 4 章：创建 Project Access Token

页面路径：

```text
Project -> Settings -> Access tokens
```

操作说明：

1. 进入项目
2. 点击 `Settings`
3. 点击 `Access tokens`
4. 填写名称、角色、Scope
5. 创建 token

建议配置：

- Name: `ai-code-review-bot`
- Role: `Maintainer`
- Scope: `api`

**截图占位：Access tokens 页面**

> 在这里插入 `Settings -> Access tokens` 页面截图

建议标注：

- `Access tokens`
- 新建按钮

**截图占位：Access token 配置表单**

> 在这里插入 token 创建表单截图

建议标注：

- Name
- Role
- Scope

---

## 第 5 章：配置 CI/CD Variables

页面路径：

```text
Project -> Settings -> CI/CD -> Variables
```

至少要配置：

| 变量名 | 说明 |
|---|---|
| `GITLAB_TOKEN` | GitLab 项目 Token |
| `AI_API_KEY` | AI 网关 Key |
| `OPENAI_BASE_URL` | AI 网关地址 |
| `AI_MODEL` | 模型名 |
| `AI_REVIEW_IMAGE` | 可选镜像覆盖 |

**截图占位：Variables 页面**

> 在这里插入 `Settings -> CI/CD -> Variables` 页面截图

建议标注：

- `Variables`
- `Add variable`

**截图占位：新增变量表单**

> 在这里插入添加变量的弹窗或页面截图

建议标注：

- Key
- Value
- `Masked`
- `Protected`

---

## 第 6 章：Runner 机器启动 gitlab-runner

说明文字：

- 这一部分通常不是 GitLab 页面截图，而是终端截图
- 主要给实施人看

执行命令：

```bash
mkdir -p /srv/gitlab-runner/config

docker run -d \
  --name gitlab-runner \
  --restart always \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  gitlab/gitlab-runner:latest
```

**截图占位：Runner 容器启动终端**

> 在这里插入启动 `gitlab-runner` 的终端截图

建议标注：

- 命令
- 容器 ID

---

## 第 7 章：注册 Runner

执行命令：

```bash
export GITLAB_URL=https://gitlab.example.com
export RUNNER_AUTHENTICATION_TOKEN=glrt-xxxxxxxxxxxxxxxx
bash deploy/gitlab/register-runner.sh
```

**截图占位：Runner 注册终端**

> 在这里插入 Runner 注册成功的终端截图

建议标注：

- GitLab URL
- `glrt-...` token 使用位置
- `pull_policy = ["if-not-present"]` 通过模板注入
- 离线环境的 helper image 配置位置

**截图占位：GitLab 中 Runner online 状态**

> 在这里插入 GitLab 中显示 Runner `online` 的页面截图

建议标注：

- Runner 名称
- `online`

---

## 第 8 章：修改 `.gitlab-ci.yml`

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

**截图占位：仓库中的 `.gitlab-ci.yml` 改动**

> 在这里插入 MR 或编辑器里 `.gitlab-ci.yml` 的截图

建议标注：

- `include`
- `workflow.rules`
- `merge_request_event`

---

## 第 9 章：创建测试 MR

说明文字：

1. 新建测试分支
2. 提交小改动
3. push 到远端
4. 在 GitLab 页面创建 MR

**截图占位：Create merge request 按钮**

> 在这里插入 GitLab 的 `Create merge request` 按钮截图

建议标注：

- Source branch
- Target branch
- `Create merge request`

**截图占位：MR 创建页面**

> 在这里插入创建 MR 表单截图

建议标注：

- 标题
- 源分支
- 目标分支

---

## 第 10 章：查看 Pipeline

页面路径：

```text
Project -> CI/CD -> Pipelines
```

预期：

- `mr-auto-review` 自动运行
- `mr-manual-review` 可手动点击

**截图占位：Pipelines 列表页**

> 在这里插入 Pipelines 页面截图

建议标注：

- 当前 Pipeline
- 状态

**截图占位：Job 列表页**

> 在这里插入具体 Pipeline 的 job 列表截图

建议标注：

- `mr-auto-review`
- `mr-manual-review`

---

## 第 11 章：查看 MR 评论结果

页面路径：

```text
Project -> Merge Requests -> 进入 MR -> Overview
```

预期：

- AI 审查意见出现在 MR 评论区

**截图占位：MR 评论区**

> 在这里插入 MR Overview 中 AI 评论的截图

建议标注：

- 评论标题
- 评论正文
- 评论作者

---

## 第 12 章：故障排查截图位

### 场景 A：没有 `Create project runner`

**截图占位**

> 在这里插入“没有创建按钮”的页面截图

说明：

- 用于和管理员确认是否权限不足或功能被禁用

### 场景 B：Runner offline

**截图占位**

> 在这里插入 Runner 显示 `offline` 的截图

说明：

- 用于排查 Runner 注册或网络问题

### 场景 C：Review job 失败

**截图占位**

> 在这里插入 job trace 截图

说明：

- 最好把报错位置框出来

---

## 第 13 章：最终交付建议

建议最终把这份文档补成：

1. 一张整体流程图
2. 6 到 10 张关键页面截图
3. 一张 MR 评论成功截图
4. 一页常见故障截图

这样就能形成一份真正适合小白阅读的“图文并茂版接入手册”。
