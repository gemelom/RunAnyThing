#!/usr/bin/env python3
"""Common evaluation runner for all evaluation scripts."""

import asyncio
import os
from pathlib import Path
from typing import Type

import weave
from datasets import load_dataset
from weave import Evaluation, Model

from rat.command import stop_and_remove_container
from ratbench.config import config

from .scorers import get_scorers_for_language
from .utils import load_repos_as_dataset


def run_evaluation(
    args,
    model_class: Type[Model],
    model_kwargs: dict,
    weave_project: str,
    language: str = "python",
    use_eval_dataset: bool = False,
    level: str | None = None,
) -> int:
    """
    Shared evaluation runner.

    Args:
        args: Parsed CLI args.
        model_class: Model class (e.g., RATModel, SWEAgentModel, PipreqsModel).
        model_kwargs: Model initialization kwargs.
        weave_project: W&B Weave project name.
        language: Repository language.
        use_eval_dataset: Whether to use the _eval split (default: False uses _all).
        level: Optional 3-level bucket (l1/l2/l3). When set, load
            {language}_{level}_{eval|all} instead of {language}_{eval|all}.

    Returns:
        Exit code: 0=success, 1=error, 130=interrupted
    """
    # Normalize root_path
    root_path = args.root_path
    if not os.path.isabs(root_path):
        root_path = os.path.abspath(root_path)

    # Set WANDB / WEAVE env vars
    if config.WANDB_API_KEY:
        os.environ["WANDB_API_KEY"] = config.WANDB_API_KEY
    os.environ["WANDB_HTTP_TIMEOUT"] = str(config.WANDB_HTTP_TIMEOUT)
    os.environ["WEAVE_PARALLELISM"] = str(config.WEAVE_PARALLELISM)
    if config.WEAVE_USE_SERVER_CACHE:
        os.environ["WEAVE_USE_SERVER_CACHE"] = "true"
    os.environ["WEAVE_SERVER_CACHE_SIZE_LIMIT"] = str(
        config.WEAVE_SERVER_CACHE_SIZE_LIMIT
    )
    if config.WEAVE_SERVER_CACHE_DIR:
        os.environ["WEAVE_SERVER_CACHE_DIR"] = config.WEAVE_SERVER_CACHE_DIR

    # Init Weave
    print(f"🔗 Initializing W&B Weave project: {weave_project}")
    weave.init(weave_project)

    # Load dataset
    dataset_suffix = "_eval" if use_eval_dataset else "_all"
    split_name = f"{language}_{level}" if level else f"{language}{dataset_suffix}"
    repos_json = getattr(args, "repos_json", "")

    offset = max(0, args.offset)
    limit_str = args.limit or ""
    if repos_json:
        repos_json_path = Path(repos_json)
        if not repos_json_path.is_absolute():
            repos_json_path = Path(root_path) / repos_json_path
        repos_json_path = repos_json_path.resolve()

        if not repos_json_path.exists():
            print(f"❌ Repos JSON file not found: {repos_json_path}")
            return 1

        print(f"📂 Loading repo list from local JSON: {repos_json_path}")
        rows = load_repos_as_dataset(str(repos_json_path), args.limit, offset)
        dataset_name = f"local-{repos_json_path.stem}"
        weave_ds = weave.Dataset(name=dataset_name, rows=rows)
        weave.publish(weave_ds)
        dataset_ref = weave.ref(f"{dataset_name}:latest").get()
        dataset_size = len(rows)
        dataset_display_name = str(repos_json_path)
        dataset_display_source = "local-json"
    else:
        print(f"📂 Loading repo list from Hugging Face ({split_name})...")
        dataset = load_dataset(
            "gemelom/RAT-bench",
            split=f"{split_name}[{offset}:{limit_str}]",
            token=os.getenv("HF_TOKEN"),
        )
        weave_ds = weave.Dataset.from_hf(dataset)  # type: ignore
        weave.publish(weave_ds, split_name)
        dataset_ref = weave.ref(f"{split_name}:latest").get()
        dataset_size = len(dataset)  # type: ignore
        dataset_display_name = f"gemelom/RAT-bench ({split_name})"
        dataset_display_source = "huggingface"

    if dataset_size == 0:
        print("⚠️  No repositories to process")
        return 0

    # Select scorers for the requested language
    scorers = get_scorers_for_language(language)

    # Print config
    print("\n" + "=" * 60)
    print("🚀 Starting batch evaluation")
    print("=" * 60)
    print(f"Dataset source: {dataset_display_source}")
    print(f"Dataset: {dataset_display_name}")
    print(f"Root path: {root_path}")
    print(f"LLM model: {getattr(args, 'llm', 'N/A')}")
    print(f"Max turns: {getattr(args, 'num_turn', 'N/A')}")
    print(f"Timeout: {args.timeout}s ({args.timeout // 60} minutes)")
    print(f"To process: {dataset_size}")
    print(f"Dataset language: {language}")
    if level:
        print(f"Dataset level: {level}")
    if repos_json:
        print("Use eval split: no (local JSON override)")
    else:
        print(f"Use eval split: {'yes' if use_eval_dataset else 'no'}")
    print(f"Scorers: {[s.__name__ for s in scorers]}")
    print(f"Weave project: {weave_project}")
    print(f"\n--- Weave/WandB config ---")
    print(f"WANDB_HTTP_TIMEOUT: {config.WANDB_HTTP_TIMEOUT}s")
    print(f"WEAVE_PARALLELISM: {config.WEAVE_PARALLELISM}")
    print(f"WEAVE_USE_SERVER_CACHE: {config.WEAVE_USE_SERVER_CACHE}")
    print(
        f"WEAVE_SERVER_CACHE_SIZE_LIMIT: {config.WEAVE_SERVER_CACHE_SIZE_LIMIT} bytes"
    )
    if config.WEAVE_SERVER_CACHE_DIR:
        print(f"WEAVE_SERVER_CACHE_DIR: {config.WEAVE_SERVER_CACHE_DIR}")
    print("=" * 60 + "\n")

    # Create model
    model = model_class(**model_kwargs)

    # Create evaluation
    evaluation = Evaluation(
        dataset=dataset_ref,
        scorers=scorers,
    )

    # Run evaluation
    try:
        print("🎯 Running Weave evaluation...")
        result = asyncio.run(evaluation.evaluate(model))

        print("\n" + "=" * 60)
        print("✅ Evaluation completed")
        print("=" * 60)
        print("View details in the W&B Weave UI")
        print("=" * 60 + "\n")

        return 0

    except KeyboardInterrupt:
        print("\n\n⚠️  Evaluation interrupted by user")
        return 130

    except Exception as e:
        print(f"\n❌ Evaluation failed: {e}")
        import traceback

        traceback.print_exc()
        return 1

    finally:
        print("🧹 Cleaning up dangling containers...")
        stop_and_remove_container()
