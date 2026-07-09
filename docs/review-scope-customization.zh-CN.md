# ai-code-review 审查范围与定制说明（中文）

这份文档专门回答 4 个问题：

1. `ai-code-review` 默认会 review 什么
2. `ai-code-review` 默认不会 review 什么
3. 你应该如何理解它给出的评论
4. 如果你想定制 review 的范围、粒度、关注点，应该怎么配置或改动

这份文档既适合使用者，也适合维护者。

## 1. 先说结论

`ai-code-review` 不是“全仓静态扫描器”，它更像一个：

- 以 **代码变更 diff** 为核心输入
- 围绕 **bug / 安全 / 逻辑 / 性能 / 测试**
- 生成结构化审查意见
- 并可选择回写到 MR 评论区的 AI reviewer

所以它的核心特点是：

- 审查的是“这次变更”
- 不是默认审查整个仓库历史
- 更关注“改动有没有引入问题”
- 不是做完整 SAST / DAST / 单元测试替代

## 2. 默认会 review 什么

根据当前实现和 prompt 设计，它重点看以下几类内容：

### 2.1 安全问题

包括但不限于：

- 认证 / 鉴权问题
- SQL / 命令 / 模板注入
- 敏感数据泄露
- 缺少输入校验
- 不安全的默认值
- 缺少权限边界检查

### 2.2 正确性与逻辑问题

包括但不限于：

- 逻辑分支写错
- 空值 / None / null 处理缺失
- 边界条件遗漏
- 异常处理缺失
- 状态机或流程顺序错误
- 变量使用时机不对

### 2.3 性能问题

包括但不限于：

- 明显的复杂度问题
- N+1 查询
- 重复 I/O
- 不必要的全量遍历
- 大对象 / 大列表操作不合理
- 可能的热点瓶颈

### 2.4 可维护性问题

包括但不限于：

- 命名含糊
- 复杂度过高
- 重复代码
- 结构过于耦合
- 可读性差导致容易引入 bug

### 2.5 测试相关问题

包括但不限于：

- 改了关键逻辑但没补测试
- 缺少边界场景测试
- 错误路径未覆盖
- 回归风险高但没有验证手段

## 3. 默认不会 review 什么

这部分很重要，能避免你对 AI review 产生错误期待。

### 3.1 不会默认扫描整个仓库所有文件

默认是围绕：

- MR diff
- 或 `--local` 模式下的本地 diff

它不是默认全仓全量扫描。

### 3.2 不保证发现所有深层业务问题

例如：

- 业务规则只有口头约定，代码里没有体现
- 依赖外部系统的真实运行行为
- 需要线上流量数据才能判断的问题

这类问题 AI review 可能无法可靠发现。

### 3.3 不替代测试、构建、扫描工具

它不是：

- 单元测试
- 集成测试
- 类型检查器
- 漏洞扫描器
- 许可证审计工具

更准确地说，它是“代码审查意见生成器”，不是“验证器”。

### 3.4 不等于架构评审

它会对结构和设计提建议，但不等于完整架构评审。

特别是：

- 跨服务调用链
- 多系统一致性
- 部署拓扑
- 灾备 / 容量 / SLA

这类问题仍然需要人工评估。

## 4. 它的评论结构怎么理解

当前结构化输出模型定义在：

- [src/ai_code_review/models/review.py](../src/ai_code_review/models/review.py)

主要包含这些部分：

### 4.1 Summary

高层摘要，告诉你：

- 这次变更大致在做什么
- 改了哪些主要模块
- 风险级别大概如何

### 4.2 General Feedback

技术性总体评价，通常聚焦：

- 逻辑
- 安全
- 性能
- 架构

### 4.3 File Reviews

按文件拆分问题，是最值得看的部分。

它会告诉你：

- 哪个文件
- 发现了什么问题
- 严重程度
- 修复建议
- 有时还会附代码示例

### 4.4 Overall Assessment / Priority Issues / Minor Suggestions

你可以这样理解：

- `Priority Issues`
  表示更值得优先处理的问题
- `Minor Suggestions`
  表示可选优化项

