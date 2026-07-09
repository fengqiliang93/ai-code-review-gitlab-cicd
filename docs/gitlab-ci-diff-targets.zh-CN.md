# GitLab CI 中如何配置 diff 比较对象

这份文档专门解释一个问题：

> 能不能在 `.gitlab-ci.yml` 里指定 `ai-code-review` 应该和哪个分支做 diff？

答案是：

- `--local` 模式：可以
- 远端 `MR --post` 模式：不可以直接改

## 1. 先说结论

### 1.1 `--local` 模式

你可以在 `.gitlab-ci.yml` 里直接指定：

```bash
ai-code-review --local --target-branch main
```

或者：

```bash
ai-code-review --local --target-branch develop
```

这时比较对象是：

- 当前 job 里的当前分支代码
- 对比 `--target-branch` 指定的目标分支

### 1.2 远端 MR 模式

如果你执行的是：

```bash
ai-code-review --project-id ... --pr-number ... --post
```

那比较对象不是由 yml 决定的，而是由 GitLab 上这个 MR 的目标分支决定的。

例如：

- `feature/login -> main`
  diff 对象就是 `main`
- `feature/login -> develop`
  diff 对象就是 `develop`

所以：

- `MR 模式` 能决定“审查哪个 MR”
- 不能在 yml 里强行改成“明明 MR 指向 main，却按 develop 做比较”

## 2. 为什么只有 `--local` 模式能改 diff 对象

因为 `--local` 模式不依赖 GitLab 上的 MR 记录。

它的执行方式是：

1. GitLab Runner 启动 CI 容器
2. 容器里 checkout 当前分支代码
3. job 里执行 `git fetch origin <目标分支>`
4. 执行 `ai-code-review --local --target-branch <目标分支>`
5. 工具直接在容器里的 git 仓库中计算 diff

这时比较对象完全由你自己传入的 `--target-branch` 决定。

## 3. 本文提供的模板

### 3.1 固定和 `main` 比较

文件：

- [`examples/gitlab-ci/local-diff-target-main.gitlab-ci.yml`](../examples/gitlab-ci/local-diff-target-main.gitlab-ci.yml)

适用场景：

- 默认分支就是 `main`
- 所有功能分支都希望统一对比 `main`
- 最简单、最稳妥

### 3.2 固定和 `develop` 比较

文件：

- [`examples/gitlab-ci/local-diff-target-develop.gitlab-ci.yml`](../examples/gitlab-ci/local-diff-target-develop.gitlab-ci.yml)

适用场景：

- 你们团队使用 `develop` 作为集成分支
- 功能分支不是直接并到 `main`
- 希望 review 以 `develop` 为基线

### 3.3 按分支名动态切换比较对象

文件：

- [`examples/gitlab-ci/local-diff-target-dynamic.gitlab-ci.yml`](../examples/gitlab-ci/local-diff-target-dynamic.gitlab-ci.yml)

示例规则：

- `release/*` 分支对比 `main`
- `feature/*` 分支对比 `develop`
- 其他分支默认对比 `main`

适用场景：

- 团队分支规范较明确
- 不同类型分支需要不同评审基线
- 希望在一个模板里兼容多种开发流

### 3.4 只审查“本次 push 新增的内容”

文件：

- [`examples/gitlab-ci/local-diff-this-push-only.gitlab-ci.yml`](../examples/gitlab-ci/local-diff-this-push-only.gitlab-ci.yml)

适用场景：

- 你不想看“整个功能分支相对 main/develop 的所有改动”
- 你只想看“这一次 push 带来的新增变化”
- 你在频繁提交时，希望每次 push 都看到一份更聚焦的 review

实现方式：

- 优先使用 `CI_COMMIT_BEFORE_SHA` 作为比较对象
- 实际效果接近于审查：
  `CI_COMMIT_BEFORE_SHA .. CI_COMMIT_SHA`
- 如果是新分支第一次 push，或者 `CI_COMMIT_BEFORE_SHA` 不可用，则退化为和默认分支比较

## 4. 什么时候不建议用 `--local`

如果你的真实目标是：

- 审查结果直接写回 GitLab MR 评论区
- 完全以 GitLab MR 记录为准

那更建议使用远端 MR 模式，而不是 `--local` 模式。

因为 `--local` 模式的结果通常是：

- 输出到终端
- 输出到文件
- 保存为 artifact

它天然不是“MR 评论回写模式”。

## 5. 什么时候适合用 `--local`

以下情况非常适合：

- 你想测试提示词或模型效果
- 你还没创建 MR，但想先看 review 结果
- 你希望每次 `push` 都先自动出一份审查报告
- 你需要明确控制比较基线，比如固定对比 `develop`

## 6. 推荐选择

如果你是第一次用 `--local` 模式，建议优先使用：

- `local-diff-target-main.gitlab-ci.yml`

如果你们是 Git Flow 或类似流程，建议用：

- `local-diff-target-develop.gitlab-ci.yml`

如果你们分支命名规范比较稳定，建议用：

- `local-diff-target-dynamic.gitlab-ci.yml`

如果你想把 review 粒度缩小到“只看本次 push 的新增内容”，建议用：

- `local-diff-this-push-only.gitlab-ci.yml`
