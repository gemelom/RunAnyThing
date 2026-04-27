# RunAnyThing

<div align="center">
  <img src="assets/rat_logo.png" alt="RAT Logo" width="200"/>
</div>

<p align="center">
<a href="https://sitaod.github.io/rat/"><img src="https://img.shields.io/static/v1?label=%F0%9F%8C%90%20Project&message=Page&color=brightgreen" alt="Project Page"></a>
<a href="https://arxiv.org/abs/2604.23190"><img src="https://img.shields.io/static/v1?label=arXiv&message=Paper&color=b31b1b&logo=arxiv&logoColor=white" alt="Paper"></a>
<a href="https://huggingface.co/datasets/gemelom/RAT-bench"><img src="https://img.shields.io/static/v1?label=%F0%9F%A4%97%20Hugging%20Face&message=Dataset&color=red"></a>
</p>

## 📖 Introduction

<div align="center">
  <img src="assets/rat.png" alt="RAT framework" width="900"/>
</div>
<br>

**RunAnyThing (RAT)** is an LLM-powered Agent automated build system designed to analyze GitHub repositories and automatically construct executable environments within Docker containers. The system could autonomously handle dependency installation, environment configuration, and build testing.

<div align="center">
  <img src="assets/demo.gif" alt="RunAnyThing Web Interface" width="900"/>
</div>

## 🔧 Prerequisites

