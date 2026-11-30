import argparse
import json
import sys
from pathlib import Path
from .validator import inspect_csv


def main():
    parser = argparse.ArgumentParser(description="Inspect a CMS educational CSV without changing it.")
    parser.add_argument("csv_path", type=Path, help="Path to the input CSV")
    parser.add_argument("--output", type=Path, help="Write a JSON report to this path")
    args = parser.parse_args()
    try:
        if args.output and args.csv_path.resolve() == args.output.resolve():
            raise ValueError("The output cannot overwrite the input CSV")
        result = inspect_csv(args.csv_path)
        rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
        print(rendered, end="")
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
