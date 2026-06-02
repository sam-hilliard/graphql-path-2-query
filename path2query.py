#!/usr/bin/env python3

import argparse
import re
import sys
from pathlib import Path

import requests


# -------------------------
# Parsing / Query building
# -------------------------

def parse_path(line):
    return re.findall(r"\(([^)]+)\)", line)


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
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- "):
            yield line[2:]


# -------------------------
# IO
# -------------------------

def read_input(arg):
    if arg != "-":
        return Path(arg).read_text()

    if not sys.stdin.isatty():
        return sys.stdin.read()

    raise SystemExit("No input provided (use file or pipe stdin)")


# -------------------------
# Headers
# -------------------------

def build_headers(header_args):
    headers = {
        "Content-Type": "application/json",
    }

    for h in header_args:
        if ":" not in h:
            raise ValueError(f"Invalid header: {h!r} (expected 'Key: Value')")

        k, v = h.split(":", 1)
        headers[k.strip()] = v.strip()

    return headers


# -------------------------
# HTTP + response handling
# -------------------------

def execute_query(endpoint, headers, query):
    try:
        return requests.post(
            endpoint,
            headers=headers,
            json={"query": query},
            timeout=30,
        )
    except requests.RequestException as e:
        return e


def parse_json(response):
    try:
        return response.json(), None
    except Exception as e:
        return None, e


def dump_response(response):
    print(f"HTTP {response.status_code}")
    print(f"Content-Type: {response.headers.get('Content-Type')}")
    print("\n--- BODY (first 5000 chars) ---")
    print(response.text[:5000])


# -------------------------
# Main
# -------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Test graphql-path-enum paths against a GraphQL endpoint"
    )

    parser.add_argument(
        "input",
        nargs="?",
        default="-",
        help="Input file or '-' for stdin",
    )

    parser.add_argument(
        "-e", "--endpoint",
        required=True,
        help="GraphQL endpoint URL",
    )

    parser.add_argument(
        "-H", "--header",
        action="append",
        default=[],
        help='HTTP header, e.g. -H "Authorization: Bearer token"',
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose output (show query + response)",
    )

    parser.add_argument(
        "-x", "--fail-fast",
        action="store_true",
        help="Stop on first failure",
    )

    args = parser.parse_args()

    text = read_input(args.input)
    headers = build_headers(args.header)

    passed = 0
    failed = 0

    paths = list(extract_paths(text))
    total = len(paths)

    for i, path in enumerate(paths, start=1):
        fields = parse_path(path)
        query = build_query(fields)

        print(f"[{i}/{total}] Testing path...")

        result = execute_query(args.endpoint, headers, query)

        # -------------------------
        # Request error (network, DNS, timeout)
        # -------------------------
        if isinstance(result, Exception):
            failed += 1

            print(f"[FAIL] Path {i}")
            print(f"       Request error: {result}")

            if args.verbose:
                print("\n=== QUERY ===")
                print(query)

            if args.fail_fast:
                break

            continue

        response = result

        # -------------------------
        # JSON parsing
        # -------------------------
        data, json_error = parse_json(response)

        if json_error:
            failed += 1

            print(f"[FAIL] Path {i}")
            print("       Invalid JSON response")

            if args.verbose:
                print("\n=== QUERY ===")
                print(query)
                print("\n=== RESPONSE ===")
                dump_response(response)

            if args.fail_fast:
                break

            continue

        # -------------------------
        # GraphQL error check
        # -------------------------
        errors = data.get("errors")

        if errors:
            failed += 1

            print(f"[FAIL] Path {i}")

            for err in errors:
                if isinstance(err, dict):
                    print(f"       {err.get('message', err)}")
                else:
                    print(f"       {err}")

            if args.verbose:
                print("\n=== QUERY ===")
                print(query)
                print("\n=== RESPONSE ===")
                dump_response(response)

            if args.fail_fast:
                break

        else:
            passed += 1
            print(f"[PASS] Path {i} (HTTP {response.status_code})")

            if args.verbose:
                print("\n=== QUERY ===")
                print(query)
                print("\n=== RESPONSE ===")
                dump_response(response)

    print("\nSummary")
    print("-------")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Total : {passed + failed}")

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
