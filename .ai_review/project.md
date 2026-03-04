# Project Context for AI Code Review

## Project Overview

**Purpose:** An AI-powered code review tool that analyzes local Git changes and remote pull/merge requests across GitLab, GitHub, and Forgejo.
**Type:** CLI tool (v2.5.0)
**Domain:** Developer Tools & Code Analysis
**Key Dependencies:** `click` (CLI), `langchain` (LLM chains), `python-gitlab`/`pygithub`/`pyforgejo` (platform APIs), `httpx` (HTTP)

## Technology Stack

### Core Technologies
- **Primary Language:** Python 3.12+
- **Framework/Runtime:** Asynchronous CLI with `click` + `asyncio`
- **Architecture Pattern:** src-based layout, Template Method for platform clients

### Versions (current as of 2026-03-04)

**LLM / Chain Framework:**
- **langchain>=1.0.0,<3.0.0** - LLM chains via `langchain_core` + provider packages. Uses `with_structured_output(CodeReview)` for typed responses.
- **langchain-google-genai>=4.0.0,<5.0.0** - Gemini Direct API + Vertex AI (`vertexai=True` parameter)
- **langchain-google-vertexai>=3.0.0,<4.0.0** - Required transitive dependency for Vertex AI auth
- **langchain-anthropic>=1.0.0,<2.0.0** - Claude Direct API + `ChatAnthropicVertex` for Vertex AI
- **langchain-openai>=0.3.0,<1.0.0** - OpenAI GPT-5.x integration
- **langchain-ollama>=1.0.0,<2.0.0** - Ollama local models
- **anthropic>=0.40.0,<1.0.0** - Required for `ChatAnthropicVertex`

**Platform APIs:**
- **python-gitlab>=7.0.0** - GitLab MR integration
- **pygithub>=2.1.0** - GitHub PR integration
- **pyforgejo>=2.0.0** - Forgejo PR integration (async API via `AsyncPyforgejoApi`)

**Core Libraries:**
- **httpx>=0.28.1** - All HTTP (sync + async). Chosen over aiohttp for new code.
- **pydantic>=2.12.0,<3.0.0** + **pydantic-settings>=2.10.1** - Config, validation, structured output models
- **jinja2>=3.1.0,<4.0.0** - Template rendering for review output (platform-specific `.j2` templates)
- **unidiff>=0.7.0** - Diff parsing with binary detection
- **click>=8.1.0** - CLI framework
- **structlog>=23.2.0** - Structured logging
- **aiofiles>=23.2.0** - Async file I/O
- **defusedxml>=0.7.1** - Safe XML parsing
- **ollama>=0.2.0** - Ollama client library

**Vertex AI Dependencies:**
- **protobuf>=6.0.0** + **grpcio>=1.75.0** - Required for GCP/Vertex AI communication

### AI/LLM Default Models
- **Main review:** Gemini `gemini-3.1-pro-preview` | OpenAI `gpt-5-mini` | Anthropic `claude-sonnet-4-5` | Ollama `qwen2.5-coder:14b`
- **Synthesis (fast):** Gemini `gemini-3-flash-preview` | OpenAI `gpt-5-nano` | Anthropic `claude-haiku-4-5` | Ollama `qwen2.5-coder:14b`
- **Vertex AI main:** Gemini `gemini-3.1-pro-preview` | Anthropic `claude-sonnet-4@20250514`
- **Vertex AI synthesis:** Gemini `gemini-2.5-flash` | Anthropic `claude-3-5-haiku@20241022`

### Dev Tools
- **Testing:** pytest >=9.0.0 with pytest-asyncio (75% coverage required)
- **Code Quality:** ruff >=0.14.0 (lint + format), mypy >=1.19.0 (strict mode)
- **Build/Package:** `uv` + `pyproject.toml` + `uv.lock`
- **CI/CD:** GitLab CI/CD (`.gitlab-ci.yml`)

## Architecture & Code Organization

### Project Organization
```
src/ai_code_review/
├── cli.py                      # Main entry point
├── core/
│   ├── base_platform_client.py # Template Method base (dry-run, caching, diff parsing)
│   ├── review_engine.py        # Central orchestrator (two-phase review)
│   ├── gitlab_client.py        # GitLab MR integration
│   ├── github_client.py        # GitHub PR integration
│   ├── forgejo_client.py       # Forgejo PR integration (pyforgejo async API)
│   └── local_git_client.py     # Direct Git diff analysis
├── models/
│   ├── config.py               # CRITICAL: layered config system
│   ├── settings_sources.py     # YAML config file loader
│   ├── platform.py             # Platform data models (PullRequestData, etc.)
│   └── review.py               # Structured output models (CodeReview, FileReview)
├── providers/
│   ├── base.py                 # AI provider interface
│   ├── anthropic.py            # Claude Direct API
│   ├── anthropic_vertex.py     # Claude via Vertex AI
│   ├── gemini.py               # Gemini Direct API
│   ├── gemini_vertex.py        # Gemini via Vertex AI
│   ├── openai.py               # OpenAI GPT-5.x
│   └── ollama.py               # Ollama local models
└── utils/
    ├── prompts.py              # LLM prompt templates + chain construction
    ├── templates.py            # Jinja2 environment + custom filters
    ├── review_templates/*.j2   # Platform-specific markdown templates
    ├── constants.py            # Constants and defaults
    ├── exceptions.py           # Custom exceptions
    ├── platform_exceptions.py  # Platform-specific exception hierarchy
    └── validation.py           # Sensitive data sanitization

src/context_generator/          # Separate tool for project context generation
├── cli.py                      # Entry point (ai-generate-context command)
├── core/                       # Context building, LLM analysis, fact extraction
├── sections/                   # Section generators (overview, tech_stack, etc.)
├── providers/                  # Context7, CI docs providers
└── templates/                  # Jinja2 template engine for context output
```

### Architecture Patterns
**Layered Architecture** with distinct layers: CLI (`cli.py`) → Core orchestration (`review_engine.py`) → Platform clients / AI providers → Models.

