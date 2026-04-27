#!/usr/bin/env python3
"""Color utilities for terminal output."""


class Colors:
    """ANSI color codes."""

    # Foreground colors
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    # Bright colors
    BRIGHT_BLACK = "\033[90m"
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"

    # Styles
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    UNDERLINE = "\033[4m"
    BLINK = "\033[5m"
    REVERSE = "\033[7m"

    # Reset
    RESET = "\033[0m"

    @staticmethod
    def disable():
        """Disable colored output."""
        Colors.BLACK = ""
        Colors.RED = ""
        Colors.GREEN = ""
        Colors.YELLOW = ""
        Colors.BLUE = ""
        Colors.MAGENTA = ""
        Colors.CYAN = ""
        Colors.WHITE = ""
        Colors.BRIGHT_BLACK = ""
        Colors.BRIGHT_RED = ""
        Colors.BRIGHT_GREEN = ""
        Colors.BRIGHT_YELLOW = ""
        Colors.BRIGHT_BLUE = ""
        Colors.BRIGHT_MAGENTA = ""
        Colors.BRIGHT_CYAN = ""
        Colors.BRIGHT_WHITE = ""
        Colors.BOLD = ""
        Colors.DIM = ""
        Colors.ITALIC = ""
        Colors.UNDERLINE = ""
        Colors.BLINK = ""
        Colors.REVERSE = ""
        Colors.RESET = ""


def colorize(text: str, color: str, bold: bool = False) -> str:
    """
    Add ANSI color codes to text.

    Args:
        text: Text to colorize
        color: ANSI color code
        bold: Whether to render in bold

    Returns:
        Colorized text
    """
    prefix = Colors.BOLD if bold else ""
    return f"{prefix}{color}{text}{Colors.RESET}"
