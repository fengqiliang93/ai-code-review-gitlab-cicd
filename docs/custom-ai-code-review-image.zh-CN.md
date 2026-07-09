# 自定义 ai-code-review 镜像打包与接入说明

这份文档适用于下面这种情况：

- 你已经在本地修复了 `ai-code-review` 代码
- 例如修了请求头、网关兼容、结构化输出兼容之类的问题
- 你不能继续使用默认的官方镜像
- 你需要把“你自己修过的代码”打成镜像，并让 GitLab Pipeline 用这个镜像

## 1. 为什么必须自己打镜像

`ai-code-review` 在 GitLab CI 中的运行方式是：

```text
GitLab Pipeline
  -> GitLab Runner
  -> 拉起 AI_REVIEW_IMAGE 容器
  -> 容器内执行 ai-code-review --post
```

所以真正决定运行代码版本的是：

- `AI_REVIEW_IMAGE` 指向的镜像

不是：

- 你本地仓库有没有改代码
- 也不是 GitLab 分支里有没有最新 commit

如果镜像不重建，CI 跑的仍然是旧逻辑。

## 2. 什么时候应该打自定义镜像

只要满足下面任一条件，就应该打自己的镜像：

- 你改了 `src/` 下的业务代码
- 你修了 OpenAI-compatible 网关兼容问题
- 你修了请求头、超时、重试、结构化输出等问题
- 你本地验证通过，但 GitLab CI 仍然表现得像旧版本

## 3. 推荐命名方式

建议不要长期复用官方 `latest` 含义不明的标签。

推荐使用自己的明确标签，例如：

```text
10.100.15.9:5000/ai-code-review:compat-cpu
ai-code-review:2026-07-07
registry.example.internal/ci/ai-code-review:compat-cpu
registry.example.internal/ci/ai-code-review:2026-07-07
```

如果只是局域网 Runner 本机使用，本地标签就够了：

```text
10.100.15.9:5000/ai-code-review:compat-cpu
```

## 4. 构建前准备

在仓库根目录确认下面文件存在：

- `Containerfile.compat`
- `pyproject.toml`
- `uv.lock`
- `src/`

本项目的业务镜像构建文件是：

- [`Containerfile.compat`](../Containerfile.compat)

## 5. 直接构建自定义镜像

在仓库根目录执行：

```bash
docker build \
  -f Containerfile.compat \
  -t 10.100.15.9:5000/ai-code-review:compat-cpu .
```

如果你还想顺手打一个更接近生产使用的标签：

```bash
docker build \
  -f Containerfile.compat \
  -t 10.100.15.9:5000/ai-code-review:compat-cpu \
  -t registry.example.internal/ci/ai-code-review:compat-cpu .
```

## 6. 验证镜像是否可用

### 6.1 检查镜像是否存在

```bash
docker images | grep ai-code-review
```

### 6.2 运行帮助命令

```bash
docker run --rm 10.100.15.9:5000/ai-code-review:compat-cpu ai-code-review --help
```

如果能正常输出帮助信息，说明镜像基础可用。

### 6.3 可选：做一次最小健康验证

如果你希望进一步验证：

```bash
docker run --rm \
  -e AI_PROVIDER=openai \
  -e AI_API_KEY=your_key \
  -e OPENAI_BASE_URL=http://your-gateway/v1 \
  10.100.15.9:5000/ai-code-review:compat-cpu \
  ai-code-review --help
```

这一步主要确认：

- 容器能启动
- 命令可执行
- 基础依赖完整

## 7. 如何让 GitLab Pipeline 使用你的镜像

### 方式 A：用本地 Runner 机器上的本地镜像

如果你的 Runner 与 GitLab 在同一局域网，而且 job 运行就在这台 Runner 机器上，你可以直接把 GitLab CI 变量改成：

```text
AI_REVIEW_IMAGE=10.100.15.9:5000/ai-code-review:compat-cpu
```

前提：

- 这个镜像已经存在于 Runner 机器本地
- Runner 使用 Docker executor
- Runner 不会强制拉公网镜像覆盖本地标签

### 方式 B：用私有镜像仓库

如果你有内网 Harbor 或其他镜像仓库，建议推送后再引用：

```text
registry.example.internal/ci/ai-code-review:compat-cpu
```

然后把 GitLab CI 变量设成：

```text
AI_REVIEW_IMAGE=registry.example.internal/ci/ai-code-review:compat-cpu
```

### 方式 C：临时替换官方路径标签

如果你为了兼容现有模板，也可以把镜像直接打成当前模板默认引用的地址：

```text
10.100.15.9:5000/ai-code-review:compat-cpu
```

这适合当前局域网环境长期使用，因为默认 yml 模板已经统一指向这个地址。

## 8. GitLab 项目里要改什么

在 GitLab 项目中，进入：

```text
Project -> Settings -> CI/CD -> Variables
```

把：

```text
AI_REVIEW_IMAGE
```

改成你的镜像，例如：

```text
AI_REVIEW_IMAGE=10.100.15.9:5000/ai-code-review:compat-cpu
```

或者：

```text
AI_REVIEW_IMAGE=registry.example.internal/ci/ai-code-review:compat-cpu
```

## 9. 完整推荐流程

推荐你按下面顺序做：

1. 本地修复代码
2. 跑本地测试
3. 构建自定义 `ai-code-review` 镜像
4. 运行 `ai-code-review --help` 做镜像烟雾测试
5. 将 `AI_REVIEW_IMAGE` 指向你的自定义镜像
6. 重试 `mr-auto-review`
7. 检查 MR 是否成功收到评论

## 10. 常见问题

### 10.1 本地代码已经修复，为什么 GitLab 还是跑旧逻辑

原因通常是：

- CI 用的还是旧镜像

处理：

- 重新构建镜像
- 更新 `AI_REVIEW_IMAGE`
- retry 对应 Review Job

### 10.2 我已经重建镜像，为什么 Runner 还像在跑旧镜像

可能原因：

- Runner 节点上有旧镜像缓存
- 你构建镜像的机器和 Runner 真正执行 job 的机器不是同一台
- `AI_REVIEW_IMAGE` 没改对

### 10.3 我是不是还要重建 `python312-uv` 镜像

只有在你改动涉及：

- 测试依赖
- Python 基础环境
- `uv sync --all-extras`
- `type-check` / `security-scan` / `unit-tests`

时才需要。

如果你只是修了 `ai-code-review` 本身的运行逻辑，例如请求头兼容问题，重点是重建：

- `ai-code-review` 审查镜像

不是 `python312-uv` 镜像。

## 11. 最小操作清单

```bash
# 1. 构建自定义镜像
docker build -f Containerfile.compat -t 10.100.15.9:5000/ai-code-review:compat-cpu .

# 2. 验证镜像可执行
docker run --rm 10.100.15.9:5000/ai-code-review:compat-cpu ai-code-review --help

# 3. 到 GitLab 项目里把变量改成：
# AI_REVIEW_IMAGE=10.100.15.9:5000/ai-code-review:compat-cpu

# 4. 重试 mr-auto-review 或新开一个 MR 触发
```