## 5. 问题类型和严重级别是什么意思

### 5.1 常见问题类型

当前模型支持的类型包括：

- `bug`
- `security`
- `performance`
- `logic`
- `style`
- `documentation`
- `testing`
- `architecture`
- `naming`
- `complexity`
- `suggestion`
- `other`

### 5.2 严重级别

- `critical`
  必须优先处理，通常意味着高风险或明显错误
- `major`
  应该尽快处理，存在明显问题或回归风险
- `minor`
  不是阻塞项，但建议修
- `suggestion`
  更偏优化建议，不一定必须改

## 6. 如果你想定制 review 范围，有哪几层方法

这是本文最核心的部分。

定制 review 范围，建议按影响成本从低到高分 3 层：

1. **只改 yml / CLI 参数**
2. **加项目配置文件 `.ai_review/config.yml`**
3. **改 prompt 或源码**

一般情况下，先用第 1 层和第 2 层就够了。

## 7. 第一层：不改源码，只改 yml / CLI 参数

这层适合：

- 你想快速调范围
- 你不想动仓库源码
- 你只想控制“看哪些文件、看多少内容、和谁比”

### 7.1 控制 diff 的来源

这个决定“review 到底在看什么变化”。

#### A. 远端 MR 模式

典型命令：

```bash
ai-code-review --post
```

特点：

- 审查 GitLab 上的 MR diff
- 目标分支由 MR 自己决定
- 适合正式代码审查流程

#### B. local 模式

典型命令：

```bash
ai-code-review --local --target-branch main
```

特点：

- 审查当前 CI 容器里的本地 diff
- 可以自己指定比较基线
- 更适合调试 / 预审 / push 模式

### 7.2 指定比较对象

local 模式可以直接控制比较对象：

```bash
ai-code-review --local --target-branch main
ai-code-review --local --target-branch develop
```

这会影响 review 范围：

- 当前分支 vs `main`
- 当前分支 vs `develop`

相关示例模板见：

- [examples/gitlab-ci/local-diff-target-main.gitlab-ci.yml](../examples/gitlab-ci/local-diff-target-main.gitlab-ci.yml)
- [examples/gitlab-ci/local-diff-target-develop.gitlab-ci.yml](../examples/gitlab-ci/local-diff-target-develop.gitlab-ci.yml)
- [examples/gitlab-ci/local-diff-target-dynamic.gitlab-ci.yml](../examples/gitlab-ci/local-diff-target-dynamic.gitlab-ci.yml)

### 7.3 只审查本次 push 新增内容

这属于进一步缩小范围。

思路是：

- 使用 `CI_COMMIT_BEFORE_SHA`
- 让 review 更接近“只看这次 push 带来的改动”

对应模板见：

- [examples/gitlab-ci/local-diff-this-push-only.gitlab-ci.yml](../examples/gitlab-ci/local-diff-this-push-only.gitlab-ci.yml)

### 7.4 排除某些文件或目录

如果你不想让 AI review 某些文件，可以用：

```bash
ai-code-review --exclude-files "**/*.lock" --exclude-files "docs/**" --local
```

适合排除：

- lock 文件
- 文档目录
- 生成代码
- 第三方产物
- snapshot 文件

### 7.5 禁用默认文件过滤

如果你想连 lockfile、构建产物也一起看，可以用：

```bash
ai-code-review --no-file-filtering --local
```

注意：

- 一般不建议长期打开
- 容易增加噪音和 token 消耗

### 7.6 控制最多看多少文件

```bash
ai-code-review --max-files 10 --local
```

适用场景：

- MR 很大
- 你只想先看最前面的关键改动
- 想控制成本

### 7.7 控制最多读多少 diff 字符

```bash
ai-code-review --max-chars 30000 --local
```

作用：

- 控制送给模型的总 diff 大小
- 减少 token 成本
- 避免超大改动时审查过慢

### 7.8 给语言提示

```bash
ai-code-review --language-hint "Python web API" --local
```

作用：

- 帮助模型更快进入语境
- 对多语言仓库或混合技术栈更有帮助