* **Python:** 3.12+
* **Docker:** 20.10+ (see [Docker Installation Guide](https://docs.docker.com/compose/install/))
* **LLM Providers:** DeepSeek, OpenAI, GLM, Qwen, or local provider such as Ollama
* **GitHub Personal Access Token:** Optional, but recommended to avoid GitHub API rate limits and to access private repositories


## 🚀 Quick Start

1. **Clone the repository:**

    ```bash
    git clone https://github.com/gemelom/RunAnyThing.git
    cd RunAnyThing
    ```

2. **Install dependencies with [uv](https://github.com/astral-sh/uv):**

    ```bash
    uv sync
    ```

3. **Configure Environment Variables:**

    Copy the template and fill in your credentials:
    ```bash
    cp .env.example .env
    export UV_ENV_FILE=.env
    ```

    Edit the `.env` file with your API keys:

    ```bash
    # LLM API Keys (At least one required)
    DEEPSEEK_API_KEY=your_deepseek_api_key_here
    OPENAI_API_KEY=your_openai_api_key_here

    # GitHub Token (optional but recommended)
    GITHUB_TOKEN=your_github_token_here
    ```

4. **Run the Streamlit Interface:**

    ```bash
    uv run streamlit run rat/app.py
    ```

    Open the displayed address (usually `http://localhost:8501`) in your browser.


## 🛠️ Detailed Installation

If you need to run from the CLI interface or the full web application (FastAPI + React), please refer to this section.

### CLI Interface:

```bash
uv run rat/cli.py --full_name "owner/repo" --root_path . --llm deepseek-chat
```

#### Argument Reference

* `--full_name`: GitHub repository (Format: `owner/repo`).
* `--root_path`: Working directory path (Default: current directory).
* `--llm`: LLM model to use (Default: `deepseek-chat`).
* `--num_turn`: Maximum iterations for the Agent (Default: `25`).
* `--save_mode`: Options:
    * `none`: Do not save (Default).
    * `dockerfile`: Save the generated Dockerfile.
    * `image`: Save as a local Docker image.
* `--use-dockerfile`: Use the repository's own Dockerfile (if exists) to build the image.
* `--custom-plan`: Use custom plan mode; LLM will use or create a `/repo/plan.md` file to guide environment configuration.
* `--use-uv`: Use `uv` as the Python package manager instead of pip/poetry.
* `--timeout`: Command execution timeout in seconds (Default: `300`).

#### Examples

```bash
# Basic run
uv run rat/cli.py --full_name "streamlit/streamlit-example" --root_path . --llm deepseek-chat

# Save as Dockerfile/Docker Image
uv run rat/cli.py --full_name "owner/repo" --root_path . --save_mode dockerfile
uv run rat/cli.py --full_name "owner/repo" --root_path . --save_mode image

# Use the repo's own Dockerfile
uv run rat/cli.py --full_name "owner/repo" --root_path . --use-dockerfile
```


## 🌐 Web Interface

The project provides two web interfaces for ease of use:

### Streamlit Interface (`rat/app.py`)

A lightweight Streamlit-based web interface offering:

* **Intuitive Form Interface:** Easily input all CLI parameters.
* **Real-time Streaming Output:** Monitor the build process as it happens.
* **One-Click Execution:** Run tasks and view results instantly.

```bash
uv run streamlit run rat/app.py
```

### Full-Stack Web Application (`app/`)

A production-ready web application with a **FastAPI** backend and **React + TypeScript** frontend, providing a richer experience:

* **Real-time Progress Tracking:** SSE-based live updates across a 5-stage pipeline (Cloning → Analyzing → Building → Configuring → Testing).
* **Interactive Container Terminal:** Execute commands directly in running Docker containers.
* **Repository Analysis:** Static code analysis with metrics, dependency detection, and critical function identification.
* **ZIP Upload Support:** Configure environments for local repositories.
* **Multi-language UI:** Built-in i18n support (English & Chinese).
* **Feedback System:** User feedback collection with ratings and dashboard.

```bash
# Install app dependencies
uv sync --group app

# Start the backend
uv run uvicorn app.backend.main:app --reload

# Start the frontend
cd app/frontend && npm install && npm run dev
```


### Evaluation & Dataset Building

See [ratbench/README.md](ratbench/README.md) for benchmark evaluation scripts, dataset building tools, and directory structure.

## ✨ Key Features

### 1. Intelligent Environment Analysis

* Automatically analyzes repository structures.
* Recommends optimal base images for Python, Java, Node.js, Rust, and Go.
* Identifies dependency managers (pip, poetry, conda, maven, npm, cargo, go modules, etc.).

### 2. Automated Configuration

* Installs dependencies automatically within Docker.
* Resolves dependency conflicts autonomously.
* Configures the runtime environment.

### 3. Build Verification

* Automatically discovers and executes tests.
* Validates that the environment is correctly configured.

### 4. Flexible Export Options

* **none**: Ephemeral environment for quick testing.
* **dockerfile**: Generates a reusable `Dockerfile`.
* **image**: Commits the state to a local Docker image.

## 📂 Project Structure

```text
RunAnyThing/
├── rat/                        # Core agent package
│   ├── cli.py                  # Main CLI entry point
│   ├── app.py                  # Streamlit web interface
│   ├── setupagent.py           # Analysis Agent (recommends base image)
│   ├── codeagent.py            # Configuration Agent (installs deps & configures)
│   ├── docker_executor.py      # Docker command execution (subprocess-based)
│   ├── config.py               # Centralized config from .env
│   ├── llm.py                  # Unified LLM interface (DeepSeek, GLM, OpenAI, Tongyi, Ollama)
│   ├── memory.py               # Three-tier memory system
│   ├── tool_schemas.py         # OpenAI-compatible tool definitions
│   ├── host_tools.py           # Host-side tool implementations (search, retrieve)
│   ├── language_config.py      # Abstract LanguageConfig base class
│   ├── language_configs/       # Language-specific configs (Python, Java, Node.js, Rust, Go)
│   ├── analysis/               # Analysis modules (static analysis, vulnerability scanning)
│   ├── utils/                  # Utility functions (language detection, Docker utils)
│   ├── tools/                  # Host-side tool scripts (retrieve_image, retrieve_issue, etc.)
│   ├── dockerfile_templates/   # Dockerfile template system (with version management)
│   ├── tests/                  # Unit tests
│   └── ...
├── app/                        # Full-stack web application
│   ├── backend/                # FastAPI backend (SSE, Docker management, analysis API)
│   └── frontend/               # React + TypeScript frontend (Vite, Tailwind, i18n)
├── ratbench/                   # Benchmark, evaluation, and dataset package (see [ratbench/README.md](ratbench/README.md))
└── pyproject.toml              # Python project metadata and dependencies
```

## 🔄 Workflow

1. **Clone**: Downloads the repo from GitHub.
2. **Analyze**: `SetupAgent` scans the code and recommends a base image.
3. **Create**: A Docker container is initialized based on recommendations.
4. **Configure**: `CodeAgent` performs terminal operations to set up the environment.
5. **Export**: Results are saved according to the selected `save_mode`.

## 📝 Output

Depending on the selected mode, run artifacts may be stored under `output/<owner>/<repo>/`, such as generated Dockerfiles, execution summaries, and other local debugging files.

## Supported Languages

| Language | Language Config | Template | Test Runner |
|----------|----------------|----------|-------------|
| Python | `python_config.py` | `python.template` | pytest |
| Java | `java_config.py` | `java.template` | Maven/Gradle |
| Node.js | `nodejs_config.py` | `javascript.template` | npm test |
| Rust | `rust_config.py` | `rust.template` | cargo test |
| Go | `go_config.py` | `go.template` | go test |

## 🔍 FAQ

**Q: Does it clean up Docker containers?**
A: Yes, containers are automatically stopped and removed after the process finishes unless you use `--save_mode`.

**Q: Which languages are supported?**
A: Currently Python, Java, Node.js, Rust, and Go are supported. New languages can be easily extended by adding a `LanguageConfig` implementation and a Dockerfile template.

## 📋 Roadmap

### Core Features

* [x] Token consumption tracking per tool call.
* [x] Support for multiple languages (Python, Java, Node.js, Rust, Go).
* [x] Optimization of Agent logic to reduce error rates.
* [x] Success rate statistics and analysis.
* [x] RAG system for issue retrieval (`retrieve_issue`).
* [x] Dynamic image switching during configuration (`change_image`).

### UX & Performance

* [x] Web UI (Streamlit).
* [x] Full-stack Web Application (FastAPI + React).
* [x] Real-time configuration progress display.
* [x] Parallel processing for multiple repositories.
* [x] Caching for common dependencies and images.

## 📄 License

Apache License 2.0

## 📚 Citation

```bibtex
@misc{huang2026ratrunanythingfullyautomated,
      title={RAT: RunAnyThing via Fully Automated Environment Configuration},
      author={Renhong Huang and Dongdong Hua and Yifei Sun and Sitao Ding and Hanyang Yuan and Daixin Wang and Yang Yang},
      year={2026},
      eprint={2604.23190},
      archivePrefix={arXiv},
      primaryClass={cs.SE},
      url={https://arxiv.org/abs/2604.23190},
}
```
