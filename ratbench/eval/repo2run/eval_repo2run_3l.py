#!/usr/bin/env python3
"""Repo2Run 3-level evaluation script (W&B Weave)."""

import argparse
import os
import sys

from ratbench.eval.common.eval_runner import run_evaluation
from ratbench.eval.models.repo2run_model import Repo2RunModel


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Repo2Run 3-level evaluation script")

    parser.add_argument(
        "--root-path", type=str, default=os.getcwd(), help="Project root path"
    )

    parser.add_argument(
        "--repos-json",
        type=str,
        default="",
        help="Optional local repos JSON file. If set, load repos from this file instead of Hugging Face",
    )

    parser.add_argument(
        "--use-eval",
        action="store_true",
        help="Use the eval split ({language}_{level}_eval) instead of the full dataset ({language}_{level}_all)",
    )

    parser.add_argument("--limit", type=int, help="Limit the number of repositories")

    parser.add_argument(
        "--offset", type=int, default=0, help="Skip the first N repositories"
    )

    parser.add_argument(
        "--llm",
        type=str,
        default="deepseek-chat",
        help="LLM model name (default: deepseek-chat)",
    )

    parser.add_argument(
        "--num-turn",
        type=int,
        default=15,
        help="Max turns for Repo2Run Configuration Agent (default: 15)",
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=2400,
        help="Per-repo timeout in seconds (default: 2400s = 40min)",
    )

    parser.add_argument(
        "--weave-project",
        type=str,
        default="repo2run-evaluation",
        help="Weave project name",
    )

    parser.add_argument(
        "--language",
        type=str,
        default="python",
        choices=["python", "java", "nodejs", "rust"],
        help="Repository language (used to select scorers)",
    )

    parser.add_argument(
        "--level",
        type=str,
        default="l1",
        choices=["l1", "l2", "l3"],
        help="Repository difficulty level split",
    )

    return parser.parse_args()


def main() -> int:
    """Main entrypoint."""
    args = parse_args()

    model_kwargs = {
        "root_path": args.root_path
        if os.path.isabs(args.root_path)
        else os.path.abspath(args.root_path),
        "timeout": args.timeout,
        "llm": args.llm,
        "num_turn": args.num_turn,
    }

    return run_evaluation(
        args=args,
        model_class=Repo2RunModel,
        model_kwargs=model_kwargs,
        weave_project=args.weave_project,
        language=args.language,
        use_eval_dataset=args.use_eval,
        level=args.level,
    )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"\n❌ Unhandled exception: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