**Key Patterns:**
- **Template Method** (`BasePlatformClient`): Public methods handle dry-run, caching, content limits. Subclasses implement `_impl` methods for API calls only. All 4 platforms (GitLab, GitHub, Forgejo, Local) inherit this base.
- **Factory Pattern** (`ReviewEngine`): `_create_platform_client()` and `_create_ai_provider()` for dependency injection based on config.
- **Structured Output** (v2.0+): `llm.with_structured_output(CodeReview)` for type-safe LLM responses. Fallback to `StrOutputParser` for models without support.
- **Platform Exception Hierarchy**: `PlatformAPIError` → `GitLabAPIError` / `GitHubAPIError` / `ForgejoAPIError` / `GitLocalError` in `utils/platform_exceptions.py`.

### Important Files for Review Context
- **`src/ai_code_review/models/config.py`** - **CRITICAL FILE**. Defines all settings using Pydantic `BaseSettings` with layered config. Reviewers must verify: interdependent fields use `@field_validator(mode="before")` with `validate_default=True`; validators don't break config priority (CLI > Env > File > Defaults); new settings have proper type hints.
- **`src/ai_code_review/core/review_engine.py`** - Central orchestrator. Two-phase review (synthesis + main), factory methods, context loading hierarchy (team > project > commits), adaptive context sizing, skip logic.
- **`src/ai_code_review/core/base_platform_client.py`** - Template Method base class for all platform clients. Handles dry-run mode, caching (`_authenticated_username`), content limits, HTTP diff fetching, `unidiff` parsing. All cross-cutting concerns live here — subclasses only implement `_impl` methods.
- **`src/ai_code_review/utils/prompts.py`** - LangChain prompt templates and chain construction. v2.0+ uses `llm.with_structured_output(CodeReview)` — no format instructions in prompts. Includes CoT reasoning, synthesis chain, fallback to `StrOutputParser`.
- **`src/ai_code_review/models/review.py`** - Pydantic models for structured LLM output: `CodeReview`, `FileReview`, `ReviewComment`. Fields have `description` for LLM guidance. `ReviewResult.to_markdown()` uses Jinja2 templates.
- **`src/ai_code_review/utils/platform_exceptions.py`** - Platform exception hierarchy: `PlatformAPIError` base → `GitLabAPIError`, `GitHubAPIError`, `ForgejoAPIError`, `GitLocalError`. Used for exit code mapping.
- **Platform Clients** (all extend `BasePlatformClient`):
  - `core/gitlab_client.py` - GitLab via `python-gitlab`. SSL context support.
  - `core/github_client.py` - GitHub via `PyGithub`. GitHub.com + Enterprise support.
  - `core/forgejo_client.py` - Forgejo via `pyforgejo` (`AsyncPyforgejoApi`). Defensive coding for optional API fields. Fallback to `forgejo-actions` username for CI tokens.
  - `core/local_git_client.py` - Direct Git diff analysis without platform APIs.
- **AI Providers** (all extend `BaseAIProvider`):
  - Direct API: `anthropic.py`, `gemini.py`, `openai.py` — lightweight health checks (API key validation only)
  - Vertex AI: `anthropic_vertex.py`, `gemini_vertex.py` — actual API calls for health checks (GCP auth complexity)
  - Local: `ollama.py` — HTTP connectivity checks

### Development Conventions
- **Naming:** `PascalCase` classes, `snake_case` functions, `_prefix` for internal helpers, `UPPER_SNAKE_CASE` constants.
- **Module Structure:** `src` layout with two packages: `ai_code_review` (main tool) and `context_generator` (context generation tool). Within each: `core/`, `models/`, `providers/`, `utils/`.
- **Configuration:** Centralized in `models/config.py` via `pydantic_settings.BaseSettings`. Priority: CLI > Env > .env > YAML config > defaults. Custom `ConfigFileSettingsSource` in `models/settings_sources.py`.
- **Platform Clients:** All extend `BasePlatformClient` (Template Method). Public methods handle dry-run/caching, `_impl` methods do API work. Mock methods (`_get_mock_state`, `_format_mock_pr_url`) overridden per platform.
- **Testing:** `tests/unit/` + `tests/integration/`. 75% coverage minimum. `conftest.py` fixtures. `@pytest.mark.asyncio` (auto mode).

## Code Review Focus Areas

### Critical Review Areas

- **[Structured Output Architecture v2.0]** - The project uses Pydantic models for type-safe LLM outputs and Jinja2 for rendering:
  - **Pydantic Models** (`models/review.py`): All review data structures must be Pydantic models with `Field(description=...)` for LLM guidance
  - **Chain Construction** (`utils/prompts.py`): Use `llm.with_structured_output(CodeReview)` for structured models, fallback to `StrOutputParser` for non-supporting models
  - **No Format Instructions**: Prompts should focus on analysis quality (CoT reasoning, examples) - structure is defined by Pydantic schema
  - **Template Rendering** (`utils/templates.py`): Always use `render_review()` to convert `CodeReview` to markdown - never manual string formatting
  - **Template Files** (`utils/review_templates/*.j2`): Use Jinja2 syntax, `autoescape=False`, do NOT use `|e` filter (see Review Anti-Patterns)
  - **Template Packaging**: Templates use `PackageLoader("ai_code_review.utils", "review_templates")` - automatically included by hatchling from `src/`. DO NOT add `force-include` (causes duplicate file warnings)
  - **Response Type Handling** (`review_engine.py`): Handle `CodeReview`, `dict`, `str`, and `None` responses - never assume single type
  - **Fallback Detection**: Check for legacy string output by testing for empty `file_reviews` and specific `overall_assessment` markers
  - **Field Descriptions**: Pydantic `Field(description=...)` acts as in-schema instructions for LLM - be explicit and directive
  - **Code Examples**: Use 4 backticks (````) in templates to prevent markdown breakage from LLM-generated triple backticks

