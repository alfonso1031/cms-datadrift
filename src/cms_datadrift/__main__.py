"""Command-line entry point for CMS DataDrift."""
import argparse
import json
import sys
from pathlib import Path

from .pipeline import run_experiment
from .validator import inspect_csv


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reproducible CMS open-data quality and drift experiment")
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="validate one CSV and print a JSON summary")
    inspect.add_argument("csv_path", type=Path)
    inspect.add_argument("--output", type=Path)
    run = commands.add_parser("run", help="run the complete seeded experiment")
    run.add_argument("--input", type=Path, default=Path("data/raw/Dimuon_DoubleMu.csv"))
    run.add_argument("--config", type=Path, default=Path("config/experiment.json"))
    run.add_argument("--output-dir", type=Path, default=Path("results/current"))
    run.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            if args.output and args.csv_path.resolve() == args.output.resolve():
                raise ValueError("The output cannot overwrite the input CSV")
            result = inspect_csv(args.csv_path)
            rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(rendered, encoding="utf-8")
            print(rendered, end="")
        else:
            config = json.loads(args.config.read_text(encoding="utf-8"))
            result = run_experiment(args.input, args.output_dir, args.data_dir, config)
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