### 7.9 控制输出是否包含 MR Summary

```bash
ai-code-review --no-mr-summary --post
```

作用：

- 让输出更聚焦技术问题
- 减少“高层摘要”部分

它不改变“看哪些代码”，但会改变“评论重点展示范围”。

## 8. 第二层：通过 `.ai_review/config.yml` 固定项目级范围

这层适合：

- 你想把规则沉淀到仓库里
- 不想每次在 yml 里写很长参数
- 想让整个团队用统一规则

### 8.1 推荐用途

最适合配置这些：

- 排除哪些文件
- 开启 / 关闭哪些上下文
- 是否启用 skip review
- 项目上下文文件路径
- 是否显示 MR Summary

### 8.2 一个示例

```yaml
exclude_patterns:
  - "**/*.lock"
  - "docs/**"
  - "dist/**"
  - "generated/**"

include_mr_summary: false

enable_project_context: true
project_context_file: ".ai_review/project.md"

skip_review:
  enabled: true
  skip_dependency_updates: true
  skip_documentation_only: true
  skip_bot_authors: true
  skip_draft_prs: true
```

如果你希望直接复制一份更适合 GitLab + OpenAI-compatible 网关场景的中文模板，可以参考：

- [`.ai_review/config.yml.example.zh-CN`](../.ai_review/config.yml.example.zh-CN)
- [`.ai_review/project.md.example.zh-CN`](../.ai_review/project.md.example.zh-CN)

### 8.3 这份配置能解决什么

- 不 review 文档和生成文件
- 默认输出更短
- 自动加载项目上下文
- 自动跳过一些不值得 review 的变更

## 9. 第三层：通过上下文文件定制“关注点”

这层非常实用，而且通常比改 prompt 更稳。

### 9.1 项目上下文

可以通过：

- `.ai_review/project.md`
- 或 `--project-context-file`

告诉 AI：

- 项目架构约束
- 关键模块边界
- 哪些性能路径最重要
- 哪些安全规则必须遵守

### 9.2 团队上下文

可以通过：

- `--team-context-file`

告诉 AI：

- 团队统一规范
- 公司安全要求
- 代码风格底线
- 测试要求

### 9.3 这是最推荐的“软定制”方式

如果你的诉求是：

- “更关注安全”
- “更关注测试覆盖”
- “更关注数据库性能”

优先建议：

1. 不要先改源码
2. 先把这些要求写进项目上下文或团队上下文

例如你可以在 `.ai_review/project.md` 里写：

```md
## Review Focus
- All controller inputs must be validated.
- Any DB query added in hot paths must consider N+1 and index usage.
- Authentication and authorization checks are mandatory for admin APIs.
- Any retry logic must be idempotent.
- All bug fixes in payment flow must include tests.
```

这样能显著改变 AI 的关注点，而且维护成本最低。

如果你想从一个“任意工程仓库都能复制使用”的中文模板开始，可以直接参考：

- [`.ai_review/project.md.example.zh-CN`](../.ai_review/project.md.example.zh-CN)

## 10. 第四层：通过 skip review 缩小“哪些变更值得看”

这层不是直接改“看什么内容”，而是改“哪些改动根本不需要 review”。

### 10.1 默认支持的跳过逻辑

当前支持：

- 依赖升级自动跳过
- bot 作者自动跳过
- draft / WIP 自动跳过
- 可选跳过纯文档改动
- 通过关键词跳过

### 10.2 适合的场景

例如：

- 不 review 依赖机器人 PR
- 不 review 纯 README 改动
- 不 review 草稿 MR

### 10.3 一个项目级示例

```yaml
skip_review:
  enabled: true
  skip_dependency_updates: true
  skip_documentation_only: true
  skip_bot_authors: true
  skip_draft_prs: true
  keywords:
    - "[skip review]"
    - "[automated]"
```

## 11. 如果你想定制“review 的关注重点”，怎么做

这里按推荐顺序讲。

### 11.1 最推荐：改上下文文件

适合：

- 安全优先
- 测试优先
- 性能优先
- 领域规则优先

优点：