- **[Configuration Layer System]** - The project uses a strict layered config system: CLI > Env > File > Defaults. When reviewing changes to `models/config.py`:
  - **Never approve `default_factory` usage with field references** - this breaks the layered system
  - `ai_model` and `synthesis_model` use `@field_validator(mode="before")` with `validate_default=True` to resolve `None` → provider-specific defaults. `config.ai_model` is NEVER `None` after init — direct access is correct.
  - `platform_provider` also uses `@field_validator(mode="before")` for auto-detection (Forgejo/GitLab/GitHub from env vars or tokens)
  - Check that field validators don't reference other fields that haven't been initialized yet
  - Test with `Config(ai_provider=X)` to ensure defaults resolve correctly
  - **DO NOT suggest `get_ai_model()` getter** — this method doesn't exist. The validator pattern handles resolution.

- **[HTTP Client Consistency]** - The project standardizes on `httpx` for HTTP operations:
  - `httpx` is used for both sync and async HTTP requests throughout the codebase
  - Synchronous `httpx` operations are acceptable for initialization-time I/O (context loading, health checks)
  - Async `httpx.AsyncClient` is used for hot-path operations (streaming diff downloads, repeated API calls)
  - **Exception**: `ssl_utils.py` still uses `aiohttp` for SSL certificate downloads (legacy code)
  - **Do not introduce aiohttp in new code** - `httpx` handles all our HTTP needs (sync, async, streaming)

- **[Asynchronous API Integration]** - Platform clients use async I/O for API calls:
  - Review `async`/`await` usage in `GitLabClient`, `GitHubClient`, `LocalGitClient`
  - Verify blocking operations are wrapped with `asyncio.to_thread()` when necessary
  - Check that `ClientSession` objects are managed in async context managers
  - Ensure platform-specific API calls follow provider patterns (GitLab uses `python-gitlab`, GitHub uses `PyGithub`)

- **[Platform Client Template Method Pattern]** - All 4 platform clients (GitLab, GitHub, Forgejo, Local) extend `BasePlatformClient`:
  - **Public methods** (in `BasePlatformClient`): Handle dry-run, caching, content limits, HTTP diff fetching
  - **Implementation methods** (in subclasses): Named with `_impl` suffix, only return values, no state management
  - **Base also provides**: `_fetch_diff_via_http()`, `_convert_patchset_to_diffs()`, `_apply_content_limits()`, mock data generation
  - **Mock overrides**: Subclasses customize `_get_mock_state()`, `_format_mock_pr_url()`, `_format_mock_comment_url()` for dry-run
  - **Review guidance**:
    - ❌ Don't suggest caching/dry-run in `_impl` methods — base class handles it
    - ❌ Don't suggest logging is "spammy" — methods are cached, called once per instance
    - ✅ Verify `_impl` methods only interact with platform APIs and return values
    - ✅ New platforms must implement all abstract `_impl` methods + `get_platform_name()` + `format_project_url()`

- **[Provider Abstraction and Factory Pattern]** - The `ReviewEngine` uses factory methods for dependency injection:
  - Verify new providers implement `BasePlatformClient` (not raw `PlatformClientInterface`) or `BaseAIProvider`
  - Check factory logic in `_create_platform_client()` (supports: gitlab, github, forgejo, local) and `_create_ai_provider()` (supports: gemini, gemini-vertex, anthropic, anthropic-vertex, openai, ollama)
  - Ensure provider-specific logic stays in provider classes, not in `ReviewEngine`
  - Review model override support (e.g., `_create_ai_provider(model_override="...")` for synthesis)

- **[AI Provider Health Check Strategy]** - **IMPORTANT DEPRECATION**: Different providers use different health check approaches:
  - **Direct API providers** (anthropic.py, gemini.py): Use **lightweight health checks** (API key validation only, no actual API calls). This avoids unnecessary API usage and costs during health checks.
  - **Vertex AI providers** (anthropic_vertex.py, gemini_vertex.py): Use **actual API calls** for health checks due to GCP authentication complexity.
  - **Ollama provider**: Uses HTTP connectivity checks to local server.
  - **Deprecated approach**: Making actual API calls during health checks for Direct API providers was removed to avoid unnecessary costs and latency. Health checks now defer connectivity validation to the first real API call.
  - **Review guidance**: Do NOT suggest adding actual API calls to Direct API provider health checks - this was intentionally reverted for cost optimization.

- **[LangChain Prompt and Chain Management]** - Review synthesis and main review chains (v2.0 structured output):
  - Scrutinize changes to prompt templates in `utils/prompts.py` - ensure no format instructions, only reasoning guidance
  - Verify chain construction: `prompt | llm.with_structured_output(CodeReview)` for structured, `prompt | llm | StrOutputParser()` for fallback
  - Check `include_mr_summary` flag propagation - affects both prompt content and LLM instructions (skip summary fields when False)
  - Ensure model parameters (temperature, max_tokens, num_ctx, gemini_thinking_budget) are passed correctly
  - Review output handling - synthesis produces string, main review produces `CodeReview` object (not markdown)
  - Verify `create_review_chain()` exception handling distinguishes `NotImplementedError`, `AttributeError`, and generic `Exception`
  - Check that fallback uses `create_legacy_review_prompt()` (with format instructions) not `create_review_prompt()`

