# GitLab CI 模板总使用说明（ai-code-review）

这份文档是 `examples/gitlab-ci/*.gitlab-ci.yml` 的总入口说明。

它面向三类人：

- 第一次接触 GitLab CI 的初学者
- 负责接入、排障、维护流水线的运维 / 平台同学
- 已经会改 `.gitlab-ci.yml`，但想快速选模板和抄高级技巧的开发同学

## 1. 先记住 3 个判断问题

在选模板之前，先问自己这 3 个问题：

1. 你希望 review 结果写到哪里？
   - 写回 GitLab MR 评论区
   - 还是保存成 artifact 文件

2. 你希望什么时候触发？
   - 只在 MR 场景触发
   - 每次 `push` 都触发

3. 你希望 review 审查什么范围？
   - 审查“整个分支相对目标分支的差异”
   - 审查“这次 push 新增的内容”
   - 审查“GitLab 上某个已经存在的 MR”

只要把这 3 个问题想清楚，模板就很容易选。

## 2. 模板选型决策表

如果你不想先看全部说明，可以直接按下面这张表选：

| 你的目标 | 是否依赖 MR | 结果写到哪里 | 推荐模板 |
|---|---|---|---|
| 第一次把 ai-code-review 接进 GitLab | 是 | MR 评论区 | `mr-review-only.gitlab-ci.yml` |
| 已经有测试和构建流程，只想补 review | 是 | MR 评论区 | `existing-test-build-plus-review.gitlab-ci.yml` |
| 从 0 到 1 搭完整 CI | 是 | MR 评论区 | `full-pipeline-with-review.gitlab-ci.yml` |
| 每次 push 都想看到一份 review 文件 | 否 | artifact 文件 | `push-every-commit-review.gitlab-ci.yml` |
| 每次 push 都想尽量把结果写回远端 MR | 是，但要求该分支已存在打开中的 MR | MR 评论区 | `push-remote-review-if-mr-exists.gitlab-ci.yml` |
| 想统一用 `main` 作为本地 diff 基线 | 否 | artifact 文件 | `local-diff-target-main.gitlab-ci.yml` |
| 想统一用 `develop` 作为本地 diff 基线 | 否 | artifact 文件 | `local-diff-target-develop.gitlab-ci.yml` |
| 想按分支类型动态切换比较对象 | 否 | artifact 文件 | `local-diff-target-dynamic.gitlab-ci.yml` |
| 想只看“这次 push 新增的内容” | 否 | artifact 文件 | `local-diff-this-push-only.gitlab-ci.yml` |

### 2.1 给新手的最短建议

如果你完全不知道该选哪份，按这个顺序判断：

1. 如果你要把结果写回 GitLab MR 评论区，先从 `mr-review-only.gitlab-ci.yml` 开始。
2. 如果你没有 MR，只想每次 push 后先拿到一份审查报告，先用 `push-every-commit-review.gitlab-ci.yml`。
3. 如果你明确知道团队是 `develop` 流程，再考虑 `local-diff-target-develop.gitlab-ci.yml`。
4. 如果你要更细粒度，只审查本次 push，再用 `local-diff-this-push-only.gitlab-ci.yml`。

## 3. 所有模板一览

| 模板文件 | 触发时机 | 审查对象 | 输出位置 | 最适合谁 |
|---|---|---|---|---|
| `mr-review-only.gitlab-ci.yml` | MR | GitLab MR | MR 评论区 | 第一次接入的人 |
| `existing-test-build-plus-review.gitlab-ci.yml` | MR + 默认分支 push | GitLab MR | MR 评论区 | 已有流水线，想平滑加 review 的项目 |
| `full-pipeline-with-review.gitlab-ci.yml` | MR + 默认分支 push | GitLab MR | MR 评论区 | 想搭完整 CI 的新项目 |
| `commit-always-review.gitlab-ci.yml` | push | 当前分支 vs 默认分支 | artifact | 内测 / 试运行 |
| `push-every-commit-review.gitlab-ci.yml` | push | 当前分支 vs 默认分支 | artifact | 想每次 push 都看本地 diff 报告的人 |
| `push-remote-review-if-mr-exists.gitlab-ci.yml` | push | 当前分支关联的打开中 MR | MR 评论区 | 希望 push 后自动远端回写 review 的项目 |
| `local-diff-target-main.gitlab-ci.yml` | push | 当前分支 vs `main` | artifact | 统一以 `main` 为基线的团队 |
| `local-diff-target-develop.gitlab-ci.yml` | push | 当前分支 vs `develop` | artifact | 以 `develop` 为集成分支的团队 |
| `local-diff-target-dynamic.gitlab-ci.yml` | push | 按分支名动态选择目标分支 | artifact | 分支规范明确的团队 |
| `local-diff-this-push-only.gitlab-ci.yml` | push | 本次 push 新增的改动 | artifact | 想让 review 粒度更小的人 |

