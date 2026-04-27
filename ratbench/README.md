# RATBench

Benchmark, evaluation framework, and dataset building tools for RunAnyThing.

## Evaluation

```bash
# Run RAT evaluation
bash ratbench/scripts/eval_rat.sh

# Run other baselines
bash ratbench/scripts/eval_repo2run.sh
bash ratbench/scripts/eval_sweagent.sh
bash ratbench/scripts/eval_installamatic.sh
bash ratbench/scripts/eval_pipreqs.sh
bash ratbench/scripts/eval_zeroshot.sh
bash ratbench/scripts/eval_claudecode.sh

# 3-level bucket evaluation (l1/l2/l3 complexity)
bash ratbench/scripts/eval_rat_3l.sh
bash ratbench/scripts/eval_repo2run_3l.sh

# Scaling effects (test different num_turn values)
bash ratbench/scripts/scaling_effects.sh
```

## Dataset Building

`--target-count` specifies the number of repositories to fetch (default: 100).

```bash
# Fetch Python repos
uv run ratbench/build_dataset/fetch_python_repos.py --target-count 100

# Fetch Java repos
uv run ratbench/build_dataset/fetch_java_repos.py --target-count 100

# Fetch Node.js repos
uv run ratbench/build_dataset/fetch_nodejs_repos.py --target-count 100

# Fetch Rust repos
uv run ratbench/build_dataset/fetch_rust_repos.py --target-count 100

# Fetch Go repos
uv run ratbench/build_dataset/fetch_go_repos.py --target-count 100
```

## Directory Structure

```text
ratbench/
├── config.py               # Benchmark config (mirrors rat/config.py)
├── eval/                   # Evaluation framework
│   ├── common/             # Shared base model, scorers, utils
│   ├── evaluator.py        # Post-hoc container evaluation (language-specific)
│   ├── models/             # Model implementations (RAT, SWEAgent, Repo2Run, etc.)
│   └── report/             # LaTeX report generation
├── scripts/                # Evaluation shell scripts
├── build_dataset/          # Dataset building scripts (Python, Java, Node.js, Rust, Go)
├── datasets/               # Published dataset files (JSON, categorized by language & size)
└── third_party/            # Git submodules (Installamatic, Repo2Run)
```
