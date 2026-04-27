#!/usr/bin/env python3
"""Claude Code evaluation entrypoint."""

import argparse
import os
import sys

from ratbench.eval.common.eval_runner import run_evaluation
from ratbench.eval.models.claude_code_model import ClaudeCodeModel


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Batch-evaluate repositories with Claude Code + W&B Weave"
    )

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
        help="Use the eval split (python_eval) instead of the full dataset (python_all)",
    )
    parser.add_argument("--limit", type=int, help="Limit the number of repositories")
    parser.add_argument(
        "--offset", type=int, default=0, help="Skip the first N repositories"
    )
    parser.add_argument(
        "--num-turn",
        type=int,
        default=15,
        help="Reserved for parity with other baselines; not yet enforced",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=1800,
        help="Per-repo timeout in seconds",
    )
    parser.add_argument(
        "--claude-binary",
        type=str,
        default="claude",
        help="Claude Code CLI binary name or absolute path",
    )
    parser.add_argument(
        "--system-prompt-path",
        type=str,
        default="",
        help="Optional path to a prompt file used instead of the built-in prompt",
    )
    parser.add_argument(
        "--weave-project",
        type=str,
        default="rat-claudecode-evaluation",
        help="W&B Weave project name",
    )
    parser.add_argument(
        "--language",
        type=str,
        default="python",
        choices=["python"],
        help="Current minimal Claude Code baseline only supports python",
    )

    return parser.parse_args()


def main() -> int:
    args = parse_args()

    model_kwargs = {
        "root_path": args.root_path
        if os.path.isabs(args.root_path)
        else os.path.abspath(args.root_path),
        "timeout": args.timeout,
        "num_turn": args.num_turn,
        "claude_binary": args.claude_binary,
        "system_prompt_path": args.system_prompt_path,
    }

    return run_evaluation(
        args=args,
        model_class=ClaudeCodeModel,
        model_kwargs=model_kwargs,
        weave_project=args.weave_project,
        language=args.language,
        use_eval_dataset=args.use_eval,
    )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"\n❌ Unhandled exception: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
