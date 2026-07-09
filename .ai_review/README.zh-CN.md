# `.ai_review` 目录说明（中文）

这份文档是给“业务工程仓库接入 `ai-code-review`”时使用的。

它主要解释 3 个问题：

1. `.ai_review/` 目录里应该放什么
2. 每个文件分别负责什么
3. 这些文件应该由谁维护、什么时候改

---

## 1. `.ai_review/` 目录是干什么的

你可以把 `.ai_review/` 理解成：

> 这个工程仓库专门给 `ai-code-review` 提供“项目级审查配置和上下文”的地方。

它和 `.gitlab-ci.yml` 的区别是：

- `.gitlab-ci.yml`
  负责“怎么触发 review、在哪个镜像里跑、什么时候跑”

- `.ai_review/config.yml`
  负责“review 的范围和行为怎么定”

- `.ai_review/project.md`
  负责“告诉 AI 这个项目到底是什么、哪些地方最重要”

---

## 2. 推荐目录结构

建议每个接入 `ai-code-review` 的业务仓库至少准备：

```text
.gitlab-ci.yml
.ai_review/
  config.yml
  project.md
```

如果你还没有正式文件，可以先从模板复制：

```text
.ai_review/config.yml.example.zh-CN
.ai_review/project.md.example.zh-CN
```

---

## 3. `config.yml` 负责什么

`config.yml` 主要负责：

- 定义 review 范围
- 控制 review 行为
- 配置上下文开关
- 配置 skip review 规则

### 常见内容

例如：

- `platform_provider`
- `gitlab_url`
- `ai_provider`
- `ai_model`
- `openai_base_url`
- `max_files`
- `exclude_patterns`
- `include_mr_summary`
- `skip_review`

### 你可以把它理解成

> “这个项目希望 AI 怎么 review”

### 适合放在 `config.yml` 里的东西

- 哪些文件不值得 review
- 是否跳过纯文档改动
- 是否输出 MR Summary
- review 范围限制
- 默认项目上下文路径

### 不建议放在 `config.yml` 里的东西

- `GITLAB_TOKEN`
- `AI_API_KEY`
- 其他敏感密钥

这些应优先放在：

- GitLab CI/CD Variables
- 或本地环境变量

对应中文模板：

- [config.yml.example.zh-CN](config.yml.example.zh-CN)

---

## 4. `project.md` 负责什么

`project.md` 主要负责：

- 描述项目背景
- 告诉 AI 哪些模块最关键
- 告诉 AI 哪些风险要重点盯
- 告诉 AI 团队有哪些约束和隐含规则

### 它不是配置文件

它更像是：

> “给 AI reviewer 的项目说明书”

### 适合写进 `project.md` 的内容

- 项目是干什么的
- 核心业务链路是什么
- 哪些目录 / 模块最重要
- 哪些地方风险高
- 哪些安全要求必须遵守
- 哪些性能约束要特别关注
- 哪些改动必须补测试

### 它的价值很高

如果没有 `project.md`，AI 通常只能做通用审查。  
如果有一份写得好的 `project.md`，它更容易：

- 少提无关建议
- 多提真正关键的问题
- 更符合你们项目的真实风险点

对应中文模板：

- [project.md.example.zh-CN](project.md.example.zh-CN)

---

## 5. 这两个文件应该谁来维护

### 5.1 `config.yml`

更适合这些人维护：

- 项目 Maintainer
- 负责 CI / 质量流程的人
- 对 review 成本、噪音、触发规则比较敏感的人

因为它影响的是：

- review 规则
- review 范围
- review 成本
- 是否跳过某些变更

### 5.2 `project.md`

更适合这些人维护：

- 核心开发
- 架构负责人
- 了解业务风险的人

因为它影响的是：

- AI 对项目的理解
- AI 会优先关注什么
- AI 会不会漏掉你们最在意的问题

---

## 6. 什么时候需要改这两个文件

### 6.1 什么时候改 `config.yml`

典型场景：

- 你发现 AI 总在 review lock 文件、生成文件
- 你想减少噪音文件
- 你想开启 / 关闭 doc-only 跳过
- 你想缩小 review 成本
- 你换了模型或网关地址

### 6.2 什么时候改 `project.md`

典型场景：

- 项目架构发生变化
- 新增了核心模块
- 某类风险最近反复出问题
- 团队对安全 / 测试 / 性能要求变了
- 你希望 AI 更关注某个业务链路

---

## 7. 推荐复制流程

如果你现在要把 `ai-code-review` 接到一个新工程仓库，建议这样做：

1. 复制 `config.yml` 模板为业务仓库中的 `.ai_review/config.yml`
2. 复制 `project.md` 模板为业务仓库中的 `.ai_review/project.md`
3. 先只填写最关键的部分：
   - `config.yml`：网关、模型、排除规则
   - `project.md`：项目用途、关键模块、review 重点、高风险区域
4. 跑通一次 MR review
5. 根据实际评论效果继续补充

---

## 8. 最小可用建议

如果你不想一开始写太多，最小建议是：

### `config.yml`

至少先填：

- `platform_provider`
- `gitlab_url`
- `ai_provider`
- `ai_model`
- `openai_base_url`
- `exclude_patterns`

### `project.md`

至少先填：

- 项目用途
- 关键模块
- review 重点
- 高风险区域

---

## 9. 一句话分工

你可以这样记：

- `.gitlab-ci.yml`
  决定“什么时候跑 review”

- `.ai_review/config.yml`
  决定“review 怎么跑”

- `.ai_review/project.md`
  决定“AI 应该重点看什么”

---

## 10. 配套文件

- [config.yml.example.zh-CN](config.yml.example.zh-CN)
- [project.md.example.zh-CN](project.md.example.zh-CN)
- [docs/review-scope-customization.zh-CN.md](../docs/review-scope-customization.zh-CN.md)
- [docs/gitlab-ci-templates-usage.zh-CN.md](../docs/gitlab-ci-templates-usage.zh-CN.md)