- 不改源码
- 不影响通用能力
- 可随项目持续迭代

### 11.2 次推荐：在 yml 里传参数组合

例如：

```yaml
script:
  - ai-code-review \
      --local \
      --target-branch main \
      --exclude-files "docs/**" \
      --exclude-files "**/*.lock" \
      --max-files 20 \
      --max-chars 50000 \
      --language-hint "Python FastAPI backend" \
      --output-file review-output/review.md
```

这适合快速实验。

### 11.3 最重的方式：改 prompt / 源码

当你有以下诉求时，才建议这么做：

- 想永久改变默认审查风格
- 想做“安全优先 reviewer”
- 想更强地约束输出结构
- 想新增问题分类

## 12. 如果要改 prompt，改哪里

最关键的文件是：

- [src/ai_code_review/utils/prompts.py](../src/ai_code_review/utils/prompts.py)

这里控制的是：

- 系统 prompt
- review 优先级
- 评论语气
- 输出结构引导
- few-shot 示例

### 12.1 你能怎么改

例如：

- 把安全放到更高优先级
- 明确要求更重视测试缺口
- 增加对某类风险的重点描述

### 12.2 一个典型方向

把 prompt 里的“Review Priorities”改得更明确，例如：

- 对支付 / 订单路径更重视幂等性
- 对管理后台更重视鉴权
- 对数据导出功能更重视隐私泄露

## 13. 如果要改输出结构，改哪里

关键文件是：

- [src/ai_code_review/models/review.py](../src/ai_code_review/models/review.py)

这里定义了：

- 问题类型
- 严重级别
- 文件级 review 结构
- 总体 summary 结构

如果你想：

- 新增问题分类
- 增加某个字段
- 强化某些输出项

通常需要改这里。

## 14. 如果要改“渲染出来长什么样”，改哪里

关键模板文件：

- [src/ai_code_review/utils/review_templates/remote_review.md.j2](../src/ai_code_review/utils/review_templates/remote_review.md.j2)
- [src/ai_code_review/utils/review_templates/local_review.md.j2](../src/ai_code_review/utils/review_templates/local_review.md.j2)

这些文件控制：

- MR 评论长什么样
- local markdown 文件长什么样
- 哪些部分折叠显示

注意：

- 改这里不会改变 AI 看什么
- 只会改变“结果怎么展示”

## 15. 给你一个定制范围的实用决策顺序

如果你准备开始定制 review 范围，建议按这个顺序来：

1. 先决定是 `MR 模式` 还是 `local 模式`
2. 再决定 diff 比较基线
3. 再用 `exclude-files / max-files / max-chars` 收紧范围
4. 再用项目上下文 / 团队上下文强调重点
5. 只有还不够时，再考虑改 `.ai_review/config.yml`
6. 最后才考虑改 prompt 或源码

## 16. 推荐实践

### 16.1 对初学者

建议先做这 3 件事：

1. 用现成模板跑通
2. 增加 `.ai_review/project.md`
3. 用 `--exclude-files` 排除噪音文件

### 16.2 对运维 / 平台同学

建议重点控制：

- 镜像
- Runner
- CI/CD Variables
- config 文件
- 输出 artifact / MR 评论可见性

### 16.3 对高级使用者

建议优先使用：

- `project context`
- `team context`
- `.ai_review/config.yml`

除非你明确知道为什么要改 prompt，否则不建议一上来就改源码。

## 17. 配套阅读

- [`.ai_review/config.yml.example.zh-CN`](../.ai_review/config.yml.example.zh-CN)
- [`.ai_review/project.md.example.zh-CN`](../.ai_review/project.md.example.zh-CN)
- [docs/gitlab-ci-templates-usage.zh-CN.md](gitlab-ci-templates-usage.zh-CN.md)
- [docs/gitlab-ci-diff-targets.zh-CN.md](gitlab-ci-diff-targets.zh-CN.md)
- [docs/gitlab-project-runner-setup.zh-CN.md](gitlab-project-runner-setup.zh-CN.md)
- [docs/user-guide.md](user-guide.md)
- [docs/developer-guide.md](developer-guide.md)
