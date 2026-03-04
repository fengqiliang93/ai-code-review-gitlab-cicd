# Context Generator

> ⚠️ **The `ai-generate-context` command has been removed** as of v2.5.0.

## What replaced it

The context generator is now a standalone **AI agent skill** that lives outside this project.
It works by letting your AI assistant (Claude Code, Cursor, or any compatible agent) explore
your repository and generate the context file directly — with no extra dependencies, no API keys
beyond your existing setup, and better output quality.

**Skill repository:** <https://github.com/juanje/context-generator>

## Why the change

The previous Python implementation required maintaining a separate codebase, extra dependencies,
and ~18 test files for functionality that an LLM agent handles more naturally and accurately.
The skill approach:

- Uses your existing AI assistant — nothing new to install or configure
- Produces context files that better match the output format the reviewer expects
- Is easier to update and improve

## Installation

**Claude Code:**
```bash
git clone https://github.com/juanje/context-generator.git ~/.claude/skills/context-generator
```

**Cursor:**
```bash
git clone https://github.com/juanje/context-generator.git ~/.cursor/skills-cursor/context-generator
```

Restart your agent after cloning. The skill activates automatically.

## Usage

Ask your AI assistant:

- *"Generate a context file for this project"*
- *"Update the project context"*
- *"Create a team context file for our shared coding standards"*

The skill writes `.ai_review/project.md` by default. Commit this file to your repository so
the CI/CD review job picks it up automatically on every MR/PR.

## Why context files matter

See [Project Context](user-guide.md#-project-context) in the User Guide for a full explanation
of why a good context file is the single highest-impact thing you can do to improve review quality.
