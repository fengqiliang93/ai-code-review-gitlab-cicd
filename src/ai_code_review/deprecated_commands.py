"""Stub entry points for deprecated commands."""

import sys


def generate_context_deprecated() -> None:
    """Entry point stub for the removed ai-generate-context command.

    The context generator tool has been replaced by a standalone AI agent skill
    that produces better results with no additional installation required.
    """
    print(
        "\n"
        "⚠️  The 'ai-generate-context' command has been removed.\n"
        "\n"
        "It has been replaced by a standalone AI agent skill that works better:\n"
        "it uses your AI assistant directly (Claude Code, Cursor, etc.) with no\n"
        "extra dependencies, no API keys, and produces higher-quality context files.\n"
        "\n"
        "📦 Install the skill:\n"
        "\n"
        "  # For Claude Code:\n"
        "  git clone https://github.com/juanje/context-generator.git \\\n"
        "      ~/.claude/skills/context-generator\n"
        "\n"
        "  # For Cursor:\n"
        "  git clone https://github.com/juanje/context-generator.git \\\n"
        "      ~/.cursor/skills-cursor/context-generator\n"
        "\n"
        "▶️  Then ask your AI assistant:\n"
        '  "Generate a context file for this project"\n'
        "\n"
        "📖 More info: https://github.com/juanje/context-generator\n",
        file=sys.stderr,
    )
    sys.exit(1)
