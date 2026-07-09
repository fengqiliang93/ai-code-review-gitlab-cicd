# GitLab CI 模板说明（ai-code-review）

这份文档提供 4 份可以直接复制使用的 `.gitlab-ci.yml` 示例，适合不同接入阶段和应用场景。

所有示例文件都放在：

- `examples/gitlab-ci/`

## 1. 你应该先理解的事

`ai-code-review` 在 GitLab 里主要有两种运行方式：

1. `MR 评审模式`
   作用：读取 Merge Request 的 diff，并把审查意见直接写回 MR 评论区。
   特点：最符合正常代码审查流程，也是最推荐的方式。

2. `本地变更评审模式`
   作用：在 CI 容器里比较当前分支和目标分支的代码差异，生成审查结果文件。
   特点：适合“每次 commit 都跑一次 review”，但因为没有 MR，所以默认不能直接写回 MR 评论区。

这就是为什么“每次 commit 都触发 review”的模板，需要使用 `--local`，而不是简单照搬 MR 模板。

## 2. 模板文件一览

### 2.1 `mr-review-only.gitlab-ci.yml`

适用场景：

- 第一次接入 `ai-code-review`
- 你只想在 MR 场景触发
- 不想影响现有测试、构建、部署流程

特点：

- 只在 `merge_request_event` 时运行
- 自动跑一次 review
- 也提供一个手动重跑按钮
- 审查结果直接回写到 MR 评论区

### 2.2 `full-pipeline-with-review.gitlab-ci.yml`

适用场景：

- 你要给新项目搭一套比较完整的 CI
- 既要 `test/build/deploy`，也要 `AI review`
- 需要一份可长期演进的标准模板

特点：

- 同时覆盖 `test`、`build`、`review`、`deploy`
- MR 时会跑测试、构建、AI review
- 默认分支 push 时会跑测试、构建、部署
- AI review 只在 MR 场景触发

### 2.3 `existing-test-build-plus-review.gitlab-ci.yml`

适用场景：

- 你已有一套测试和构建流水线
- 现在只想追加 `review` 阶段
- 不希望一下子重做整套 CI

特点：

- 保留常见的 `test` 和 `build`
- 把 `review` 阶段追加在后面
- 结构比完整版更轻，适合平滑接入

### 2.4 `commit-always-review.gitlab-ci.yml`

适用场景：

- 内网试运行
- 提示词调试
- 模型调试
- 希望每次 push 都有一份 review 结果

特点：

- 每次 `push` 都触发
- 使用 `--local` 模式
- 审查结果保存为流水线产物文件
- 不直接回写 MR 评论区

风险：

- token 消耗更高
- review 次数更多
- 如果团队提交频繁，流水线数量会明显增加
- 结果默认在 `artifacts` 里，不在 MR 评论区

## 3. 这些变量通常都要配

GitLab 页面路径：

```text
Project -> Settings -> CI/CD -> Variables
```

建议配置：

| 变量名 | 是否必需 | 说明 |
|---|---|---|
| `GITLAB_TOKEN` | MR 模式必需 | 用于把 review 写回 GitLab MR 评论区 |
| `AI_API_KEY` | 必需 | 你的 AI 网关或模型服务认证密钥 |
| `OPENAI_BASE_URL` | OpenAI-compatible 网关时必需 | 例如 `http://10.0.0.10:18181/v1` |
| `AI_PROVIDER` | 推荐 | 你的场景一般是 `openai` |
| `AI_MODEL` | 推荐 | 例如 `gpt-5-mini` 或你网关里的真实模型名 |
| `AI_REVIEW_IMAGE` | 推荐 | 你的自定义镜像地址 |

常见建议：

- `AI_PROVIDER`：`openai`
- `AI_REVIEW_IMAGE`：`10.100.15.9:5000/ai-code-review:compat-cpu` 或私有仓库地址
- `AI_MODEL`：改成你网关里真实可用的模型名

## 4. 本机镜像名和私有仓库镜像名的区别

如果 Runner 和你当前机器共用同一套 Docker 环境，可以直接写：

```text
10.100.15.9:5000/ai-code-review:compat-cpu
```

如果 Runner 运行在另一台机器，或者需要通过镜像仓库拉取，则应该写：

```text
registry.example.internal/ci/ai-code-review:compat-cpu
```

## 5. 如何选择模板

如果你是第一次接入，建议顺序如下：

1. 先用 `mr-review-only.gitlab-ci.yml`
2. 跑通以后，再切到 `existing-test-build-plus-review.gitlab-ci.yml`
3. 项目稳定后，再考虑 `full-pipeline-with-review.gitlab-ci.yml`
4. 只有在调试期或实验期，才使用 `commit-always-review.gitlab-ci.yml`

## 6. 重要提醒

### 6.1 MR review 模板依赖 MR 上下文

也就是说，这类模板通常要求流水线是在 `Merge Request` 场景启动的。  
如果你直接在普通 `push` 流水线里运行 `ai-code-review --post`，通常会缺少 MR 编号，导致无法正常回写评论。

### 6.2 “每次 commit 都 review”不等于“每次都写回 MR 评论区”

如果没有 MR，工具不知道该把评论发到哪里。  
所以这种模板采用的是：

```bash
ai-code-review --local --target-branch "$CI_DEFAULT_BRANCH" --output-file ...
```

然后把结果保存成 artifact。

## 7. 文件清单

- [`examples/gitlab-ci/mr-review-only.gitlab-ci.yml`](../examples/gitlab-ci/mr-review-only.gitlab-ci.yml)
- [`examples/gitlab-ci/full-pipeline-with-review.gitlab-ci.yml`](../examples/gitlab-ci/full-pipeline-with-review.gitlab-ci.yml)
- [`examples/gitlab-ci/existing-test-build-plus-review.gitlab-ci.yml`](../examples/gitlab-ci/existing-test-build-plus-review.gitlab-ci.yml)
- [`examples/gitlab-ci/commit-always-review.gitlab-ci.yml`](../examples/gitlab-ci/commit-always-review.gitlab-ci.yml)

## 8. 最后怎么用

最简单的方式是：

1. 打开你要接入的目标项目
2. 找到仓库根目录下的 `.gitlab-ci.yml`
3. 从这 4 个示例里挑一个最适合的
4. 复制进去后按你自己的镜像、模型、Runner tag 修改
5. 提交并推送
6. 去 `CI/CD -> Pipelines` 观察运行结果

如果你后续希望我再补一套“基于 `include:` 复用模板，而不是整份复制”的版本，可以继续在这套文档基础上追加，不需要推倒重来。