## 4. 一句话选型建议

### 4.1 第一次接入

优先选：

- `mr-review-only.gitlab-ci.yml`

原因：

- 最符合 GitLab 代码审查习惯
- 直接在 MR 评论区看到结果
- 最少踩坑

### 4.2 已有测试 / 构建流水线

优先选：

- `existing-test-build-plus-review.gitlab-ci.yml`

原因：

- 不需要重做整套 CI
- 只是在现有结构上补一个 `review` 阶段

### 4.3 想从 0 到 1 建完整流水线

优先选：

- `full-pipeline-with-review.gitlab-ci.yml`

原因：

- 一份模板里同时演示 `test / build / review / deploy`
- 适合当作长期模板继续演进

### 4.4 想每次 push 都有结果

有两个方向：

1. 如果你只需要“看到 review 结果文件”
   - 选 `push-every-commit-review.gitlab-ci.yml`
   - 或者 `local-diff-target-main.gitlab-ci.yml`

2. 如果你想“尽量写回远端 MR 评论区”
   - 选 `push-remote-review-if-mr-exists.gitlab-ci.yml`

## 5. 结果写到哪里，决定了你该选什么

这是最关键的分界线。

### 5.1 写回 MR 评论区

这类模板包括：

- `mr-review-only.gitlab-ci.yml`
- `existing-test-build-plus-review.gitlab-ci.yml`
- `full-pipeline-with-review.gitlab-ci.yml`
- `push-remote-review-if-mr-exists.gitlab-ci.yml`

共同点：

- 会使用 `GITLAB_TOKEN`
- 会执行 `ai-code-review --post`
- 最终结果出现在 GitLab MR 页面

适合：

- 真正的代码审查流程
- 需要团队成员在 MR 页面集中查看评论

### 5.2 保存成 artifact 文件

这类模板包括：

- `commit-always-review.gitlab-ci.yml`
- `push-every-commit-review.gitlab-ci.yml`
- `local-diff-target-main.gitlab-ci.yml`
- `local-diff-target-develop.gitlab-ci.yml`
- `local-diff-target-dynamic.gitlab-ci.yml`
- `local-diff-this-push-only.gitlab-ci.yml`

共同点：

- 基本都使用 `--local`
- 不要求 `GITLAB_TOKEN`
- 结果保存成 `review-output/*.md`

适合：

- 模型调试
- 网关调试
- 提示词调试
- 尚未创建 MR，但又想先看审查结果

## 6. 什么是 `--local`

`--local` 不是指“在你自己的电脑上运行”。

它的真实含义是：

- 在 GitLab Runner 启动出来的 CI 容器里
- 直接使用容器里 checkout 出来的 git 仓库
- 计算本地 diff
- 再让 AI 对这个 diff 做审查

所以：

- `--local` 模式看的不是 GitLab 上某个 MR 的 API 结果
- 而是容器里这份代码仓库的差异

## 7. 远端 MR 模式和 local 模式的区别

### 7.1 远端 MR 模式

典型命令：

```bash
ai-code-review --post
```

或者：

```bash
ai-code-review --project-id "$CI_PROJECT_PATH" --pr-number "$MR_IID" --post
```

特点：

- 审查对象是 GitLab 上的某个 MR
- 结果可以直接写回 MR 评论区
- 更接近真实代码审查流程

### 7.2 local 模式

典型命令：

```bash
ai-code-review --local --target-branch main --output-file review-output/result.md
```

特点：

- 审查对象是当前容器里的代码差异
- 结果一般写入文件或终端
- 更适合调试期或实验期

## 8. 接入前必须准备什么

所有模板几乎都绕不开这些准备项。

### 8.1 你要有能跑 job 的 Runner

常见要求：

- Runner 在线
- Runner 的 `tag` 要和 yml 里写的 `tags` 匹配
- Runner 能拉到你写的镜像

### 8.2 你要准备好镜像

常见值：

- 本地 Docker 环境共用时：`10.100.15.9:5000/ai-code-review:compat-cpu`
- 私有仓库拉取时：`registry.example.internal/ci/ai-code-review:compat-cpu`

