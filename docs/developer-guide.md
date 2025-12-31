# Developer Guide: AI Code Review

Guide for developers who want to understand, modify, or extend the AI Code Review project.

## 📑 Table of Contents

- [🏗️ Project Architecture](#️-project-architecture)
  - [High-Level Overview](#high-level-overview)
  - [Key Design Principles](#key-design-principles)
- [📁 Project Structure](#-project-structure)
  - [Key Files Explained](#key-files-explained)
- [🛠️ Technology Stack](#️-technology-stack)
  - [Core Dependencies](#core-dependencies)
  - [Development Tools](#development-tools)
- [🚀 Complete Diff Fetching System](#-complete-diff-fetching-system)
  - [Overview](#overview)
  - [Architecture](#architecture)
  - [Key Components](#key-components)
  - [Performance Optimizations](#performance-optimizations)
  - [Testing Strategy](#testing-strategy-1)
  - [Extending the System](#extending-the-system)
- [🔧 Common Modification Scenarios](#-common-modification-scenarios)
  - [1. Adding a New Platform](#1-adding-a-new-platform-eg-bitbucket)
  - [2. Modifying AI Prompts](#2-modifying-ai-prompts)
  - [3. Adding New AI Providers](#3-adding-new-ai-providers)
  - [4. Adding Configuration Options](#4-adding-configuration-options)
  - [5. Modifying File Filtering](#5-modifying-file-filtering)
  - [6. Adaptive Context Size Management](#6-adaptive-context-size-management)
  - [7. Project Context Integration](#7-project-context-integration)
  - [8. Extending Skip Review Mechanism](#8-extending-skip-review-mechanism)
- [🧪 Development Workflow](#-development-workflow)
  - [Setup Development Environment](#setup-development-environment)
  - [Testing Strategy](#testing-strategy)
  - [Code Quality Checks](#code-quality-checks)
  - [Debugging Tips](#debugging-tips)
- [📚 Additional Resources](#-additional-resources)

## 🏗️ Project Architecture

### High-Level Overview

```
User/CI → CLI → Review Engine → AI Provider
               ↓              ↓
          Platform Client → GitLab/GitHub/Local Git
               ↓
          Configuration
               ↓
          Models & Data
```

The project follows a **layered architecture** with clear separation of concerns:

- **CLI Layer**: User interface and command-line argument handling
- **Business Logic**: Review orchestration and processing
- **Platform Layer**: GitLab, GitHub, and Local Git abstraction
- **Provider Layer**: AI model abstraction (Gemini, Anthropic, Ollama)
- **Data Layer**: Configuration, models, and platform-agnostic data structures
- **Utils**: Shared utilities, prompts, and exceptions

### Key Design Principles

- **Platform Abstraction**: Support for multiple platforms (GitLab, GitHub, Local Git)
- **Provider Abstraction**: Easy to add new AI providers via LangChain
- **Configuration-First**: All behavior configurable via environment variables
- **Type Safety**: Full type annotations and strict mypy checking
- **Testability**: Comprehensive mocking and testing infrastructure
- **Async-Ready**: Built for async operations where beneficial

## 📁 Project Structure

```
src/ai_code_review/
├── cli.py                      # 🎯 CLI entry point with multi-platform support
├── core/                       # 🧠 Core business logic
│   ├── base_platform_client.py # 🔧 Abstract platform client base
│   ├── gitlab_client.py        # 📡 GitLab API integration
│   ├── github_client.py        # 🐙 GitHub API integration
│   ├── local_git_client.py     # 🔍 Local Git integration
│   └── review_engine.py        # ⚙️  Platform-agnostic review orchestration
├── models/                     # 📋 Data models and validation
│   ├── config.py               # ⚙️  Multi-platform configuration with Pydantic
│   ├── settings_sources.py     # 📂 Custom Pydantic settings sources (YAML config)
│   ├── platform.py             # 🌐 Platform-agnostic data models
│   └── review.py               # 📝 Review data structures (Pydantic models for structured output)
├── providers/                  # 🤖 AI provider implementations
│   ├── base.py                 # 🔧 Abstract base provider
│   ├── anthropic.py            # 🟠 Anthropic Claude implementation
│   ├── gemini.py               # 🟢 Google Gemini implementation
│   └── ollama.py               # 🔵 Ollama local LLM implementation
└── utils/                      # 🛠️  Shared utilities
    ├── constants.py            # 📊 Application constants and defaults
    ├── exceptions.py           # ❌ Custom exceptions
    ├── platform_exceptions.py  # 🚫 Platform-specific exceptions
    ├── prompts.py              # 💬 LangChain prompt templates (structured output)
    ├── templates.py            # 🎨 Jinja2 template engine for review rendering
    ├── review_templates/       # 📄 Jinja2 templates for markdown generation
    │   ├── local_review.md.j2  #    Terminal-friendly format
    │   └── remote_review.md.j2 #    GitLab/GitHub format with collapsible sections
    ├── ssl_utils.py            # 🔒 SSL certificate utilities
    └── validation.py           # ✅ Input validation helpers
```

### Key Files Explained

#### 🎯 `cli.py` - Command Line Interface

- Click-based CLI with **3 main workflows** support
- Handles `--local`, `--platform-provider`, and posting options
- Configuration merging (env vars + CLI args)
- Entry point: `main()` function
- **Modify when:** Adding new CLI options or commands

#### ⚙️ `core/review_engine.py` - Main Business Logic

- Orchestrates the entire review process for **all 3 workflows**
- **Factory pattern** for platform clients (Local/GitLab/GitHub)
- Handles file filtering and diff processing
- Manages AI provider selection and invocation
- Token calculation and content optimization
- **Modify when:** Changing review workflow or adding new platforms

#### 🔧 `core/base_platform_client.py` - Platform Abstraction

- Abstract base class for **all platform types**
- Defines common interface: `get_pull_request_data()`, `post_review()`
- File filtering and content limit logic
- Platform-agnostic data model conversion
- **Implementations:** `GitLabClient`, `GitHubClient`, `ForgejoClient`, `LocalGitClient`

#### 📡 `core/gitlab_client.py` - GitLab Remote Client

- Implements remote GitLab MR analysis via API
- Fetches MR diffs, metadata, and commit information
- Posts review comments back to GitLab
- Handles GitLab API authentication with tokens
- **Modify when:** Adding GitLab-specific features or API fixes

#### 🐙 `core/github_client.py` - GitHub Remote Client

- Implements remote GitHub PR analysis via API
- Fetches PR diffs, metadata, and commit information
- Posts review comments to GitHub
- Handles GitHub API authentication with tokens
- **Modify when:** Adding GitHub-specific features or API fixes

#### `core/forgejo_client.py` - Forgejo Remote Client

- Implements remote Forgejo PR analysis via API
- Fetches PR diffs, metadata, and commit information
- Posts review comments to Forgejo
- Handles Forgejo API authentication with tokens
- **Modify when:** Adding Forgejo-specific features or API fixes

#### 🔍 `core/local_git_client.py` - Local Git Client

- Implements **local Git review functionality**
- Uses `GitPython` for local repository operations (**requires Git binary**)
- Extracts diffs between local changes and target branch
- No authentication required - works with local repos only
- Cannot post reviews (returns mock success)
- **Prerequisites:** Git must be installed and accessible in PATH
- **Modify when:** Extending local Git functionality or diff processing

#### 💬 `utils/prompts.py` - AI Prompt Management

- LangChain prompt templates with **structured output** using Pydantic models
- Uses `llm.with_structured_output(CodeReview)` for type-safe LLM responses
- Chain-of-Thought (CoT) reasoning in system prompts for better analysis
- **Removed format instructions** - structure defined by Pydantic schema
- Fallback to `StrOutputParser` for models without structured output support
- **Modify when:** Improving review reasoning, prompt quality, or tone

#### 🎨 `utils/templates.py` - Jinja2 Template Engine

- Renders structured `CodeReview` objects to platform-specific markdown
- Cached Jinja2 environment for performance (`@functools.cache`)
- Custom filters: `severity_emoji`, `issue_type_emoji`, `risk_emoji`
- Template selection: `local_review.md.j2` vs `remote_review.md.j2`
- **Security**: Uses `autoescape=False` for markdown (XSS mitigated by platforms)
- **Modify when:** Changing review layout, adding new platforms, or custom filters

#### 📄 `utils/review_templates/*.j2` - Review Templates

- **`remote_review.md.j2`**: GitLab/GitHub format with `<details>` collapsible sections
- **`local_review.md.j2`**: Terminal-friendly format without HTML
- Support for MR summary, file reviews, priority issues, code examples
- **Packaged via `PackageLoader`** for robust distribution (editable and built packages)
- **Modify when:** Adjusting review structure, adding new sections, or improving readability

#### ⚙️ `models/config.py` - Configuration System

- **Multi-layered Configuration**: YAML files + Environment variables + CLI arguments
- **YAML Configuration Support**: Auto-detects `.ai_review/config.yml` with custom path support
- Pydantic models for type-safe configuration with comprehensive validation
- **3 platform providers:** `GITLAB`, `GITHUB`, `LOCAL`
- Environment variable validation and Git repository detection
- AI provider and model configuration with intelligent defaults
- **Configuration Priority**: CLI args → Env vars → YAML file → Field defaults
- **Modify when:** Adding new configuration options, platforms, or validation logic

## 🛠️ Technology Stack

### Dependencies

All dependencies with exact versions are defined in `pyproject.toml`. Key dependency categories:

**Core Runtime:**
- **CLI**: Click for command-line interface
- **HTTP**: httpx for sync/async HTTP (GitLab/GitHub APIs, remote files)
- **Platform APIs**: python-gitlab, PyGithub, pyforgejo for VCS integration
- **Git**: GitPython for local repository operations

**AI/LLM:**
- **LangChain ecosystem**: Core framework + provider integrations (Gemini, Anthropic, Ollama)
- **Structured output**: Pydantic models for type-safe LLM responses

**Configuration & Utilities:**
- **Pydantic Settings**: Type-safe configuration with multiple sources (CLI, env, YAML)
- **Jinja2**: Template rendering for review markdown
- **structlog**: Structured logging

**Development:**
- See `[dependency-groups]` in `pyproject.toml` for testing, linting, and type checking tools.

## 🎨 Structured Output Architecture

### Overview

The AI Code Review tool uses **Pydantic-based structured output** with **Jinja2 templating** to generate type-safe, platform-specific reviews. This architecture replaced the previous string-based output parsing system in v2.0.

### Architecture Components

**1. Pydantic Models** (`models/review.py`):

```python
class ReviewComment(BaseModel):
    """Individual code review comment with structured fields."""
    severity: Literal["critical", "major", "minor", "suggestion"]
    issue_type: str
    file_path: str  # Inherited from parent FileReview
    line_number: int | None
    description: str
    suggestion: str | None
    code_example: str | None  # For concrete fixes

class FileReview(BaseModel):
    """Review for a single file."""
    file_path: str
    summary: str
    comments: list[ReviewComment]

class CodeReview(BaseModel):
    """Complete code review with all findings."""
    file_reviews: list[FileReview]
    priority_issues: list[str]
    minor_suggestions: list[str]
    overall_assessment: str
    general_feedback: str = ""
    # Summary fields (optional for local reviews)
    summary: str | None = None
    key_changes: list[str] | None = None
    risk_level: Literal["low", "medium", "high"] | None = None
```

**2. LLM Integration** (`utils/prompts.py`):

```python
def create_review_chain(llm: BaseChatModel, config: Config) -> Runnable:
    """Create review chain with structured output."""
    try:
        # Primary: Use structured output (Gemini, Anthropic, OpenAI)
        structured_llm = llm.with_structured_output(CodeReview)
        prompt = create_review_prompt(...)  # No format instructions
        return prompt | structured_llm
    except (NotImplementedError, AttributeError):
        # Fallback: String output for Ollama or older models
        legacy_prompt = create_legacy_review_prompt(...)  # With format instructions
        return legacy_prompt | llm | StrOutputParser()
```

<<<<<<< HEAD
**3. Template Rendering** (`utils/templates.py`, `utils/review_templates/*.j2`):

```python
@cache
def _get_or_create_environment() -> Environment:
    """Cached Jinja2 environment with custom filters."""
    env = Environment(
        loader=PackageLoader("ai_code_review.utils", "review_templates"),
        autoescape=False,  # Markdown generation
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["severity_emoji"] = _severity_emoji
    env.filters["risk_emoji"] = _risk_emoji
    return env

def render_review(
    review: CodeReview,
    template_type: Literal["gitlab", "github", "local"],
    include_summary: bool = True,
) -> str:
    """Render structured review to platform-specific markdown."""
    env = _get_or_create_environment()
    template_name = "local_review.md.j2" if template_type == "local" else "remote_review.md.j2"
    template = env.get_template(template_name)
    return template.render(review=review, include_summary=include_summary)
```

### Key Benefits

- **Type Safety**: Pydantic validates LLM output structure
- **Separation of Concerns**: Logic (Pydantic) vs Presentation (Jinja2)
- **Platform Flexibility**: Same data, different templates (GitLab/GitHub/Local)
- **Prompt Optimization**: Removed ~2000 tokens of format instructions
- **Robustness**: Automatic fallback for non-structured models
- **Maintainability**: Change layout without touching prompts

### Prompt Engineering

**Structured Output Approach:**
- **No format instructions** - schema defined by Pydantic `Field(description=...)`
- **Focus on reasoning** - Chain-of-Thought (CoT) process in system prompt
- **Quality over format** - More space for few-shot examples and analysis guidance
- **Schema-level hints** - Explicit instructions in Pydantic field descriptions

**Example Pydantic Field:**

```python
code_example: str | None = Field(
    default=None,
    description="REQUIRED for concrete fixes: Code snippet demonstrating the exact fix. "
                "Include for: security vulnerabilities, logic errors, bug fixes, "
                "performance improvements. Omit for: exploratory suggestions, "
                "architectural advice, questions.",
)
```

### Template System

**Remote Template** (`remote_review.md.j2`):
- Collapsible sections using `<details>` tags
- Emoji indicators for severity/risk
- MR summary section (optional)
- File-by-file reviews
- Priority issues and suggestions

**Local Template** (`local_review.md.j2`):
- Terminal-friendly (no HTML)
- Compact format
- File reviews without nesting
- Simpler structure

**Template Packaging:**
- Uses `PackageLoader` for robust distribution
- Works with editable installs (`pip install -e .`)
- Works with built packages (wheel/sdist)
- Forced inclusion in `pyproject.toml`:
  ```toml
  [tool.hatch.build.targets.wheel.force-include]
  "src/ai_code_review/utils/review_templates" = "ai_code_review/utils/review_templates"
  ```

### Fallback Strategy

**Legacy String Output:**
- For Ollama models or LLMs without structured output support
- Uses `create_legacy_review_prompt()` with format instructions
- Outputs markdown string directly (bypasses templates)
- Detected by checking for empty `file_reviews` and specific markers

### Common Issues

**1. LLM Returns Unexpected Type:**
```python
# Handled in review_engine.py
if isinstance(review_response, CodeReview):
    review = review_response
elif isinstance(review_response, dict):
    review = CodeReview.model_validate(review_response)
elif review_response is None:
    raise AIProviderError("LLM returned None")
else:
    raise AIProviderError(f"Unexpected type: {type(review_response)}")
```

**2. Template Not Found (Distribution Issue):**
- Ensure `PackageLoader` is used (not `FileSystemLoader`)
- Verify `force-include` in `pyproject.toml`
- Test with `pip install -e .` and `pip install dist/*.whl`

**3. Markdown Breakage (Nested Backticks):**
- Use 4 backticks (````) in templates for code fences
- Prevents LLM-generated triple backticks from breaking structure

### Extending the System

**Add New Template:**

```python
# 1. Create template: src/ai_code_review/utils/review_templates/slack_review.md.j2
# 2. Add template type
def render_review(
    review: CodeReview,
    template_type: Literal["gitlab", "github", "local", "slack"],
    ...
) -> str:
    if template_type == "slack":
        template_name = "slack_review.md.j2"
    ...
```

**Add Custom Filter:**

```python
# In utils/templates.py
def _custom_filter(value: str) -> str:
    """Custom Jinja2 filter."""
    return value.upper()

@cache
def _get_or_create_environment() -> Environment:
    env = Environment(...)
    env.filters["custom_filter"] = _custom_filter
    return env
```

**Modify Pydantic Schema:**

```python
# In models/review.py
class CodeReview(BaseModel):
    # Add new field
    security_score: int | None = Field(
        default=None,
        description="Security assessment score from 0-100. Higher is better.",
        ge=0,
        le=100,
    )
```

## 🚀 Complete Diff Fetching

### Overview

GitLab and GitHub APIs may omit large files from diff responses. To ensure complete coverage, the platform clients fetch diffs via HTTP `.diff` endpoints with automatic fallback to the API if needed.

### Implementation

**URL Format:**
- GitHub: `https://github.com/owner/repo/pull/123.diff`
- GitHub Enterprise: `https://github.company.com/owner/repo/pull/123.diff`
- GitLab: `https://gitlab.com/project/-/merge_requests/123.diff`

**Parsing:**
- Uses [`unidiff`](https://github.com/matiasb/python-unidiff) library for robust diff parsing
- Automatically detects binary files via diff content patterns (e.g., "Binary files differ")
- Applies user exclusion patterns after parsing
- Respects `max_files` configuration limit

**Fallback Strategy:**
1. Try HTTP `.diff` endpoint
2. On failure (timeout, error, or no results): fall back to platform API
3. Transparent to users - always get best available data

**Configuration:**
```yaml
diff_download_timeout: 30  # Timeout for HTTP diff download (seconds, default: 30)
```

**Note**: Platform APIs filter binary content from `.diff` endpoints, so large diffs are typically small text-only content.

## 🔧 Common Modification Scenarios

### 1. Understanding the 3 Use Cases

The tool now supports **3 distinct workflows**:

1. **Local Reviews**: `LocalGitClient` - Reviews local Git changes using GitPython
2. **Remote Reviews**: `GitLabClient`/`GitHubClient` - Reviews existing MRs/PRs via API
3. **CI Integration**: Same as remote but with `--post-review` flag

All clients implement `BasePlatformClient` interface for consistency.

### 2. Adding a New Platform (e.g., Bitbucket)

**Files to modify:**

1. **Add Platform Provider** (`models/config.py`):

```python
class PlatformProvider(str, Enum):
    GITLAB = "gitlab"
    GITHUB = "github"
    LOCAL = "local"          # Already added!
    BITBUCKET = "bitbucket"  # NEW
```

1. **Create Platform Client** (`core/bitbucket_client.py`):

```python
class BitbucketClient(BasePlatformClient):
    """Bitbucket API client implementation."""

    async def get_pull_request_data(self) -> PullRequestData:
        # Implement Bitbucket API calls
        pass

    async def post_review(self, review_content: str) -> None:
        # Implement posting to Bitbucket
        pass
```

1. **Update Factory** (`core/review_engine.py`):

```python
def _create_platform_client(self) -> PlatformClientInterface:
    if self.config.platform_provider == PlatformProvider.BITBUCKET:
        return BitbucketClient(self.config)
    # ... other platforms
```

1. **Add Configuration** (`models/config.py`):

```python
# Bitbucket configuration
bitbucket_token: str | None = Field(default=None)
bitbucket_url: str = Field(default="https://api.bitbucket.org/2.0")
```

1. **Add Tests** (`tests/unit/test_bitbucket_client.py`):

Create comprehensive test suite following existing patterns.

### 3. Modifying AI Prompts

**File:** `src/ai_code_review/utils/prompts.py`

The prompt system supports **3 different output formats**:

1. **Full Format** (remote reviews): Collapsible sections with MR summary
2. **Compact Format** (remote reviews): No MR summary, technical focus
3. **Local Format** (local reviews): Terminal-friendly, no collapsible sections

#### Current Structure

```python
# Format templates for different review types
_FORMAT_EXAMPLE_FULL = """## AI Code Review
### 📋 MR Summary
<details><summary>Click to expand</summary>..."""

_FORMAT_EXAMPLE_COMPACT = """## AI Code Review
### 🔍 Detailed Code Review
Technical analysis without summary..."""

_FORMAT_EXAMPLE_LOCAL = """## 🔍 Code Analysis
Brief analysis for terminal display

## 📂 File Reviews
File-by-file review

## ✅ Summary
Key findings and recommendations"""

def create_system_prompt(include_mr_summary: bool = True, local_mode: bool = False) -> str:
    """System prompt with format-specific instructions"""
    # Different instructions for local vs remote reviews

def create_review_prompt(include_mr_summary: bool = True, local_mode: bool = False) -> ChatPromptTemplate:
    """User prompt template with format selection"""
    if local_mode:
        format_example = _FORMAT_EXAMPLE_LOCAL
    else:
        format_example = _FORMAT_EXAMPLE_FULL if include_mr_summary else _FORMAT_EXAMPLE_COMPACT

# Helper functions for modular content processing
def _extract_diff_content(input_data: dict[str, Any]) -> str:
def _create_language_hint_section(input_data: dict[str, Any]) -> str:
def _create_project_context_section(input_data: dict[str, Any]) -> str:
```

#### How to Modify Prompts

##### Example 1: Add new output format

```python
# 1. Create new format template
_FORMAT_EXAMPLE_SECURITY = """## 🔒 Security Review
### 🚨 Critical Security Issues
High-priority vulnerabilities requiring immediate attention

### ⚠️ Security Considerations
Medium-priority security improvements

### ✅ Security Recommendations
Best practices and preventive measures"""

# 2. Update system prompt function
def create_system_prompt(include_mr_summary: bool = True, local_mode: bool = False, security_focus: bool = False) -> str:
    if security_focus:
        return """You are a senior security engineer focused on code security.
        Prioritize identifying vulnerabilities, security anti-patterns..."""
    # ... existing logic

# 3. Update review prompt function
def create_review_prompt(include_mr_summary: bool = True, local_mode: bool = False, security_focus: bool = False) -> ChatPromptTemplate:
    if security_focus:
        format_example = _FORMAT_EXAMPLE_SECURITY
    elif local_mode:
        format_example = _FORMAT_EXAMPLE_LOCAL
    # ... existing logic
```

##### Example 2: Add new helper function

```python
def _create_security_context_section(input_data: dict[str, Any]) -> str:
    """Create security context section if security data is provided."""
    security_context = input_data.get("security_context")
    if security_context and security_context.strip():
        return f"## 🔒 Security Context\n{security_context}"
    return ""

# Add to _build_chain_inputs()
def _build_chain_inputs(include_mr_summary: bool, local_mode: bool) -> dict[str, Any]:
    return {
        "system_prompt": _create_system_prompt_func(include_mr_summary, local_mode),
        "security_context_section": _create_security_context_section,  # NEW
        # ... existing helpers
    }
```

**Testing Prompt Changes:**

```bash
# Test with dry run
ai-code-review group/project 123 --dry-run

# Test with real AI but no posting
ai-code-review group/project 123

# Test specific scenarios
ai-code-review group/project 123 --language-hint python --exclude-files "test_*"

# Test review format options
ai-code-review group/project 123 --no-mr-summary --dry-run  # Short format
ai-code-review group/project 123 --dry-run                  # Full format (default)
```

### 4. Review Format Configuration

**Files:** `src/ai_code_review/models/config.py`, `src/ai_code_review/cli.py`, `src/ai_code_review/utils/prompts.py`

The project supports **3 review formats** optimized for different workflows:

#### Available Formats

**1. Full Format (Remote Reviews - Default):**
- 📋 **MR Summary**: High-level change overview with collapsible sections
- 📝 **Detailed Code Review**: Technical analysis
- ✅ **Summary**: Key findings and recommendations

**2. Compact Format (Remote Reviews - `--no-mr-summary`):**
- 📝 **Detailed Code Review**: Technical analysis (main focus)
- ✅ **Summary**: Key findings and recommendations

**3. Local Format (Local Reviews - `--local`):**
- 🔍 **Code Analysis**: Brief technical analysis
- 📂 **File Reviews**: File-by-file review
- ✅ **Summary**: Key findings and recommendations
- **No collapsible sections** - optimized for terminal display

#### Configuration Methods

**CLI Flags:**
```bash
# Local format (terminal-friendly)
ai-code-review --local

# Remote formats
ai-code-review group/project 123                  # Full format (default)
ai-code-review group/project 123 --no-mr-summary  # Compact format
```

**Environment Variable:**
```bash
export INCLUDE_MR_SUMMARY=false  # Enable compact format for remote reviews
export INCLUDE_MR_SUMMARY=true   # Enable full format (default)
```

**Programmatic Configuration:**
```python
from ai_code_review.models.config import Config, PlatformProvider

# Local format (automatic when using LOCAL platform)
config = Config(platform_provider=PlatformProvider.LOCAL)

# Remote formats
config = Config(include_mr_summary=False)  # Compact
config = Config()                          # Full format (default)
```

#### Format Implementation Details

The format configuration affects:

1. **Prompt Templates** (`utils/prompts.py`):
   ```python
   # Constants for all 3 formats
   _FORMAT_EXAMPLE_FULL = """## AI Code Review
   ### 📋 MR Summary
   ### Detailed Code Review
   ### ✅ Summary"""

   _FORMAT_EXAMPLE_COMPACT = """## AI Code Review
   ### Detailed Code Review
   ### ✅ Summary"""

   _FORMAT_EXAMPLE_LOCAL = """## 🔍 Code Analysis
   ### 📂 File Reviews
   ### ✅ Summary"""

   # Format selection logic
   def create_review_prompt(include_mr_summary: bool = True, local_mode: bool = False) -> ChatPromptTemplate:
       if local_mode:
           format_example = _FORMAT_EXAMPLE_LOCAL
       else:
           format_example = _FORMAT_EXAMPLE_FULL if include_mr_summary else _FORMAT_EXAMPLE_COMPACT
   ```

2. **System Prompts** (conditional based on format and mode)
3. **Mock Reviews** (format-aware for dry-run testing)

#### Testing Format Options

```bash
# Test all 3 formats
ai-code-review --local --dry-run                           # Local format
ai-code-review group/project 123 --dry-run                 # Full remote format
ai-code-review group/project 123 --dry-run --no-mr-summary # Compact remote format

# Integration testing
uv run pytest tests/unit/test_prompts.py -k "local_mode" -v
uv run pytest tests/unit/test_prompts.py -k "mr_summary" -v
uv run pytest tests/unit/test_review_engine.py -k "format" -v
```

### 5. YAML Configuration Architecture

**Files:** `src/ai_code_review/models/config.py`, `src/ai_code_review/cli.py`

The YAML configuration system provides a **layered configuration approach** that prioritizes flexibility while maintaining security and usability.

#### Configuration Flow

**1. Configuration Loading with Pydantic Settings Sources:**

The configuration system uses Pydantic Settings v2's native `settings_customise_sources` for proper priority handling:

```python
# In Config class (src/ai_code_review/models/config.py)
@classmethod
def settings_customise_sources(
    cls,
    settings_cls: type[BaseSettings],
    init_settings: PydanticBaseSettingsSource,
    env_settings: PydanticBaseSettingsSource,
    dotenv_settings: PydanticBaseSettingsSource,
    file_secret_settings: PydanticBaseSettingsSource,
) -> tuple[PydanticBaseSettingsSource, ...]:
    """Configure settings sources priority.
    
    Priority order (first = highest):
    1. init_settings - CLI arguments passed to constructor
    2. env_settings - Environment variables
    3. dotenv_settings - .env file
    4. ConfigFileSettingsSource - YAML config file
    5. field defaults (implicit)
    """
    sources = [init_settings, env_settings, dotenv_settings]
    
    # Add config file source unless disabled
    if not no_config_file:
        sources.append(ConfigFileSettingsSource(settings_cls, config_path=config_path))
    
    return tuple(sources)
```

**2. YAML Config Loading (ConfigFileSettingsSource):**

```python
# In src/ai_code_review/models/settings_sources.py
class ConfigFileSettingsSource(PydanticBaseSettingsSource):
    """Settings source that loads from YAML config file.
    
    Supports:
    - Auto-detection of .ai_review/config.yml
    - Explicit config file path via constructor
    - Graceful handling of missing files (returns empty dict)
    - Validation of YAML syntax and structure
    """
    
    def _load_yaml(self) -> dict[str, Any]:
        if not self._config_path.exists():
            if self._require_exists:
                raise ValueError(f"Config file not found: {self._config_path}")
            return {}
        
        with open(self._config_path) as f:
            data = yaml.safe_load(f) or {}
            if not isinstance(data, dict):
                raise ValueError("Config file must contain a YAML object")
            return data
    
    def __call__(self) -> dict[str, Any]:
        return self._load_yaml()
```

**3. CLI Argument Mapping:**

```python
# Config.from_cli_args() maps Click CLI names to Config field names
config = Config.from_cli_args(cli_kwargs)

# Internally uses CLI_TO_CONFIG_MAP for name translation:
# CLI parameter names now match Config field names directly
# Legacy aliases are maintained for backward compatibility:
#   --provider → --ai-provider
#   --model → --ai-model
#   --platform → --platform-provider
#   --ollama-url → --ollama-base-url
#   --context-file → --project-context-file
#   --team-context → --team-context-file
}
```

#### YAML Implementation Details

**YAML Schema Validation:**

```python
# All config fields support YAML format conversion
class Config(BaseSettings):
    # List fields support both string and list formats
    exclude_patterns: list[str] = Field(
        default_factory=lambda: _DEFAULT_EXCLUDE_PATTERNS.copy()
    )

    # YAML: exclude_patterns: ["*.lock", "node_modules/**"]
    # ENV:  EXCLUDE_PATTERNS=*.lock,node_modules/**
    # CLI:  --exclude-files "*.lock" --exclude-files "node_modules/**"
```

**Error Handling and Validation:**

```python
# Comprehensive error handling for config files
try:
    data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config file must contain a YAML object")
except yaml.YAMLError as e:
    raise ValueError(f"Invalid YAML syntax: {e}")
except OSError as e:
    raise ValueError(f"Failed to read config file: {e}")
```

**Security Design:**

- **No Secrets in YAML**: API keys and tokens must use environment variables
- **Path Validation**: Validates config file paths for security
- **Schema Enforcement**: Pydantic validation prevents invalid configurations

#### Adding New Configuration Options

**Step 1: Add field to Config class:**

```python
class Config(BaseSettings):
    # New configuration option
    new_feature_enabled: bool = Field(
        default=True,
        description="Enable the new feature functionality"
    )

    # With validation if needed
    @field_validator("new_feature_enabled")
    @classmethod
    def validate_new_feature(cls, v: bool, info: ValidationInfo) -> bool:
        # Custom validation logic
        return v
```

**Step 2: Update CLI arguments:**

```python
@click.option(
    "--enable-new-feature/--disable-new-feature",
    default=None,
    help="Enable/disable new feature"
)
def main(..., enable_new_feature: bool | None = None):
    cli_args["new_feature_enabled"] = enable_new_feature
```

**Step 3: Update configuration example:**

```yaml
# .ai_review/config.yml.example
# New Feature Configuration
new_feature_enabled: true    # Enable new feature (default: true)
```

**Step 4: Add tests:**

```python
def test_new_feature_config_loading(tmp_path, monkeypatch):
    """Test YAML config loading for new feature."""
    # Create a temp config file
    config_file = tmp_path / "config.yml"
    config_file.write_text("new_feature_enabled: false")
    
    # Test that config file is loaded correctly
    config = Config(config_file=str(config_file))
    assert config.new_feature_enabled == False
```

### 5. Modifying File Filtering

**File:** `src/ai_code_review/models/config.py`

Current filtering happens in `get_default_exclude_patterns()`:

```python
def get_default_exclude_patterns() -> list[str]:
    return [
        "*.lock",              # Lockfiles
        "*.min.js",            # Minified files
        "node_modules/**",     # Dependencies
        "__pycache__/**",      # Python cache
        "dist/**",             # Build output
        # Add new patterns here
        "*.generated.ts",      # Generated TypeScript
        "**/migrations/**",    # Database migrations
        "coverage/**",         # Coverage reports
    ]
```

**Testing File Filtering:**

```bash
# Test local filtering
ai-code-review --local --exclude-files "*.test.*,docs/**"

# Test remote filtering
ai-code-review group/project 123 --exclude-files "*.test.*" --exclude-files "docs/**"

# Test with different file limits
ai-code-review --local --max-files 5 --max-file-context 1000
```

### 6. Adaptive Context Size Management

**Files:**
- `src/ai_code_review/providers/`
- `src/ai_code_review/core/review_engine.py`
- `src/ai_code_review/utils/constants.py`

The **Adaptive Context Size** system dynamically calculates optimal context window sizes for different AI providers based on the total content being processed.

#### Context Size Calculation Process

**1. Centralized Constants** (`utils/constants.py`):
```python
# Token estimation constants
SYSTEM_PROMPT_ESTIMATED_CHARS = 500
CHARS_TO_TOKENS_RATIO = 2.5

# Auto big-diffs threshold
AUTO_BIG_DIFFS_THRESHOLD_CHARS = 60000

# Derived constants
SYSTEM_PROMPT_ESTIMATED_TOKENS = int(SYSTEM_PROMPT_ESTIMATED_CHARS / CHARS_TO_TOKENS_RATIO)  # 200
```

**2. Total Content Calculation** (`review_engine.py`):
```python
# Calculate total content size including all components
project_context = self._get_project_context(pr_data)
project_context_chars = len(project_context) if project_context else 0
system_prompt_chars = SYSTEM_PROMPT_ESTIMATED_CHARS

total_content_chars = diff_size_chars + project_context_chars + system_prompt_chars

# Use total content for context window calculation
context_window_size = self.ai_provider.get_adaptive_context_size(
    diff_size_chars, project_context_chars, system_prompt_chars
)
```

**3. Provider-Specific Logic** (all providers):
```python
def get_adaptive_context_size(
    self,
    diff_size_chars: int,
    project_context_chars: int = 0,
    system_prompt_chars: int = SYSTEM_PROMPT_ESTIMATED_CHARS,
) -> int:
    # Calculate total content size
    total_content_chars = diff_size_chars + project_context_chars + system_prompt_chars

    # Provider-specific thresholds based on total content
    if total_content_chars > large_threshold:
        return large_context_size
    # ... provider-specific logic
```

#### Provider Context Limits

| **Provider** | **Standard** | **Large** | **Max** | **Strategy** |
|--------------|-------------|-----------|---------|--------------|
| **Ollama**   | 16K | 24K | 24K | Conservative (local compute) |
| **Anthropic** | 64K | 150K | 200K | Generous (cloud, high quality) |
| **Gemini**   | 64K | 256K | 512K | Very generous (massive context) |
| **OpenAI**   | 64K | 256K | 400K | Very generous (GPT-5.x 1M context) |

#### Key Benefits

- **Precise Calculation**: Considers all content (diff + context + prompts)
- **No Magic Numbers**: Centralized constants prevent desynchronization
- **Auto Big-Diffs**: Automatically enables larger contexts when content > 60K chars
- **Better Resource Usage**: Optimal context allocation per provider
- **Comprehensive Logging**: Token distribution breakdown for debugging

#### Modifying Context Behavior

**Change estimation constants:**
```python
# utils/constants.py
SYSTEM_PROMPT_ESTIMATED_CHARS = 750        # Increase if prompts grow
CHARS_TO_TOKENS_RATIO = 3.0                # Adjust based on provider analysis
AUTO_BIG_DIFFS_THRESHOLD_CHARS = 80000     # Raise threshold for auto big-diffs
```

**Add new provider thresholds:**
```python
# providers/new_provider.py
def get_adaptive_context_size(self, diff_size_chars: int, ...) -> int:
    total_content_chars = diff_size_chars + project_context_chars + system_prompt_chars

    if total_content_chars > 100_000:
        return 128_000  # Custom large threshold
    else:
        return 32_000   # Custom standard
```

**Debug context calculations:**
```bash
LOG_LEVEL=DEBUG ai-code-review project/123
# Shows: diff_chars=50000, project_context_chars=15000, total_estimated_tokens=26000
# Also shows: auto_big_diffs_activated=true (when total > 60K chars)
```

### 7. Project Context Integration

**Files:** `src/ai_code_review/core/review_engine.py`, `src/ai_code_review/models/config.py`, `src/ai_code_review/cli.py`

The **Project Context** feature allows AI reviews to understand project-specific patterns, architecture, and "gotchas".

#### Project Context Integration Process

1. **Configuration** (`models/config.py`):
   ```python
   enable_project_context: bool = Field(
       default=True,
       description="Enable loading project context from .ai_review/project.md file",
   )
   project_context_file: str = Field(
       default=".ai_review/project.md",
       description="Path to project context file (relative to repository root)",
   )
   ```

2. **CLI Integration** (`cli.py`):
   ```python
   @click.option(
       "--enable-project-context/--no-project-context",
       default=None,
       help="Enable/disable loading project context",
   )
   ```

3. **Context Loading** (`core/review_engine.py`):
   ```python
   def _load_project_context_file(self) -> str | None:
       """Load project context from configured project context file."""
       context_file_path = self.config.project_context_file
       # Safe file loading with error handling...

   def _get_project_context(self, pr_data: PullRequestData | None = None) -> str:
       """Get project context for AI review."""
       if self.config.enable_project_context:
           project_context_content = self._load_project_context_file()
           if project_context_content:
               context_parts.append("**Project Context:**")
               context_parts.append(project_context_content)
   ```

4. **Prompt Integration** (`utils/prompts.py`):
   ```python
   def _create_project_context_section(input_data: dict[str, Any]) -> str:
       """Create project context section if context is provided."""
       context = input_data.get("context")  # From _get_project_context()
       if context and context.strip():
           return f"## Project Context\n{context}"
       return ""
   ```

#### Key Design Decisions

- **Default Enabled**: Automatically loads if `.ai_review/project.md` exists
- **Safe Loading**: Graceful fallback if file doesn't exist or can't be read
- **Environment Control**: Can be disabled via `ENABLE_PROJECT_CONTEXT=false`
- **CLI Override**: Explicit control with `--project-context`/`--no-project-context`
- **Context Position**: Injected between language hint and diff content in prompts

#### Extending the Feature

**Add new context sources:**
```python
def _load_additional_context(self) -> str:
    """Load context from other sources (README.md, etc.)"""
    # Implementation for README.md, .cursorrules, etc.

def _get_project_context(self, mr_data: MergeRequestData | None = None) -> str:
    context_parts = []

    if self.config.enable_project_context:
        # Existing .ai_review/project.md loading
        project_context = self._load_project_context_file()
        if project_context:
            context_parts.append(project_context)

        # NEW: Additional context sources
        additional_context = self._load_additional_context()
        if additional_context:
            context_parts.append(additional_context)
```

**Add external context URLs:**
```python
enable_external_context: bool = Field(default=False)
external_context_url: str | None = Field(default=None)

async def _fetch_external_context(self) -> str | None:
    """Fetch context from external URL (docs site, wiki, etc.)"""
    if not self.config.enable_external_context or not self.config.external_context_url:
        return None
    # HTTP fetch implementation...
```

**Use custom context file paths:**
```python
# Via environment variable
PROJECT_CONTEXT_FILE=docs/ai-context.md

# Via CLI (future implementation)
ai-code-review --project-context-file docs/ai-context.md project/123

# Via config object
config = Config(
    gitlab_token="token",
    project_context_file="custom/path/context.md"
)
```

#### Testing

The feature has comprehensive test coverage in `tests/unit/test_review_engine.py`:

- ✅ Context loading (file exists, not exists, empty)
- ✅ Configuration integration (enabled/disabled)
- ✅ CLI flag handling
- ✅ Integration with review generation

Run specific tests:
```bash
uv run pytest tests/unit/test_review_engine.py -k "project_context" -v
```

### 8. Extending Skip Review Mechanism

The **Skip Review mechanism** is designed to be extensible for organization-specific automation patterns.

#### Architecture Overview

```python
# Core implementation in review_engine.py
def should_skip_review(self, pr_data: PullRequestData) -> tuple[bool, str | None, str | None]:
    """
    Returns: (should_skip, reason, trigger)
    - should_skip: Boolean indicating if review should be skipped
    - reason: Category of skip (keyword, pattern, bot_author, etc.)
    - trigger: Specific trigger that caused the skip
    """
```

#### Skip Detection Logic Flow

```python
# Priority order (first match wins):
1. Keywords in title/description → "keyword"
2. Regex patterns in title → "pattern"
3. Documentation patterns (if enabled) → "documentation_pattern"
4. Bot authors → "bot_author"
5. Documentation-only files → "documentation_only"
```

#### Adding Custom Skip Criteria

**1. Custom Keywords** (`models/config.py`):

```python
# Extend SkipReviewConfig with organization-specific keywords
class SkipReviewConfig(BaseModel):
    keywords: list[str] = [
        "[skip review]", "[no review]", "[automated]", "[bot]",
        # Add organization-specific keywords
        "[hotfix]", "[emergency]", "[security-patch]",
        "[saltar revisión]",  # International support
    ]
```

**2. Custom Regex Patterns** (`models/config.py`):

```python
class SkipReviewConfig(BaseModel):
    patterns: list[str] = [
        # Built-in patterns...
        "^(chore|build|ci|feat|fix)\\(deps?\\):",

        # Add organization patterns
        "^\\[JIRA-\\d+\\] automated",     # JIRA tickets
        "^hotfix/automated-",              # Automated hotfixes
        "^security-patch:",                # Security patches
        "^i18n\\(.*\\):",                 # Internationalization
    ]
```

**3. Custom Bot Detection** (`models/config.py`):

```python
class SkipReviewConfig(BaseModel):
    bot_authors: list[str] = [
        # Built-in bots...
        "dependabot[bot]", "renovate[bot]",

        # Add organization bots
        "company-deploy-bot",
        "security-scanner[bot]",
        "translation-bot",
        "ci-automation@company.com",
    ]
```

**4. Advanced Custom Detection** (`core/review_engine.py`):

Add custom detection logic in the `should_skip_review` method:

```python
def should_skip_review(self, pr_data: PullRequestData) -> tuple[bool, str | None, str | None]:
    """Enhanced skip detection with custom logic."""

    # ... existing detection logic ...

    # CUSTOM: Skip if MR has specific labels (GitLab only)
    if hasattr(pr_data.info, 'labels') and pr_data.info.labels:
        skip_labels = {'automated', 'bot', 'dependencies', 'security-patch'}
        if any(label in skip_labels for label in pr_data.info.labels):
            return True, "label", f"label:{','.join(pr_data.info.labels)}"

    # CUSTOM: Skip if commit count is very high (likely generated)
    if pr_data.commit_count > 50:
        return True, "high_commit_count", f"commits:{pr_data.commit_count}"

    # CUSTOM: Skip if all files are in specific directories
    generated_dirs = {'generated/', 'dist/', 'build/', '.next/'}
    if pr_data.diffs and all(
        any(diff.file_path.startswith(gen_dir) for gen_dir in generated_dirs)
        for diff in pr_data.diffs
    ):
        return True, "generated_files", "generated_directories"

    # CUSTOM: Skip based on file size (very large auto-generated files)
    large_files = [
        diff for diff in pr_data.diffs
        if len(diff.diff) > 10000  # Very large diffs
    ]
    if len(large_files) > 5:  # Many large files
        return True, "large_files", f"large_files:{len(large_files)}"

    return False, None, None
```

#### Configuration Integration

**1. Add to Default Configuration** (`models/config.py`):

```python
@field_validator("patterns", "documentation_patterns")
@classmethod
def validate_patterns(cls, patterns: list[str]) -> list[str]:
    """Validate that all patterns compile as valid regex."""
    validated_patterns = []
    for pattern in patterns:
        try:
            re.compile(pattern)
            validated_patterns.append(pattern)
        except re.error as e:
            # Organization-specific: log warnings but continue
            logger.warning(f"Invalid skip pattern: {pattern} - {e}")
    return validated_patterns
```

**2. Environment Variable Support** (`models/config.py`):

```python
# Add new environment variables
class Config(BaseSettings):
    # ... existing fields ...

    # Custom skip configuration
    skip_on_high_commit_count: bool = False
    skip_commit_threshold: int = 50
    skip_generated_directories: bool = True

    model_config = SettingsConfigDict(
        env_prefix="",
        case_sensitive=False,
        # Map custom environment variables
        extra="ignore",
    )
```

#### Testing Custom Skip Logic

**1. Unit Tests** (`tests/unit/test_skip_review.py`):

```python
class TestCustomSkipLogic:
    """Test custom skip detection logic."""

    def test_skip_high_commit_count(self) -> None:
        """Test skipping PRs with very high commit count."""
        # Create PR data with many commits
        pr_data = create_pr_data_with_commits(commit_count=75)

        config = Config(skip_review=SkipReviewConfig(enabled=True))
        engine = ReviewEngine(config)

        should_skip, reason, trigger = engine.should_skip_review(pr_data)

        assert should_skip is True
        assert reason == "high_commit_count"
        assert trigger == "commits:75"

    def test_skip_generated_directories(self) -> None:
        """Test skipping PRs with only generated files."""
        pr_data = create_pr_data_with_files([
            "generated/api.ts",
            "dist/bundle.js",
            "build/output.css"
        ])

        # ... test implementation
```

**2. Integration Tests**:

```bash
# Test custom skip logic with real data
ai-code-review --test-skip-only project/123 --dry-run

# Test with custom config
ai-code-review --config-file custom-skip-config.yml --test-skip-only project/123
```

#### Adding New Skip Reasons

**1. Extend Exit Handling** (`cli.py`):

```python
# Handle new skip reasons with specific messaging
except ReviewSkippedError as e:
    if "high_commit_count" in str(e):
        click.echo("⚡ Skipped: Too many commits (likely auto-generated)", err=True)
    elif "generated_files" in str(e):
        click.echo("⚡ Skipped: Only generated/build files changed", err=True)
    else:
        click.echo(f"⚡ Skipped: {e}", err=True)

    sys.exit(EXIT_CODE_SKIPPED)
```

**2. Enhanced Logging** (`core/review_engine.py`):

```python
# Add structured logging for skip reasons
logger.info(
    "Review skipped",
    reason=skip_reason,
    trigger=skip_trigger,
    pr_id=pr_data.info.id,
    author=pr_data.info.author,
    file_count=pr_data.file_count,
    commit_count=pr_data.commit_count,
)
```

#### Key Extension Points

- **Detection Logic**: `should_skip_review()` method
- **Configuration**: `SkipReviewConfig` model
- **Patterns**: YAML configuration files
- **Testing**: Comprehensive test coverage in `test_skip_review.py`
- **CLI Integration**: `--test-skip-only` for debugging
- **Logging**: Structured logs for monitoring and analytics

#### Best Practices

1. **Gradual Rollout**: Test new skip logic with `--test-skip-only` first
2. **Monitoring**: Log skip decisions for analysis and tuning
3. **Fallback**: Always allow manual override with `--no-skip-detection`
4. **Documentation**: Update team docs when adding custom patterns
5. **Testing**: Write unit tests for all custom skip logic

## 🧪 Development Workflow

### Setup Development Environment

```bash
# Clone and setup
git clone https://gitlab.com/redhat/edge/ci-cd/ai-code-review.git
cd ai-code-review

# Install with development dependencies
uv sync --dev

# Install pre-commit hooks
uv run pre-commit install

# Run all quality checks
uv run ruff check . --fix
uv run ruff format .
uv run mypy src/
uv run pytest
```

### Testing Strategy

#### Unit Tests

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=src --cov-report=html

# Run specific test file
uv run pytest tests/unit/test_prompts.py -v

# Test specific function
uv run pytest tests/unit/test_prompts.py::test_create_review_chain -v
```

#### Integration Testing

```bash
# Test local reviews (no tokens needed!)
ai-code-review --local --dry-run             # Mock local review
ai-code-review --local                       # Real local review with AI

# Test remote reviews
GITLAB_TOKEN=your_token ai-code-review group/project 123 --dry-run
GITHUB_TOKEN=your_token ai-code-review --platform-provider github owner/repo 456 --dry-run

# Test with Ollama locally
ollama serve  # In another terminal
ai-code-review --local --ai-provider ollama  # Local review with local AI
ai-code-review group/project 123 --ai-provider ollama  # Remote review with local AI

# Test health checks
AI_API_KEY=your_key ai-code-review --health-check
```

### Code Quality Checks

Pre-commit runs automatically, but you can run manually:

```bash
# Format and lint
uv run ruff check . --fix
uv run ruff format .

# Type checking
uv run mypy src/

# Security scanning
uv run bandit -r src/

# Run all pre-commit checks
uv run pre-commit run --all-files
```

### Debugging Tips

#### Enable Debug Logging

```bash
# Local review debugging
LOG_LEVEL=DEBUG ai-code-review --local

# Remote review debugging
LOG_LEVEL=DEBUG ai-code-review group/project 123

# Debug structured output (shows LLM response type)
LOG_LEVEL=DEBUG ai-code-review project/123 2>&1 | grep "structured_output"

# In code
import structlog
logger = structlog.get_logger()
logger.debug("Debug message", extra_data="value")
```

#### Test Individual Components

```python
# Test configuration
from ai_code_review.models.config import Config
config = Config()
print(config.ai_provider, config.ai_model)

# Test AI provider
from ai_code_review.providers.gemini import GeminiProvider
provider = GeminiProvider(config)
print(provider.is_available())

# Test prompts
from ai_code_review.utils.prompts import create_review_chain
chain = create_review_chain(provider.client)
result = chain.invoke({"diff": "test diff", "language": "python"})
```

#### Common Issues

**"Module not found" errors:**
```bash
# Make sure you're in the right environment
which python
# Should show: .../ai-code-review/.venv/bin/python

# Reinstall in development mode
uv sync --dev
```

**Type checking errors:**
```bash
# Run mypy on specific file
uv run mypy src/ai_code_review/providers/gemini.py

# Ignore specific error (last resort)
# type: ignore[error-code]
```

## 📚 Additional Resources

### Project Documentation

- **User Guide**: `docs/user-guide.md` - How to use the tool
- **Specifications**: `SPECS.md` - Detailed requirements and architecture
- **README**: `README.md` - Quick start and overview

### External Documentation

- **LangChain**: <https://python.langchain.com/docs/> - AI framework documentation
- **Pydantic**: <https://docs.pydantic.dev/latest/> - Data validation library
- **Click**: <https://click.palletsprojects.com/> - CLI framework
- **GitLab API**: <https://docs.gitlab.com/ee/api/> - GitLab REST API reference

### Getting Help

- **Issues**: <https://gitlab.com/redhat/edge/ci-cd/ai-code-review/-/issues>
- **Discussions**: Use GitLab Issues for questions and discussions
- **Code Review**: All changes require MR review before merging

---

**Happy coding!** 🚀
