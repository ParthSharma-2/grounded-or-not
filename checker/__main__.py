import argparse
import json
from pathlib import Path

from .core import check


def read_input(value):
    path = Path(value)
    try:
        is_file = path.is_file()
    except (OSError, ValueError):
        is_file = False  # Raw text can be invalid or too long as a path.
    return path.read_text(encoding="utf-8-sig") if is_file else value


def main():
    parser = argparse.ArgumentParser(description="Check answer claims against policy text.")
    for name in ("reference", "answer"):
        parser.add_argument("--" + name, required=True, help="UTF-8 file path or raw text")
    parser.add_argument("--json", action="store_true", help="print a JSON array")
    args = parser.parse_args()
    try:
        results = check(read_input(args.reference), read_input(args.answer))
    except (OSError, UnicodeError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for item in results:
            print(f"[{item['verdict']}] {item['claim']}\n  {item['reason']}")
            if item["matched_excerpt"]:
                print("  Evidence:", item["matched_excerpt"])


if __name__ == "__main__":
    main()