### 8.3 你要准备好 CI/CD Variables

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Variables
```

常见变量：

| 变量名 | 什么时候要配 | 作用 |
|---|---|---|
| `GITLAB_TOKEN` | 远端 MR 回写模式 | 调用 GitLab API、写评论 |
| `AI_API_KEY` | 所有模式基本都要 | 调用 AI 网关或模型服务 |
| `OPENAI_BASE_URL` | OpenAI-compatible 网关时 | 指定 AI 网关地址 |
| `AI_MODEL` | 推荐 | 指定模型名 |
| `AI_REVIEW_IMAGE` | 推荐 | 指定镜像地址 |

## 9. 所有常见关键字是什么意思

这一节是给初学者和运维同学的“读 yml 词典”。

### 9.1 `stages`

作用：

- 定义流水线的大阶段顺序

例如：

```yaml
stages:
  - test
  - build
  - review
  - deploy
```

含义：

- 先跑 `test`
- 再跑 `build`
- 再跑 `review`
- 最后跑 `deploy`

### 9.2 `variables`

作用：

- 定义整个流水线共享的变量

例如：

```yaml
variables:
  AI_PROVIDER: openai
```

含义：

- 所有 job 默认都能读取到 `AI_PROVIDER=openai`

### 9.3 `workflow`

作用：

- 决定“这条流水线要不要创建”

注意：

- 它控制的是整条 pipeline 级别
- 不是单个 job 级别

### 9.4 `rules`

作用：

- 控制某个 pipeline 或 job 在什么条件下运行

最常见的用法：

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "push"'
```

含义：

- 当流水线来源是 `push` 时，这个规则成立

### 9.5 `if`

作用：

- 写布尔条件表达式

常见判断：

- `'$CI_PIPELINE_SOURCE == "push"'`
- `'$CI_PIPELINE_SOURCE == "merge_request_event"'`
- `'$CI_COMMIT_REF_NAME == $CI_DEFAULT_BRANCH'`

### 9.6 `when`

作用：

- 控制 job 以什么方式执行

常见值：

- `on_success`
  含义：前面成功时自动执行
- `manual`
  含义：需要你在 GitLab 页面手动点击
- `never`
  含义：不要运行

### 9.7 `image`

作用：

- 指定这个 job 在哪个容器镜像里执行

### 9.8 `tags`

作用：

- 让 GitLab 按 tag 匹配 Runner

如果你写了：

```yaml
tags:
  - docker
```

那只有带 `docker` tag 的 Runner 才会接这个 job。

### 9.9 `before_script`

作用：

- 在正式 `script` 之前执行的准备动作

常见用途：

- 检查变量有没有配置
- 创建输出目录
- `git fetch` 目标分支
- 打印排障信息

### 9.10 `script`

作用：

- job 的主体逻辑

对于 `ai-code-review` 来说，真正干活的命令基本都在这里。

### 9.11 `artifacts`

作用：

- 保存 job 输出文件，供你在 GitLab 页面下载查看

适用于：

- local 模式生成的 markdown 审查报告

### 9.12 `needs`

作用：

- 声明 job 之间的依赖

例如：

```yaml
needs:
  - unit-test
  - build-artifact
```

含义：

- 当前 job 要等这两个 job 准备好后再跑

### 9.13 `extends`

作用：

- 复用一个隐藏模板 job

适用于：

- 多个 review job 共用同一套镜像、变量校验、命令

## 10. 重要的 GitLab 预定义变量

这些变量在示例模板里反复出现。

### 10.1 `CI_COMMIT_REF_NAME`

含义：

- 当前流水线对应的分支名

来源：

- GitLab 在创建 job 时自动注入到 Runner 容器环境里

### 10.2 `CI_DEFAULT_BRANCH`

含义：

- 当前项目的默认分支名

通常是：

- `main`
- 或 `master`

### 10.3 `CI_COMMIT_SHA`

含义：

- 当前这次 job 对应的提交 SHA

### 10.4 `CI_COMMIT_BEFORE_SHA`

含义：

- 这次 push 之前的那个提交 SHA

用途：

- 实现“尽量只审查本次 push 新增内容”

### 10.5 `CI_MERGE_REQUEST_IID`

含义：

- 当前 MR 在项目内的编号

用途：

- 远端 MR review 模式需要靠它来定位评论目标

### 10.6 `CI_PROJECT_PATH`

含义：

- 当前项目路径

示例：

- `group/project`

## 11. 每个模板怎么改成你自己的

无论你选哪一份，几乎都要先改这些地方。

### 11.1 镜像名

把：

```yaml
AI_REVIEW_IMAGE: 10.100.15.9:5000/ai-code-review:compat-cpu
```

改成：

- 你的本地镜像名
- 或你的私有仓库地址

### 11.2 模型名

把：

```yaml
AI_MODEL: gpt-5-mini
```

改成：

- 你网关里真实支持的模型名

### 11.3 Runner tag

如果你的 Runner 没有：

```yaml
tags:
  - docker
```