- **[Context Loading Hierarchy]** - Team context > Project context > Commit history:
  - Verify `team_context_file` is loaded before `project_context_file`
  - Check URL validation for remote context files (must be http:// or https://)
  - Ensure local file paths are handled with `os.path.isfile()` checks
  - Remote loading uses `httpx` (synchronous is acceptable - happens once at startup)
  - Error handling must log warnings but not fail the review if context unavailable

- **[Pydantic Configuration and Validation]** - Strict validation prevents misconfiguration:
  - All new settings in `models/config.py` must have type hints and validators
  - Use `field_validator` for single-field validation, `model_validator` for cross-field
  - Test with invalid inputs to ensure proper error messages
  - Verify environment variable mapping works via `BaseSettings`
  - Check that None/empty string values are handled correctly (use `.strip()`)

- **[Vertex AI Configuration]** - New GCP-based providers require additional configuration:
  - **Required fields**: `vertex_project_id` (GCP project ID) and `vertex_location` (GCP region, default: us-central1)
  - **Configuration methods**: Environment variables (`ANTHROPIC_VERTEX_PROJECT_ID`, `GOOGLE_CLOUD_PROJECT`, `CLOUD_ML_REGION`) or config file (`vertex_project_id`, `vertex_location`)
  - **Authentication**: Requires GCP authentication via `gcloud auth application-default login` or service account credentials
  - **Provider selection**: Use `anthropic-vertex` or `gemini-vertex` instead of `anthropic` or `gemini` for GCP users
  - **Health check behavior**: Vertex AI providers make actual API calls during health checks (unlike Direct API providers)

- **[Custom Exception Handling and Exit Codes]** - Exceptions map to specific exit codes:
  - `ReviewSkippedError` → exit 0 (intentional skip, not an error)
  - `PlatformAPIError` → exit 1 (base for all platform errors: `GitLabAPIError`, `GitHubAPIError`, `ForgejoAPIError`, `GitLocalError`)
  - `AIProviderError` → exit 1 (LLM failure)
  - Platform exceptions now in `utils/platform_exceptions.py` (not in individual client files)
  - Sensitive data sanitized in error messages via `utils/validation.py` (`sanitize_validation_error()`)
  - Ensure exceptions are caught in `cli.py` and converted to appropriate exit codes

### Secondary Review Areas

- **[Complete Diff Fetching System]** - HTTP diff download with `unidiff` parsing:
  - Uses `pull_request.diff_url` / `merge_request.web_url + ".diff"` directly
  - Parsing via `unidiff.PatchSet(response.text)` - handles binary detection via content
  - Applies user exclude patterns after parsing
  - Automatic fallback to API methods if HTTP fetch fails
  - Fast timeout (30s default) suitable for typical diff sizes (<200KB)
  - SSL context handling for self-hosted GitLab instances

- **[Review Synthesis Logic]** - Two-phase review system (v1.15.0+):
  - Phase 1 fetches and synthesizes previous comments with fast model
  - Verify bot comment filtering (`get_authenticated_username()` comparison)
  - Check synthesis is skipped when no comments exist
  - Ensure synthesis output is displayed for transparency
  - Review token limits for synthesis (default 2000 tokens max)

- **[Adaptive Context Windows]** - Dynamic sizing based on content:
  - Review `get_adaptive_context_size()` logic in providers
  - Verify auto-activation of big-diffs mode (>60K chars)
  - Check manual `--big-diffs` flag is respected
  - Ensure context window sizes are appropriate per model
  - Review token estimation calculations (chars to tokens ratio)

- **[Skip Review Logic]** - Multiple skip conditions in `SkipReviewConfig`:
  - Keyword matching in title/description (`[skip ai-review]`, etc.)
  - Bot author detection (renovate, dependabot, `forgejo-actions`, etc.)
  - Regex patterns for dependency updates, version bumps, auto-generated changes
  - Draft PR/MR detection
  - Documentation-only changes (opt-in via `skip_documentation_only`)
  - All skip reasons return exit code 0

### Review Anti-Patterns (Do NOT Recommend)

**❌ NEVER recommend these "fixes" - they are known false positives:**

- **❌ Adding `[tool.hatch.build.targets.wheel.force-include]` for Jinja2 templates**:
  - **Why it's wrong**: Templates in `src/` are automatically included by hatchling
  - **What happens if added**: Causes "Duplicate name" warnings during `uv build`, breaks packaging
  - **Correct solution**: Use `PackageLoader("ai_code_review.utils", "review_templates")` (already implemented)
  - **Historical context**: This was tried in commit history and had to be reverted due to build breakage

- **❌ Suggesting to use `FileSystemLoader` instead of `PackageLoader`**:
  - **Why it's wrong**: `FileSystemLoader` with `Path(__file__).parent` breaks in zipapp/frozen executables
  - **Correct solution**: `PackageLoader` is the robust solution for all distribution methods

- **❌ Recommending to add `.j2` files to `.gitignore` or package excludes**:
  - **Why it's wrong**: Template files ARE source code and must be included in the package
  - **Current status**: Templates are correctly packaged and versioned in git

- **❌ Suggesting hardcoded values should be configurable when they're already optimized**:
  - Examples: `thinking_budget=512` (empirically optimized), `temperature=0.0` (determinism preferred)
  - **When it's wrong**: If the value is the result of empirical testing or has a strong technical rationale
  - **When it's valid**: If the value is arbitrary or should vary by deployment environment

- **❌ Adding `| e` (HTML escape filter) to Jinja2 template variables**:
  - **Why it's wrong**: The `| e` filter converts quotes to HTML entities (e.g., `'` → `&#39;`), breaking markdown readability
  - **What happens if added**: Reviews contain escaped characters like `&#39;`, `&quot;`, degrading user experience
  - **Why it's safe to omit**: GitLab/GitHub sanitize HTML before rendering; terminal output doesn't interpret HTML
  - **Correct solution**: No escaping needed; `autoescape=False` is set intentionally in `templates.py`
  - **Documentation**: See security note in `src/ai_code_review/utils/templates.py` and comment block in `.j2` templates

- **❌ Suggesting caching, dry-run logic, or state management in platform client `_impl` methods**:
  - **Why it's wrong**: `BasePlatformClient` in `core/base_platform_client.py` handles all cross-cutting concerns
  - **What happens if added**: Duplicate logic, broken pattern, inconsistent behavior across 4 platforms
  - **Pattern**: Public methods handle caching/dry-run/content-limits and call `_impl` methods
  - **Correct solution**: `_impl` methods only interact with platform APIs and return values
  - **Base also provides**: `_fetch_diff_via_http()`, `_convert_patchset_to_diffs()`, `_apply_content_limits()`, mock data for dry-run
  - **Mock customization**: Subclasses override `_get_mock_state()`, `_format_mock_pr_url()`, `_format_mock_comment_url()`

- **❌ Suggesting to use `config.get_ai_model()` or similar getter methods for `ai_model`**:
  - **Why it's wrong**: The method `get_ai_model()` does NOT exist - `ai_model` uses `@field_validator(mode="before")` with `validate_default=True` to automatically resolve None/empty values
  - **What happens**: The validator runs during initialization and converts `None` to the provider's default model (e.g., `gemini-3.1-pro-preview` for Gemini)
  - **Result**: `config.ai_model` is NEVER `None` after Config initialization - direct field access is safe and correct
  - **Pattern applies to**: `ai_model`, `synthesis_model`, and `platform_provider` fields
  - **Common false positive**: AI reviews often suggest using non-existent getter methods when they see `config.ai_model` - this is incorrect

- **❌ Suggesting to use `ChatVertexAI` from `langchain-google-vertexai` instead of `ChatGoogleGenerativeAI` with `vertexai=True`**:
  - **Why it's wrong**: `ChatGoogleGenerativeAI` from `langchain-google-genai` supports Vertex AI via the `vertexai=True` parameter as a unified interface
  - **Current implementation**: `gemini_vertex.py` correctly uses `ChatGoogleGenerativeAI(vertexai=True, project=..., location=...)`
  - **Benefits of unified approach**: Same class for both Direct API and Vertex AI modes, simpler inheritance from `GeminiProvider`, less code duplication
  - **Both libraries exist**: `langchain-google-genai` and `langchain-google-vertexai` are both valid, but the project chose the unified interface
  - **Common false positive**: AI reviews see two libraries and assume Vertex AI should use `langchain-google-vertexai` - this is incorrect for this codebase
  - **Implementation location**: See `src/ai_code_review/providers/gemini_vertex.py` for the correct pattern

## Common Pitfalls & Anti-Patterns

*   **❌ Using `default_factory` with field references** (commit `8fbf91b`):
    *   **Problem**: `default_factory` executes at field definition, not instance creation
    *   **Impact**: Breaks layered config - provider/model mismatches
    *   **Solution**: Use `@field_validator(mode="before")` with `validate_default=True` to resolve defaults during init
    *   **Example**: `ai_model: str = Field(default=None, validate_default=True)` — validator resolves `None` to provider-specific default. Direct `config.ai_model` access is correct after init.

*   **❌ Manual config file loading or custom layering logic**:
    *   **Problem**: The project uses Pydantic Settings' native `settings_customise_sources` for config priority
    *   **Impact**: Manual YAML loading bypasses the established priority (CLI > Env > .env > File > Defaults)
    *   **Solution**: Use `Config.from_cli_args(kwargs)` from CLI, or `Config(field=value)` for programmatic use
    *   **Implementation**: `ConfigFileSettingsSource` in `models/settings_sources.py` handles YAML loading
    *   **Note**: The old `from_layered_config()` and `_load_config_file_if_enabled()` methods were removed

*   **❌ Introducing aiohttp when httpx is sufficient**:
    *   **Problem**: Adds unnecessary dependency and inconsistency
    *   **Impact**: More code to maintain, test complexity increases, dual HTTP libraries
    *   **Solution**: Use `httpx` for both sync and async HTTP operations
    *   **httpx capabilities**: Sync requests, async requests, streaming, SSL contexts, timeouts

*   **❌ Blocking I/O in async hot paths**:
    *   Using synchronous `open()`, `requests`, or `.invoke()` in async handlers degrades performance
    *   **Acceptable**: Startup/initialization operations (config loading, one-time health checks)
    *   **Not acceptable**: Inside async loops, repeated API calls, request handlers
    *   Wrap blocking operations with `asyncio.to_thread()` if necessary

*   **❌ Improper `httpx.AsyncClient` usage**:
    *   Creating new `httpx.AsyncClient` for each request wastes resources
    *   **Correct**: Reuse client across multiple requests within async context manager
    *   For streaming: Create client with timeout, use `client.stream()` method

*   **❌ Missing `await` keywords**:
    *   Forgetting to `await` coroutines leads to runtime warnings or incorrect behavior
    *   Pay attention to `await` in: `httpx` async requests, `langchain` `.ainvoke()`, `aiofiles` operations
    *   Test async code with `@pytest.mark.asyncio`

*   **❌ Hardcoded secrets**:
    *   API keys embedded in code are security risks
    *   **Correct**: Use environment variables via `pydantic-settings.BaseSettings`
    *   Never log sensitive data - use structured logging with field filtering

*   **❌ Breaking configuration priority**:
    *   Validators that set defaults bypass CLI/env overrides
    *   **Correct**: Validators should only validate, not set values
    *   Test with: `Config(field=value)` to ensure value is respected

*   **❌ Ignoring structured output** (pre-v2.0):
    *   Manually parsing LLM JSON/string outputs is error-prone
    *   **Correct**: Use LangChain's `PydanticOutputParser` or `model.with_structured_output()`
    *   **v2.0+**: Main review uses `with_structured_output(CodeReview)`, synthesis still produces strings

*   **❌ Using FileSystemLoader for Jinja2 templates** (v2.0):
    *   **Problem**: `Path(__file__).parent` breaks in ZipApps, frozen executables, and some package installs
    *   **Impact**: `TemplateNotFound` errors in production/distribution
    *   **Solution**: Use `PackageLoader("ai_code_review.utils", "review_templates")` for robust distribution
    *   **Also**: Ensure templates are in `force-include` section of `pyproject.toml`

*   **❌ Assuming single LLM response type** (v2.0):
    *   **Problem**: LLMs may return `CodeReview`, `dict`, `str`, or `None` depending on model/provider/errors
    *   **Impact**: Uncaught exceptions, silent failures, bad UX
    *   **Solution**: Handle all types explicitly with appropriate error messages and fallbacks
    *   **Example**: Check `isinstance(response, CodeReview)`, validate dicts, handle None as provider error

*   **❌ Adding format instructions to structured output prompts** (v2.0):
    *   **Problem**: Wasted tokens - format is defined by Pydantic schema
    *   **Impact**: Longer prompts, higher costs, potential LLM confusion
    *   **Solution**: Use `create_review_prompt()` (no format) for structured, `create_legacy_review_prompt()` (with format) for fallback
    *   **Focus**: Prompts should guide reasoning (CoT), provide examples, define tone - not describe JSON structure

*   **❌ Manual markdown string building for reviews** (v2.0):
    *   **Problem**: Mixing presentation logic with business logic, hard to maintain
    *   **Impact**: Inconsistent formatting, difficult to add new platforms, hard to test
    *   **Solution**: Always use `ReviewResult.to_markdown(template_type)` which calls `render_review()` with Jinja2 templates
    *   **Templates**: Modify `.j2` files for layout changes, not Python code

*   **❌ Using triple backticks in Jinja2 templates for code fences** (v2.0):
    *   **Problem**: LLM-generated `code_example` may contain triple backticks, breaking markdown structure
    *   **Impact**: Malformed markdown, broken rendering on GitLab/GitHub
    *   **Solution**: Use 4 backticks (````) in templates to safely enclose content with triple backticks
    *   **Example**: ````python\n{{ comment.code_example }}\n````

*   **❌ Adding `|e` HTML escape filter to template variables** (v2.0):
    *   **Problem**: The `|e` filter converts quotes to HTML entities (e.g., `'` → `&#39;`), breaking markdown readability
    *   **Impact**: Reviews contain escaped characters like `&#39;`, `&quot;`, degrading user experience
    *   **Solution**: Do NOT use `|e` filter; GitLab/GitHub sanitize HTML, terminal doesn't interpret it
    *   **Note**: `autoescape=False` is intentional - platform-level sanitization provides sufficient security

---
<!-- MANUAL SECTIONS - DO NOT MODIFY THIS LINE -->

## Architecture & Design Decisions

### LangChain v1 API Usage (Updated Dec 2024)

**Decision**: Use `langchain_core` and provider-specific packages exclusively

**Implementation**:
- ✅ All imports from `langchain_core.*` (messages, prompts, output_parsers, language_models)
- ✅ Provider-specific packages: `langchain_anthropic`, `langchain_google_genai`, `langchain_openai`, `langchain_ollama`
- ✅ LCEL (LangChain Expression Language) with pipe operator: `prompt | llm | parser`
- ❌ No imports from simplified `langchain.*` namespace (v1 streamlined package)
- ❌ No legacy chains (LLMChain, ConversationChain) - not needed for this project
- ❌ No `langchain-classic` dependency required

**Why**: This approach uses the stable, recommended APIs that are unaffected by LangChain v1 namespace simplification. All 773 tests pass without code changes.

**Validator Pattern (Pydantic v2.12+)**:
- Use `@model_validator(mode="after")` as instance methods (not classmethods)
- Returns `self` instead of `config` parameter
- See `src/ai_code_review/models/config.py` for correct implementation

### HTTP Client Library: httpx (Standard)

**Decision**: Use `httpx` as the standard HTTP client library (both sync and async operations)

**Rationale**:
- **Single dependency**: `httpx` provides both synchronous (`httpx.get()`) and asynchronous (`httpx.AsyncClient()`) APIs
- **Simplicity**: Intuitive API for both simple and complex HTTP operations
- **SSL context support**: Accepts `ssl.SSLContext` objects via `verify` parameter
- **Used throughout**: Health checks, context loading, diff downloads

**Capabilities**:
- ✅ Synchronous requests: `httpx.get()`, `httpx.post()`
- ✅ Async requests: `httpx.AsyncClient().get()`
- ✅ SSL contexts: `AsyncClient(verify=ssl_context)`
- ✅ Timeouts: `AsyncClient(timeout=httpx.Timeout(seconds))`

**Example locations**:
- `src/ai_code_review/core/base_platform_client.py`: `_fetch_diff_via_http()` — all platforms use this for HTTP diff downloads via `httpx.AsyncClient`
- `src/ai_code_review/providers/ollama.py`: Health checks using `httpx.get()` and `httpx.AsyncClient()`
- `src/ai_code_review/core/gitlab_client.py`: SSL context support via `httpx.AsyncClient(verify=ssl_context)`

**Legacy Exception**:
- `src/ai_code_review/utils/ssl_utils.py`: SSL certificate downloads using `aiohttp` (legacy code, not migrated due to specific error handling dependencies)

### Configuration System: Layered Priority

**Priority Order**: `CLI args > Environment variables > Config file > Field defaults`

**Critical Pattern for Interdependent Fields** (see commit `8fbf91b`):

❌ **NEVER use `default_factory` with field references**:
```python
# WRONG - breaks layered config
ai_model: str = Field(
    default_factory=lambda: get_default_model_for_provider(DEFAULT_AI_PROVIDER)
)
```

✅ **Use `@field_validator(mode="before")` with `validate_default=True`** (v2.1.0+):
```python
# CORRECT - resolves during init, respects CLI/env overrides
ai_model: str = Field(default=None, validate_default=True)

@field_validator("ai_model", mode="before")
@classmethod
def set_ai_model(cls, v: str | None, info: ValidationInfo) -> str:
    if v:
        return v
    provider = info.data.get("ai_provider", DEFAULT_AI_PROVIDER)
    return _DEFAULT_MODELS.get(provider, "gemini-3.1-pro-preview")
```

**Why**: `default_factory` executes at field definition time, NOT at instance creation. The `field_validator` pattern runs during model init and can access already-validated fields via `info.data`.

**Application**: Direct `config.ai_model` access is correct — the field is never `None` after init. No getter method exists or is needed.

### Review Context System (v1.15.0+)

**Two-Phase Review with Comment Synthesis**:

1. **Phase 1 (Synthesis)**:
   - Fetches up to 30 recent comments/reviews from platform API
   - Uses fast model (Gemini Flash, Claude Haiku) to synthesize key insights
   - Filters bot comments and system notes
   - Generates concise summary (~2000 tokens max)

2. **Phase 2 (Main Review)**:
   - Receives synthesis as additional context
   - Generates review aware of previous discussions
   - Automatically skips synthesis when no comments exist

**Configuration**:
- `enable_review_context`: Enable fetching previous reviews (default: true)
- `enable_review_synthesis`: Enable LLM synthesis preprocessing (default: true)
- `synthesis_model`: Fast model for synthesis (auto-selected if None)
- `max_comments_to_fetch`: Limit for API calls (default: 30)

### Team/Organization Context (v1.15.0+)

**Hierarchical Context Loading**:

Priority: `team_context_file > project_context_file > commit_history`

**Features**:
- Supports local file paths and HTTP/HTTPS URLs
- Remote URLs fetch content at runtime (no caching)
- Configuration via CLI (`--team-context`), env var (`TEAM_CONTEXT_FILE`), or YAML config
- Used for organization-wide coding standards shared across projects

**Implementation**: Synchronous `httpx` for remote loading is acceptable - this happens once at startup and is not performance-critical.

## Business Logic & Implementation Decisions

- **Long-running LLM calls**: Response times of 30+ seconds are normal and expected in this domain
- **Retry logic**: `review_engine.py` handles API provider failures and rate limiting automatically
- **Dry-run mode**: Intentional throughout codebase for cost-free testing during development
- **Multiple AI providers**: Enables fallback when one service is unavailable
- **Adaptive context windows**: Automatically adjusts based on diff size (see `get_adaptive_context_size()`)
- **Blocking I/O at startup**: Acceptable for initialization operations (config loading, health checks)
- **Model selection**: Gemini 3.1 Pro Preview (v2.5.0+) for main reviews, Gemini 3 Flash Preview for synthesis. OpenAI uses gpt-5-mini (balanced quality/cost, 1M context) / gpt-5-nano (ultra-cheap synthesis). Anthropic uses Claude Sonnet 4.5 / Haiku 4.5. Vertex AI uses specific versions: `claude-sonnet-4@20250514` / `claude-3-5-haiku@20241022`. Ollama uses qwen2.5-coder:14b (same for main and synthesis to avoid loading two models)
- **Temperature**: Default `0.0` (v2.0+) for deterministic reviews. Lower variability prioritized over exploration
- **Gemini Thinking Budget**: Default `512` tokens (v2.0+) for Gemini 2.5+ internal reasoning. Balances latency and quality for CI/CD

## Recent Major Features (since v1.12.0)

### v2.0 - Structured Output with Jinja2 Templates & Initial Vertex AI
- **Vertex AI Integration**: Added Google Cloud Vertex AI support for both Claude and Gemini providers via `anthropic-vertex` and `gemini-vertex`
  - Requires `vertex_project_id` and GCP authentication (service account or ADC)
  - Recommended for GCP users to leverage existing cloud billing and quota management
  - Uses actual API calls for health checks due to GCP authentication complexity
  - Supports all Vertex AI regions (configurable via `vertex_location`)
- **Health Check Optimization**: Reverted Direct API providers (anthropic.py, gemini.py) to lightweight health checks (API key validation only) to avoid unnecessary API usage and costs
- **Structured Output Architecture**: Migrated from `StrOutputParser` to `llm.with_structured_output(CodeReview)` using Pydantic models
- **Jinja2 Templating**: Separated data structure from presentation with platform-specific templates (`remote_review.md.j2`, `local_review.md.j2`)
- **Prompt Optimization**: Removed ~2000 tokens of format instructions, added Chain-of-Thought (CoT) reasoning, focused on review quality
- **Enhanced Pydantic Models**: `CodeReview`, `FileReview`, `ReviewComment` with detailed field descriptions for LLM guidance
- **Template Packaging**: Uses `PackageLoader` for robust distribution (templates auto-included by hatchling from src/)
- **Fallback Strategy**: Automatic fallback to `StrOutputParser` for Ollama/models without structured output support
- **Model Updates**: Updated defaults to `gemini-3.1-pro-preview`, `gemini-3-flash-preview`, `gpt-5-mini`, `gpt-5-nano`, `claude-sonnet-4-5`, `claude-haiku-4-5`, `qwen2.5-coder:14b`
- **Temperature Optimization**: Changed default from `0.1` to `0.0` for deterministic reviews
- **Gemini Thinking Budget**: Added `gemini_thinking_budget` parameter (default: 512 tokens) to control Gemini 2.5+ internal reasoning
- **Improved Error Handling**: Robust handling of unexpected LLM response types (`dict`, `None`, `str`) with detailed logging

### v2.5.0 - Vertex AI for Context Generator & Gemini 3.1 Pro (LATEST)
- Context Generator CLI now supports Vertex AI providers (`--provider gemini-vertex`, `--provider anthropic-vertex`)
- Updated default Gemini model to `gemini-3.1-pro-preview` (both Direct API and Vertex AI)
- Vertex AI synthesis models: Gemini `gemini-2.5-flash`, Anthropic `claude-3-5-haiku@20241022`

### v2.4.0 - Vertex AI Support for Gemini and Claude
- Added Google Cloud Vertex AI support for both Gemini and Claude providers
- Providers: `gemini-vertex` (uses `ChatGoogleGenerativeAI(vertexai=True)`) and `anthropic-vertex` (uses `ChatAnthropicVertex`)
- Requires `vertex_project_id` + GCP authentication. Supports all regions via `vertex_location`
- Vertex AI providers use actual API calls for health checks (unlike Direct API lightweight checks)
- Fixed auto-close detection in GitLab for previous AI reviews

### v2.3.0 - OpenAI Support & Template Method Refactoring
- Added OpenAI GPT-5.x provider with `langchain-openai` (gpt-5-mini main, gpt-5-nano synthesis)
- Centralized dry-run and caching logic into `BasePlatformClient` using Template Method pattern
- All platform clients refactored to extend `BasePlatformClient` with `_impl` methods
- Moved HTTP diff fetching, `unidiff` parsing, and content limits to base class
- Platform-specific exceptions now in `utils/platform_exceptions.py`
- Sensitive data sanitization in `utils/validation.py`

### v2.2.0 - Forgejo Support & Config Improvements
- Added Forgejo platform support via `pyforgejo` library (`AsyncPyforgejoApi`)
- New `ForgejoClient` with full PR data, reviews, comments, and posting
- Defensive coding for Forgejo API optional fields (all fields `typing.Optional` in pyforgejo)
- Forgejo Actions token 403 fallback to `forgejo-actions` username
- Config refactoring: `field_validator` pattern for model validators (Pydantic v2.12+)
- Simplified token and AI key validation

### v2.1.0 - Config System Refactoring
- Refactored config system with proper field validators
- Fixed config precedence for nested env vars (skip_review configuration)
- Removed HTML escape filters from Jinja2 templates (`autoescape=False` is intentional)

**Key v2.0 Files Changed:**
- `models/review.py`: New Pydantic models for structured output
- `utils/prompts.py`: Removed format instructions, added CoT, structured output chains
- `utils/templates.py` (NEW): Jinja2 environment with custom filters
- `utils/review_templates/*.j2` (NEW): Platform-specific markdown templates
- `models/config.py`: Added `gemini_thinking_budget`, updated defaults, `temperature=0.0`
- `core/review_engine.py`: Enhanced LLM response type handling, template selection logic

**Migration Benefits:**
- Type-safe LLM outputs with automatic validation
- Cleaner prompts focused on analysis quality
- Easier to maintain and extend review formats
- Better cross-platform consistency
- More space for few-shot examples and reasoning guidance

### v1.19.1 - Dependency Updates & LangChain v1 Migration
- Upgraded to LangChain v1.2.0+ (stable v1 API using langchain_core modules)
- Updated python-gitlab to v7.0.0 for latest API compatibility
- Upgraded Pydantic to v2.12.0+ with modern validator patterns (@model_validator as instance methods)
- Updated development tools: pytest v9.0.0, mypy v1.19.0, ruff v0.14.0
- All tests passing (773/773) - full backward compatibility maintained
- No breaking changes in codebase - uses stable langchain_core APIs

### v1.18.0 - Complete Diff Fetching System
- HTTP `.diff` endpoint fetching for GitLab and GitHub (all files included)
- Robust parsing using `unidiff` library with content-based binary detection
- Automatic transparent fallback to platform API if HTTP method fails
- Simplified implementation: uses native diff URLs from PR/MR objects
- Fast timeout (30s default) suitable for typical diff sizes
- Pattern-based file filtering after parsing

### v1.15.0 - Review Context & Gemini 3
- Intelligent review context with comment synthesis (two-phase system)
- Upgraded to Gemini 3 Pro Preview as default model
- Team/organization context support with remote URL loading
- Synthesis model auto-selection per provider

### v1.13.0 - Context Generator Enhancements
- CI/CD documentation integration for context files
- Context7 library integration for external documentation
- Improved symlink handling in project structure
- Better library selection and separation from CI docs

### v1.12.1 - Configuration & Packaging
- Fixed layered configuration with None + getter pattern (commit `8fbf91b`)
- Dry-run mode improvements for context generator
- Package renamed to `ai-code-review-cli` on PyPI
- Container support for local Git reviews

## Domain-Specific Context

- **GitLab Integration**: Supports both GitLab.com and self-hosted instances via custom base URLs
- **GitHub Integration**: Full PR support with API v3 integration (GitHub.com + Enterprise)
- **Forgejo Integration**: Via `pyforgejo` async API. Supports Codeberg and self-hosted. All API fields are `Optional` (upstream API limitation), requiring defensive checks.
- **Local Git Mode**: Direct diff analysis without platform APIs (requires Git in container)
- **AI Provider APIs**: Each provider (Gemini, Gemini-Vertex, OpenAI, Anthropic, Anthropic-Vertex, Ollama) has different auth and rate limiting patterns
- **Token Management**: Cost optimization through adaptive context windows - longer contexts acceptable for better review quality
- **Review Formats**: Output is markdown rendered from structured `CodeReview` Pydantic models via Jinja2 templates (v2.0+)
- **Structured Output**: Main reviews use `with_structured_output(CodeReview)` for type-safe LLM responses (v2.0+)
- **Comment Synthesis**: Uses fast models (Gemini 3 Flash Preview, OpenAI gpt-5-nano, Claude Haiku 4.5) to reduce token costs while maintaining context awareness
- **Template System**: Platform-specific templates (`remote_review.md.j2` for GitLab/GitHub/Forgejo, `local_review.md.j2` for terminal)
- **Vertex AI**: Unified interface — `ChatGoogleGenerativeAI(vertexai=True)` for Gemini, `ChatAnthropicVertex` for Claude. Both require `vertex_project_id` + GCP auth.

## Special Cases & Edge Handling

- **SSL verification**: Can be disabled for self-hosted GitLab instances (`--disable-ssl-verify`)
- **API key security**: `GITLAB_TOKEN` and other API keys should never appear in logs (use `mask_sensitive_data()`)
- **Empty commits**: Draft MRs and empty commits are intentionally skipped without error
- **Directory structure**: The `.ai_review/` directory must be preserved for context file functionality
- **Configuration priority**: CLI args > Environment variables > Config files > Field defaults
- **Interdependent fields**: Never use `default_factory` - use None + getter pattern instead
- **HTTP operations**: Use `httpx` exclusively for all HTTP operations (sync and async) - no aiohttp in new code
- **Context loading**: Remote URL fetching happens at startup (not cached) - synchronous is acceptable
- **Comment filtering**: System notes, bot comments (`forgejo-actions`, `github-actions[bot]`, etc.), and non-author responses filtered from synthesis
- **Forgejo API quirk**: All `pyforgejo` model fields are `typing.Optional` due to upstream API spec — requires defensive `if not (field1 and field2)` checks throughout `forgejo_client.py`
- **Forgejo Actions tokens**: Return 403 on `/user` endpoint — client falls back to `forgejo-actions` username
- **Structured Output Fallback** (v2.0): Ollama and some models don't support `with_structured_output()` - automatic fallback to `StrOutputParser` with legacy format instructions
- **Template Packaging** (v2.0): Jinja2 templates use `PackageLoader("ai_code_review.utils", "review_templates")` for robust resource loading across all installation methods (pip, editable, zipapp). Templates are automatically included in `src/` by hatchling - DO NOT use `force-include` as it causes duplicate file warnings during build
- **LLM Response Types** (v2.0): Always handle `CodeReview`, `dict`, `str`, and `None` - providers may return unexpected types on errors
- **Legacy Review Detection** (v2.0): Reviews from fallback path (StrOutputParser) bypass templating - detected by empty `file_reviews` and specific `overall_assessment` value
