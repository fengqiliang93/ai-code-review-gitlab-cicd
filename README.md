# AI Code Review

AI-powered code review tool with **3 powerful use cases**:

- 🤖 **CI Integration** - Automated reviews in your CI/CD pipeline (GitLab or GitHub)
- 🔍 **Local Reviews** - Review your local changes before committing
- 🌐 **Remote Reviews** - Analyze existing MRs/PRs from the terminal

## 📑 Table of Contents

- [🚀 Primary Use Case: CI/CD Integration](#-primary-use-case-cicd-integration)
- [⚙️ Secondary Use Cases](#️-secondary-use-cases)
  - [Local Usage (Container)](#local-usage-container)
  - [Local Usage (CLI Tool)](#local-usage-cli-tool)
  - [Remote Reviews](#remote-reviews)
- [🔧 Configuration](#-configuration)
- [⚡ Smart Skip Review](#-smart-skip-review)
- [For Developers](#for-developers)
- [📁 Project Context: The Highest-Impact Improvement You Can Make](#-project-context-the-highest-impact-improvement-you-can-make)
- [🔧 Common Issues](#-common-issues)
- [📖 Documentation](#-documentation)
- [🤖 AI Tools Disclaimer](#-ai-tools-disclaimer)
- [📄 License](#-license)
- [👥 Author](#-author)

## 🚀 Primary Use Case: CI/CD Integration

This is the primary and recommended way to use the AI Code Review tool.

### GitLab CI

This example uses `include: - local:` and is intended for this repository or for repositories that vendor the template at the same path.

Add to `.gitlab-ci.yml`:
```yaml
include:
  - local: templates/gitlab/ai-review.yml

stages:
  - test
  - review

variables:
  AI_REVIEW_IMAGE: 10.100.15.9:5000/ai-code-review:compat-cpu
  AI_PROVIDER: openai
  AI_MODEL: gpt-5-mini
```

Set these GitLab CI/CD variables for the job: `GITLAB_TOKEN`, `AI_API_KEY`, and `OPENAI_BASE_URL`.

The reusable template creates both `mr-auto-review` and `mr-manual-review`, so teams can keep automatic MR reviews while still supporting one-click reruns from the GitLab UI.

### Self-Hosted GitLab (Docker Compose)

This repository includes a single-host GitLab CE and GitLab Runner deployment in `deploy/gitlab/`.

1. Copy `deploy/gitlab/.env.example` to `deploy/gitlab/.env`
2. Start GitLab and Runner with `docker compose`
3. Build and push `10.100.15.9:5000/ai-code-review:compat-cpu` from `Containerfile.compat`
4. Build `ai-code-review/python312-uv:local` from `deploy/gitlab/Dockerfile.python312-uv`
5. Mirror the matching `gitlab-runner-helper` image first if the runner machine is offline
6. Register a runner with a `glrt-...` authentication token
7. Set `GITLAB_TOKEN`, `AI_API_KEY`, and `OPENAI_BASE_URL` in GitLab CI/CD variables
8. Reuse `templates/gitlab/ai-review.yml` in MR pipelines

For the full operator workflow and downstream-project instructions, see `docs/gitlab-compose.md`. The `deploy/gitlab/README.md` file is the colocated quick reference for the deployment assets.

### GitHub Actions

Add to `.github/workflows/ai-review.yml`:
```yaml
name: AI Code Review
on:
  pull_request:
    types: [opened, synchronize]

jobs:
  ai-review:
    runs-on: ubuntu-latest
    if: github.event_name == 'pull_request'
    continue-on-error: true
    permissions:
      contents: read
      pull-requests: write
    container:
      image: 10.100.15.9:5000/ai-code-review:compat-cpu
    steps:
      - name: Run AI Review
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          AI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
        run: ai-code-review --pr-number ${{ github.event.pull_request.number }} --post
```

### Forgejo Actions

Add to `.forgejo/workflows/ai-review.yml`:
```yaml
name: AI Code Review
on:
  pull_request:
    types: [opened, synchronize]

jobs:
  ai-review:
    runs-on: codeberg-tiny  # adjust for non-codeberg instances
    continue-on-error: true
    permissions:
      contents: read
      pull-requests: write
    container:
      image: 10.100.15.9:5000/ai-code-review:compat-cpu
    steps:
      - name: Run AI Review
        env:
          AI_API_KEY: ${{ secrets.GEMINI_API_KEY }}  # set in Forgejo Actions secrets
        run: ai-code-review --pr-number ${{ github.event.pull_request.number }} --post
```

## ⚙️ Secondary Use Cases

### Local Usage (Container)

This is the recommended way to use the tool locally, as it doesn't require any installation on your system.

```bash
# Review local changes
podman run -it --rm -v .:/app -w /app \
       10.100.15.9:5000/ai-code-review:compat-cpu \
       ai-code-review --local

# Review a remote MR
podman run -it --rm -e GITLAB_TOKEN=$GITLAB_TOKEN -e AI_API_KEY=$AI_API_KEY \
       10.100.15.9:5000/ai-code-review:compat-cpu \
       ai-code-review group/project 123
```

> **Note**: You can use `docker` instead of `podman` and the command should work the same.

### Local Usage (CLI Tool)

This is a good option if you have Python installed and want to use the tool as a CLI command.

> **Note on package vs. command name:** The package is registered on PyPI as `ai-code-review-cli`, but for ease of use, the command to execute remains `ai-code-review`.

`pipx` is a more mature and well-known tool for the same purpose. It handles the package vs. command name difference automatically.

```bash
# Install pipx
pip install pipx
pipx ensurepath

# Install the package
pipx install ai-code-review-cli

# Run the command
ai-code-review --local
```

### Remote Reviews

You can also analyze existing MRs/PRs from your terminal.

```bash
# GitLab MR
ai-code-review group/project 123

# GitHub PR
ai-code-review --platform-provider github owner/repo 456

# Save to file
ai-code-review group/project 123 -o review.md

# Post the review to the MR/PR
ai-code-review group/project 123 --post
```

## 🔧 Configuration

### Required Setup

#### 1. Platform Token (Not needed for local reviews)

```bash
# For GitLab remote reviews
export GITLAB_TOKEN=glpat_xxxxxxxxxxxxxxxxxxxx

# For GitHub remote reviews
export GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx

# For Forgejo remote reviews
export FORGEJO_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# Local reviews don't need platform tokens! 🎉
```

#### 2. AI API Key

```bash
# Get key from: https://makersuite.google.com/app/apikey
export AI_API_KEY=your_gemini_api_key_here
```

### Configuration Methods (Priority Order)

The tool supports **4 configuration methods** with the following priority:

1. **🔴 CLI Arguments** (highest priority) - `--ai-provider anthropic --ai-model claude-sonnet-4-5`
2. **🟡 Environment Variables** - `export AI_PROVIDER=anthropic`
3. **🟢 Configuration File** - `.ai_review/config.yml`
4. **⚪ Field Defaults** (lowest priority) - Built-in defaults

### Configuration File

Create a YAML configuration file for persistent settings:

```bash
# Create from template
cp .ai_review/config.yml.example .ai_review/config.yml

# Edit your project settings
nano .ai_review/config.yml
```

**Key benefits:**
- ✅ **Project-specific settings** - Different configs per repository
- ✅ **Team sharing** - Commit to git for consistent team settings
- ✅ **Reduced typing** - Set common options once
- ✅ **Layered override** - CLI arguments still override everything

**File locations:**
- **Auto-detected**: `.ai_review/config.yml` (loaded automatically if exists)
- **Custom path**: `--config-file path/to/custom.yml`
- **Disable loading**: `--no-config-file` flag

### Environment Variables

For sensitive data and CI/CD environments:
```bash
# Copy template
cp env.example .env

# Edit and set your tokens
GITLAB_TOKEN=glpat_xxxxxxxxxxxxxxxxxxxx
AI_API_KEY=your_gemini_api_key_here
```

### Common Options

```bash
# Different AI providers
ai-code-review project/123 --ai-provider anthropic  # Claude
ai-code-review project/123 --ai-provider ollama     # Local Ollama

# Custom server URLs
ai-code-review project/123 --gitlab-url https://gitlab.company.com

# Output options
ai-code-review project/123 -o review.md          # Save to file
ai-code-review project/123 2>logs.txt            # Logs to stderr
```

**For all configuration options, troubleshooting, and advanced usage → see [User Guide](docs/user-guide.md)**

### Team/Organization Context

For teams working on multiple projects, you can specify a **shared team context** that applies organization-wide:

```bash
# Remote team context (recommended - stored in central repo)
export TEAM_CONTEXT_FILE=https://gitlab.com/org/standards/-/raw/main/review.md
ai-code-review --local

# Or use CLI option
ai-code-review project/123 --team-context-file https://company.com/standards/review.md --post

# Local team context file
ai-code-review --team-context-file ../team-standards.md --local
```

**Use cases:**
- Organization-wide coding standards
- Security requirements and compliance rules
- Team conventions shared across projects
- Industry-specific guidelines (HIPAA, GDPR, etc.)

**Priority order:** Team context → Project context → Commit history

This allows maintaining org standards while individual projects add specific guidelines.

**See [User Guide - Team Context](docs/user-guide.md#-teamorganization-context) for complete documentation.**

### Intelligent Review Context (Two-Phase Synthesis)

The tool uses a **two-phase approach** to incorporate previous reviews and avoid repeating mistakes:

**Phase 1 - Synthesis (automatic):**
- Fetches **ALL** comments and reviews (including resolved ones)
- Uses a fast model (e.g., `gemini-3-flash-preview`) to synthesize key insights
- Identifies author corrections to previous AI reviews
- Generates concise summary (<500 words)

**Phase 2 - Main Review:**
- Uses synthesis as context to avoid repeating mistakes
- Focuses on code changes with awareness of discussions

**Benefits:**
- ✅ Prevents repeating invalidated suggestions
- ✅ Reduces token usage (synthesis is much shorter than raw comments)
- ✅ Lower costs (fast model for preprocessing)
- ✅ Better quality (focused insights vs raw data)

**Configuration:**
```yaml
# Enable/disable (default: enabled)
enable_review_context: true
enable_review_synthesis: true

# Custom synthesis model (optional)
synthesis_model: "gemini-3-flash-preview"  # Default for Gemini
# synthesis_model: "claude-haiku-4-5"  # For Anthropic
# synthesis_model: "gpt-4o-mini"  # For OpenAI
```

**Skips automatically when:**
- No comments/reviews exist (first review)
- Feature is disabled

## ⚡ Smart Skip Review

**AI Code Review automatically skips unnecessary reviews** to reduce noise and costs:

- 🔄 **Dependency updates** (`chore(deps): bump lodash 4.1.0 to 4.2.0`)
- 🤖 **Bot changes** (from `dependabot[bot]`, `renovate[bot]`)
- 📝 **Documentation-only** changes (if enabled)
- 🏷️ **Tagged PRs/MRs** (`[skip review]`, `[automated]`)
- 📝 **Draft/WIP PRs/MRs** (work in progress)

**Result:** Focus on meaningful changes, save API costs, faster CI/CD pipelines.

> **📖 Learn more:** Configuration, customization, and CI integration → [User Guide - Skip Review](docs/user-guide.md#smart-skip-review)

## For Developers

### Development Setup

```bash
# Install using uv (recommended)
uv sync --all-extras

# Or with pip
pip install -e .
```

> To install or learn more about `uv`, check here:
[uv](https://docs.astral.sh/uv)

## 📁 Project Context: The Highest-Impact Improvement You Can Make

Adding a `.ai_review/project.md` file to your repository is the single most effective thing
you can do to improve review quality. Without it, the AI reviewer sees only the diff — it
doesn't know your architecture, your internal libraries, or the conventions your team follows.
With it, the quality difference is dramatic.

**Three specific problems a context file solves:**

1. **Stale knowledge** — LLMs have a training cutoff. Without a context file, reviewers suggest
   outdated library versions, flag current versions as "non-existent", and recommend deprecated
   APIs. A context file with your actual dependency versions fixes this completely.

2. **Diff-only visibility** — The reviewer sees only the changed lines, not how they connect to
   the rest of the system. A context file explains your architecture, patterns, and abstractions
   so the reviewer can judge whether a change fits or conflicts with the codebase.

3. **Internal/proprietary knowledge** — Your internal libraries, custom frameworks, and team
   conventions are unknown to any LLM. Without documentation, the reviewer will make wrong
   assumptions about them. The context file tells it what's internal and how it works.

**How to create one:** Use the
[context-generator skill](https://github.com/juanje/context-generator) — a standalone AI
agent skill for Claude Code and Cursor that generates and maintains `.ai_review/project.md`
automatically. Install it once and ask your assistant to generate the file:

```bash
# Install for Claude Code
git clone https://github.com/juanje/context-generator.git ~/.claude/skills/context-generator

# Install for Cursor
git clone https://github.com/juanje/context-generator.git ~/.cursor/skills/context-generator
```

Then: *"Generate a context file for this project"*

Commit `.ai_review/project.md` to your repository. The CI/CD review job picks it up
automatically on every MR/PR — no extra configuration needed.

---

## 🔧 Common Issues

## 📖 Documentation

- **[User Guide](docs/user-guide.md)** - Complete usage, configuration, and troubleshooting
- **[GitLab Project Runner Setup Guide](docs/gitlab-project-runner-setup.md)** - Step-by-step setup for enabling `ai-code-review` in an existing GitLab project without instance admin access
- **[GitLab 项目接入教程（中文）](docs/gitlab-project-runner-setup.zh-CN.md)** - 面向小白和非管理员的中文完整教程，包含页面一步一步点击说明
- **[GitLab CI 模板总说明（中文）](docs/gitlab-ci-templates-usage.zh-CN.md)** - 面向初学者、运维和会改 CI 的同学的统一入口，讲清楚所有示例 yml 该怎么选、怎么改、怎么排障
- **[GitLab CI diff 对象配置说明（中文）](docs/gitlab-ci-diff-targets.zh-CN.md)** - 专门解释 `--local` 模式下如何配置比较分支、如何只审查本次 push 新增内容
- **[Review 范围与定制说明（中文）](docs/review-scope-customization.zh-CN.md)** - 解释 ai-code-review 默认 review 什么、不会 review 什么，以及如何通过 yml、配置文件、上下文、prompt 和源码来定制 review 范围
- **[新工程仓库接入清单（中文）](docs/new-project-onboarding-checklist.zh-CN.md)** - 按项目 Maintainer、运维/平台同学、开发者三类角色拆分的新仓库接入步骤清单
- **[`.ai_review` 目录说明（中文）](.ai_review/README.zh-CN.md)** - 解释业务仓库里 `.ai_review/config.yml` 和 `.ai_review/project.md` 分别负责什么、谁来维护、什么时候该改
- **[`.ai_review/config.yml` 中文示例模板](.ai_review/config.yml.example.zh-CN)** - 可直接复制的中文配置样例，适合 GitLab + OpenAI-compatible 网关场景
- **[`.ai_review/project.md` 中文示例模板](.ai_review/project.md.example.zh-CN)** - 可直接复制到任意工程仓库的项目上下文模板，用于告诉 AI 项目背景、关键模块和 review 重点
- **[GitLab Admin Handoff Template](docs/gitlab-admin-handoff-template.md)** - Copy-paste request template for project maintainers and GitLab admins
- **[GitLab 交接模板（中文）](docs/gitlab-admin-handoff-template.zh-CN.md)** - 可直接发给项目管理员或平台管理员的中文交接模板
- **[Context Generator Guide](docs/context-generator.md)** - How to create context files for better reviews
- **[Developer Guide](docs/developer-guide.md)** - Development setup, architecture, and contributing

## 🤖 AI Tools Disclaimer

<details>
<summary>This project was developed with the assistance of artificial intelligence tools</summary>

**Tools used:**
- **Cursor**: Code editor with AI capabilities
- **Claude-Sonnet-4.5**: Anthropic's latest language model (claude-sonnet-4-5)

**Division of responsibilities:**

**AI (Cursor + Claude-Sonnet-4.5)**:
- 🔧 Initial code prototyping
- 📝 Generation of examples and test cases
- 🐛 Assistance in debugging and error resolution
- 📚 Documentation and comments writing
- 💡 Technical implementation suggestions

**Human (Juanje Ojeda)**:
- 🎯 Specification of objectives and requirements
- 🔍 Critical review of code and documentation
- 💬 Iterative feedback and solution refinement
- ✅ Final validation of concepts and approaches

**Crotchety old human (Adam Williamson)**:
- 👴🏻 Adapted GitHub client and tests for Forgejo using 100% artisanal human brainpower

**Collaboration philosophy**: AI tools served as a highly capable technical assistant, while all design decisions, educational objectives, and project directions were defined and validated by the human.
</details>

## 📄 License

MIT License - see LICENSE file for details.

## 👥 Author

- **Author:** Juanje Ojeda
- **Email:** juanje@redhat.com
- **URL:** <https://gitlab.com/redhat/edge/ci-cd/ai-code-review>
