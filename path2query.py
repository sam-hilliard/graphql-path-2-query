#!/usr/bin/env python3

import sys
import re
from pathlib import Path


def parse_path(line: str):
    fields = re.findall(r"\(([^)]+)\)", line)
    return fields


def build_query(fields, indent=2):
    lines = ["query {"]

    current_indent = indent

    for field in fields:
        lines.append(" " * current_indent + f"{field} {{")
        current_indent += indent

    lines.append(" " * current_indent + "__typename")

    for _ in reversed(fields):
        current_indent -= indent
        lines.append(" " * current_indent + "}")

    lines.append("}")

    return "\n".join(lines)


def extract_paths(text):
    """
    Finds all lines beginning with '- '
    """

    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- "):
            yield line[2:]


def main():
    if len(sys.argv) > 1 and sys.argv[1] != "-":
        text = Path(sys.argv[1]).read_text()
    elif not sys.stdin.isatty():
        text = sys.stdin.read()
    else:
        print(f"Usage: {sys.argv[0]} [file|-]", file=sys.stderr)
        sys.exit(1)

    for i, path in enumerate(extract_paths(text), start=1):
        fields = parse_path(path)

        print(f"\n# Path {i}")
        print(build_query(fields))


if __name__ == "__main__":
    main()