对应的 tag，就要：

- 改成你自己的 tag
- 或删除整个 `tags` 段

### 11.4 默认分支

如果你的项目默认分支不是 `main`，要注意：

- 某些 local 模式模板可能写死了 `main`
- 你需要改成 `master`、`develop` 或你们自己的基线分支

## 12. 高级配置技巧

### 12.1 按分支名动态切换 diff 对象

对应模板：

- `local-diff-target-dynamic.gitlab-ci.yml`

适合：

- `release/*` 和 `feature/*` 走不同分支流

### 12.2 只审查本次 push 新增内容

对应模板：

- `local-diff-this-push-only.gitlab-ci.yml`

核心变量：

- `CI_COMMIT_BEFORE_SHA`

### 12.3 push 后自动查 MR，再远端回写评论

对应模板：

- `push-remote-review-if-mr-exists.gitlab-ci.yml`

核心思路：

1. 先通过 GitLab API 找当前分支是否已有打开中的 MR
2. 找到后拿到 `MR IID`
3. 再执行 `ai-code-review --project-id ... --pr-number ... --post`

## 13. 新手最容易犯的错

### 13.1 把 local 模式当成 MR 评论模式

错误理解：

- 以为 `--local` 也会自动往 MR 写评论

实际情况：

- `--local` 通常只输出文件或终端内容

### 13.2 Runner tag 对不上

现象：

- job 一直卡在 pending

原因：

- yml 写了 `tags`
- 但 Runner 没有对应 tag

### 13.3 镜像拉不下来

现象：

- job 一启动就失败

原因：

- `AI_REVIEW_IMAGE` 写的是本地镜像名
- 但 Runner 实际跑在另一台机器上

### 13.4 远端回写模式没配 `GITLAB_TOKEN`

现象：

- review 可以生成
- 但发不回 GitLab

原因：

- `GITLAB_TOKEN` 没有配置
- 或 token 权限不足

## 14. 推荐阅读顺序

如果你是初学者，建议按这个顺序看：

1. 先看这份总说明文档
2. 再看 `mr-review-only.gitlab-ci.yml`
3. 如果要 push 模式，再看：
   - `push-remote-review-if-mr-exists.gitlab-ci.yml`
   - 或 `local-diff-this-push-only.gitlab-ci.yml`
4. 最后再看动态分支和高级技巧

如果你是运维 / 平台同学，建议重点看：

- 第 7 节：接入前必须准备什么
- 第 8 节：关键字词典
- 第 9 节：预定义变量
- 第 12 节：常见错误

如果你是会改 CI 的开发同学，建议重点看：

- 第 10 节：哪些地方必须改
- 第 11 节：高级配置技巧

## 15. 配套文件清单

- [docs/gitlab-ci-templates.zh-CN.md](gitlab-ci-templates.zh-CN.md)
- [docs/gitlab-ci-diff-targets.zh-CN.md](gitlab-ci-diff-targets.zh-CN.md)
- [examples/gitlab-ci/mr-review-only.gitlab-ci.yml](../examples/gitlab-ci/mr-review-only.gitlab-ci.yml)
- [examples/gitlab-ci/existing-test-build-plus-review.gitlab-ci.yml](../examples/gitlab-ci/existing-test-build-plus-review.gitlab-ci.yml)
- [examples/gitlab-ci/full-pipeline-with-review.gitlab-ci.yml](../examples/gitlab-ci/full-pipeline-with-review.gitlab-ci.yml)
- [examples/gitlab-ci/commit-always-review.gitlab-ci.yml](../examples/gitlab-ci/commit-always-review.gitlab-ci.yml)
- [examples/gitlab-ci/push-every-commit-review.gitlab-ci.yml](../examples/gitlab-ci/push-every-commit-review.gitlab-ci.yml)
- [examples/gitlab-ci/push-remote-review-if-mr-exists.gitlab-ci.yml](../examples/gitlab-ci/push-remote-review-if-mr-exists.gitlab-ci.yml)
- [examples/gitlab-ci/local-diff-target-main.gitlab-ci.yml](../examples/gitlab-ci/local-diff-target-main.gitlab-ci.yml)
- [examples/gitlab-ci/local-diff-target-develop.gitlab-ci.yml](../examples/gitlab-ci/local-diff-target-develop.gitlab-ci.yml)
- [examples/gitlab-ci/local-diff-target-dynamic.gitlab-ci.yml](../examples/gitlab-ci/local-diff-target-dynamic.gitlab-ci.yml)
- [examples/gitlab-ci/local-diff-this-push-only.gitlab-ci.yml](../examples/gitlab-ci/local-diff-this-push-only.gitlab-ci.yml)
