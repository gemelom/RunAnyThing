import asyncio
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from .feedback_service import FeedbackService
from .runner import cancel_task, create_task, create_task_from_zip, get_task
from .schemas import (
    StageStatus,
    TaskCreate,
    TaskResponse,
    TaskResult,
    TaskStatus,
    UserFeedback,
)

app = FastAPI(title="RunAnyThing API", version="1.0.0")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_ROOT = PROJECT_ROOT / "output"


def _get_allowed_origins() -> list[str]:
    raw_origins = os.getenv(
        "RAT_CORS_ORIGINS",
        "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173",
    )
    origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    return origins


app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize feedback service
feedback_service = FeedbackService()


@app.post("/api/tasks", response_model=TaskResponse)
async def create_new_task(body: TaskCreate):
    """Submit a new repo config task."""
    try:
        ctx = await create_task(
            body.repo_url,
            {
                "llm_model": body.llm_model,
                "max_turns": body.max_turns,
                "command_timeout": body.command_timeout,
                "test_timeout": body.test_timeout,
                "use_repo_dockerfile": body.use_repo_dockerfile,
                "use_uv": body.use_uv,
                "use_custom_plan": body.use_custom_plan,
            },
        )
        return TaskResponse(
            task_id=ctx.task_id,
            status=ctx.status,
            repo_url=ctx.repo_url,
            repo_name=ctx.repo_name,
            created_at=ctx.created_at,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/tasks/upload-zip", response_model=TaskResponse)
async def upload_zip_task(
    file: UploadFile = File(...),
    llm_model: str = "deepseek-chat",
    max_turns: int = 25,
    command_timeout: int = 300,
    test_timeout: int = 600,
    use_repo_dockerfile: bool = False,
    use_uv: bool = False,
    use_custom_plan: bool = False,
):
    """Submit a new task from a ZIP file upload."""
    if not file.filename or not file.filename.endswith(".zip"):
        raise HTTPException(status_code=400, detail="File must be a ZIP archive")

    try:
        # Create task directory first
        task_id = str(uuid.uuid4())[:8]
        task_dir = Path("/tmp") / "runanything" / task_id
        task_dir.mkdir(parents=True, exist_ok=True)

        # Save uploaded file to task directory (won't be deleted)
        zip_path = task_dir / file.filename
        content = await file.read()
        with open(zip_path, "wb") as f:
            f.write(content)

        # Create task from zip
        ctx = await create_task_from_zip(
            str(zip_path),
            {
                "llm_model": llm_model,
                "max_turns": max_turns,
                "command_timeout": command_timeout,
                "test_timeout": test_timeout,
                "use_repo_dockerfile": use_repo_dockerfile,
                "use_uv": use_uv,
                "use_custom_plan": use_custom_plan,
            },
        )

        return TaskResponse(
            task_id=ctx.task_id,
            status=ctx.status,
            repo_url=ctx.repo_url,
            repo_name=ctx.repo_name,
            created_at=ctx.created_at,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to process ZIP file: {str(e)}"
        )


@app.get("/api/tasks/{task_id}")
async def get_task_status(task_id: str):
    """Get task status and metadata."""
    ctx = await get_task(task_id)
    if ctx is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return {
        "task_id": ctx.task_id,
        "status": ctx.status.value,
        "repo_url": ctx.repo_url,
        "repo_name": ctx.repo_name,
        "stages": {k.value: v.value for k, v in ctx.stages.items()},
        "current_stage": ctx.current_stage.value,
        "error": ctx.error,
        "created_at": ctx.created_at.isoformat(),
        "completed_at": ctx.completed_at.isoformat() if ctx.completed_at else None,
    }


@app.get("/api/tasks/{task_id}/events")
async def task_events(task_id: str):
    """SSE stream for live progress."""
    ctx = await get_task(task_id)
    if ctx is None:
        raise HTTPException(status_code=404, detail="Task not found")

    async def event_generator():
        while True:
            try:
                event = await asyncio.wait_for(ctx.event_queue.get(), timeout=60)
                yield {
                    "event": event["type"],
                    "data": json.dumps(event["data"], default=str),
                }
            except asyncio.TimeoutError:
                # Send keepalive
                yield {"event": "ping", "data": "{}"}
                continue
            except asyncio.CancelledError:
                break

    return EventSourceResponse(event_generator())


@app.get("/api/tasks/{task_id}/logs")
async def get_task_logs(task_id: str, limit: Optional[int] = None):
    """Get full log output."""
    ctx = await get_task(task_id)
    if ctx is None:
        raise HTTPException(status_code=404, detail="Task not found")

    logs = [
        {
            "timestamp": e.timestamp.isoformat(),
            "line": e.line,
            "stage": e.stage.value if e.stage else None,
        }
        for e in ctx.log_entries
    ]
    if limit:
        logs = logs[-limit:]
    return {"task_id": task_id, "logs": logs}


@app.get("/api/tasks/{task_id}/result", response_model=TaskResult)
async def get_task_result(task_id: str):
    """Get final result."""
    ctx = await get_task(task_id)
    if ctx is None:
        raise HTTPException(status_code=404, detail="Task not found")

    if ctx.status not in (
        TaskStatus.COMPLETED,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    ):
        raise HTTPException(status_code=202, detail="Task not yet completed")

    return ctx.result


@app.delete("/api/tasks/{task_id}")
async def delete_task(task_id: str):
    """Cancel a running task."""
    success = await cancel_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"task_id": task_id, "status": "cancelled"}


@app.get("/api/tasks/{task_id}/pytest-execution")
async def get_pytest_execution_results(task_id: str):
    """Get pytest execution results from run_pytest_results.json."""
    from app.backend.runner import get_task

    ctx = await get_task(task_id)

    # If task in memory, use ctx.output_dir
    if ctx is not None:
        output_dir = ctx.output_dir / "output" / ctx.repo_name
        pytest_results_path = output_dir / "run_pytest_results.json"
    else:
        # Try to find by scanning output directories
        # Path format: output/{owner}/{repo}/run_pytest_results.json
        output_base = OUTPUT_ROOT
        pytest_results_path = None
        for owner_dir in output_base.iterdir():
            if not owner_dir.is_dir():
                continue
            for repo_dir in owner_dir.iterdir():
                if not repo_dir.is_dir():
                    continue
                test_path = repo_dir / "run_pytest_results.json"
                if test_path.exists():
                    pytest_results_path = test_path
                    break
            if pytest_results_path:
                break

    if pytest_results_path is None or not pytest_results_path.exists():
        raise HTTPException(
            status_code=404, detail="Pytest execution results not found"
        )

    with open(pytest_results_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return {"task_id": task_id, "data": data}


@app.get("/api/tasks/{task_id}/pytest-collection")
async def get_pytest_collection_results(task_id: str):
    """Get pytest collection results from run_pytest_collect_results.json."""
    from app.backend.runner import get_task

    ctx = await get_task(task_id)

    # If task not in memory, try to find output directory from task_id
    if ctx is None:
        output_base = OUTPUT_ROOT
        for repo_dir in output_base.iterdir():
            if repo_dir.is_dir():
                for task_dir in repo_dir.iterdir():
                    if task_dir.is_dir() and task_dir.name == task_id:
                        collect_results_path = (
                            task_dir / "run_pytest_collect_results.json"
                        )
                        break
        else:
            collect_results_path = None
    else:
        output_dir = ctx.output_dir / "output" / ctx.repo_name
        collect_results_path = output_dir / "run_pytest_collect_results.json"

    if collect_results_path is None or not collect_results_path.exists():
        raise HTTPException(
            status_code=404, detail="Pytest collection results not found"
        )

    with open(collect_results_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return {"task_id": task_id, "data": data}


@app.post("/api/tasks/{task_id}/run")
async def run_docker_image(task_id: str):
    """Build and run the Docker image for a completed task."""
    import docker

    ctx = await get_task(task_id)
    if ctx is None:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")

    if ctx.status != TaskStatus.COMPLETED:
        raise HTTPException(
            status_code=400, detail=f"Task not completed yet: {ctx.status.value}"
        )

    # Get the dockerfile path
    dockerfile_path = ctx.output_dir / "Dockerfile"
    if not dockerfile_path.exists():
        # Try the output subdirectory
        dockerfile_path = Path(ctx.output_dir) / "output" / ctx.repo_name / "Dockerfile"

    if not dockerfile_path.exists():
        raise HTTPException(
            status_code=404, detail=f"Dockerfile not found at {dockerfile_path}"
        )

    print(f"Dockerfile found at: {dockerfile_path}")

    try:
        client = docker.from_env()
        image_name = f"runanything-{ctx.repo_name.lower()}"

        # Build the image
        print(f"Building image: {image_name}")
        image, build_logs = client.images.build(
            path=str(dockerfile_path.parent),
            tag=image_name,
            rm=True,
            forcerm=True,
        )

        # Run the container
        print(f"Running container from image: {image_name}")
        container = client.containers.run(
            image_name,
            detach=True,
            tty=True,
            stdin_open=True,
            name=f"runanything-{task_id}",
        )

        # Update result with container_id and image_name
        ctx.result.container_id = container.id[:12]
        ctx.result.image_name = image_name

        return {
            "task_id": task_id,
            "container_id": container.id[:12],
            "image_name": image_name,
            "status": "running",
        }
    except docker.errors.BuildError as e:
        raise HTTPException(status_code=500, detail=f"Failed to build image: {str(e)}")
    except docker.errors.APIError as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to run container: {str(e)}"
        )


async def _docker_exec(container_id: str, command: str) -> dict:
    """Execute a command in a Docker container. Shared by both exec endpoints."""
    import docker

    try:
        client = docker.from_env()
        container = client.containers.get(container_id)

        if container.status != "running":
            raise HTTPException(
                status_code=400, detail=f"Container is not running: {container.status}"
            )

        try:
            exit_code, output = container.exec_run(command, decode=True)
        except TypeError:
            exit_code, output_bytes = container.exec_run(command)
            if isinstance(output_bytes, bytes):
                output = output_bytes.decode("utf-8", errors="replace")
            else:
                output = str(output_bytes)

        return {
            "output": output,
            "exit_code": exit_code,
            "error": None
            if exit_code == 0
            else f"Command exited with code {exit_code}",
        }
    except docker.errors.NotFound:
        raise HTTPException(
            status_code=404, detail=f"Container not found: {container_id}"
        )


@app.post("/api/tasks/{task_id}/exec")
async def execute_in_task_container(task_id: str, body: dict):
    """Execute a command in a running container from the task's image."""
    ctx = await get_task(task_id)
    if ctx is None:
        raise HTTPException(status_code=404, detail="Task not found")

    command = body.get("command", "")
    if not command:
        raise HTTPException(status_code=400, detail="Command is required")

    container_id = ctx.result.container_id
    if not container_id:
        raise HTTPException(
            status_code=400,
            detail="No container running. Please run /api/tasks/{task_id}/run first",
        )

    return await _docker_exec(container_id, command)


@app.post("/api/containers/{container_id}/exec")
async def execute_in_container(container_id: str, body: dict):
    """Execute a command in a running Docker container."""
    command = body.get("command", "")
    if not command:
        raise HTTPException(status_code=400, detail="Command is required")

    return await _docker_exec(container_id, command)


@app.get("/api/containers")
async def list_containers():
    """List all running Docker containers."""
    import docker

    try:
        client = docker.from_env()
        containers = client.containers.list()

        result = []
        for container in containers:
            try:
                image_name = (
                    container.image.tags[0]
                    if container.image.tags
                    else container.image.id[:12]
                )
            except Exception:
                image_name = "unknown"

            result.append(
                {
                    "id": container.id[:12],
                    "name": container.name,
                    "image": image_name,
                    "status": container.status,
                    "created": container.attrs.get("Created", ""),
                }
            )

        return {"containers": result}
    except Exception as e:
        # Return empty list if Docker is not available
        return {"containers": []}


@app.get("/api/health")
async def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


# Feedback endpoints
@app.post("/api/feedback", response_model=UserFeedback)
async def submit_feedback(feedback: UserFeedback):
    """Submit user feedback."""
    try:
        result = feedback_service.submit_feedback(feedback)
        return result
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to submit feedback: {str(e)}"
        )


@app.get("/api/feedback")
async def get_feedback_list(skip: int = 0, limit: int = 50):
    """Get all feedback with pagination."""
    try:
        feedbacks = feedback_service.get_all_feedback(skip=skip, limit=limit)
        return {"feedbacks": feedbacks, "total": len(feedbacks)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get feedback: {str(e)}")


@app.get("/api/feedback/stats")
async def get_feedback_stats():
    """Get feedback statistics."""
    try:
        stats = feedback_service.get_stats()
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")


@app.get("/api/feedback/task/{task_id}")
async def get_task_feedback(task_id: str):
    """Get all feedback for a specific task."""
    try:
        feedbacks = feedback_service.get_feedback_by_task(task_id)
        return {"task_id": task_id, "feedbacks": feedbacks}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get feedback: {str(e)}")


@app.get("/api/feedback/{feedback_id}", response_model=UserFeedback)
async def get_feedback_detail(feedback_id: str):
    """Get a specific feedback by ID."""
    try:
        feedback = feedback_service.get_feedback(feedback_id)
        if not feedback:
            raise HTTPException(status_code=404, detail="Feedback not found")
        return feedback
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get feedback: {str(e)}")


@app.delete("/api/feedback/{feedback_id}")
async def delete_feedback(feedback_id: str):
    """Delete feedback by ID."""
    try:
        success = feedback_service.delete_feedback(feedback_id)
        if not success:
            raise HTTPException(status_code=404, detail="Feedback not found")
        return {"feedback_id": feedback_id, "status": "deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to delete feedback: {str(e)}"
        )


@app.get("/api/repos/{owner}/{repo}")
async def get_repo_info(owner: str, repo: str):
    """Fetch GitHub repo info via backend proxy (avoids CORS)."""
    import httpx

    full_name = f"{owner}/{repo}"
    token = os.getenv("GITHUB_TOKEN", "")
    headers = {
        "Accept": "application/vnd.github.v3+json",
    }
    if token:
        headers["Authorization"] = f"token {token}"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://api.github.com/repos/{full_name}",
                headers=headers,
            )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API request failed: {e}")

    if resp.status_code == 404:
        raise HTTPException(
            status_code=404, detail=f"Repository not found: {full_name}"
        )
    if resp.status_code == 403:
        raise HTTPException(
            status_code=403,
            detail="GitHub API rate limit exceeded. Please try again later.",
        )
    if not resp.is_success:
        raise HTTPException(
            status_code=resp.status_code, detail=f"GitHub API error: {resp.status_code}"
        )

    data = resp.json()
    return {
        "owner": data["owner"]["login"],
        "repo": data["name"],
        "description": data.get("description") or "No description",
        "stars": data["stargazers_count"],
        "language": data.get("language") or "Unknown",
        "topics": data.get("topics") or [],
        "fork": data.get("fork", False),
        "url": data.get("html_url", ""),
    }


@app.get("/api/analyze/{owner}/{repo}")
async def analyze_repo(owner: str, repo: str):
    """Analyze GitHub repository."""
    try:
        import subprocess
        import tempfile

        from rat.analysis.analysis import (
            get_code_metrics,
            get_critical_functions,
            get_dependency_analysis,
        )
        from rat.analysis.api import (
            branch_analysis,
            fetch_github_issues,
            fetch_repo_metadata,
        )

        full_name = f"{owner}/{repo}"

        # Fetch metadata
        _, metadata = fetch_repo_metadata(owner, repo)

        # Fetch branch analysis
        branches = branch_analysis(owner, repo)

        # Fetch issues
        issues_df = fetch_github_issues(
            owner, repo, item_type="issues", state="all", n=20
        )
        issues_count = len(issues_df)

        # Fetch pull requests
        prs_df = fetch_github_issues(owner, repo, item_type="pulls", state="all", n=20)
        prs_count = len(prs_df)

        # Clone repo and analyze code metrics
        code_metrics = None
        critical_functions = None
        dependency_analysis = None

        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                # Clone the repo
                clone_url = f"https://github.com/{owner}/{repo}.git"
                subprocess.run(
                    ["git", "clone", "--depth", "1", clone_url, tmpdir],
                    capture_output=True,
                    timeout=30,
                )

                # Get code metrics
                code_metrics = get_code_metrics(tmpdir)
                critical_functions = get_critical_functions(tmpdir)
                dependency_analysis = get_dependency_analysis(tmpdir)
        except Exception as e:
            # If analysis fails, continue without it
            pass

        return {
            "repo": full_name,
            "metadata": metadata,
            "branches": branches,
            "issues_count": issues_count,
            "prs_count": prs_count,
            "recent_issues": issues_df.head(5).to_dict("records")
            if len(issues_df) > 0
            else [],
            "recent_prs": prs_df.head(5).to_dict("records") if len(prs_df) > 0 else [],
            "code_metrics": code_metrics,
            "critical_functions": critical_functions,
            "dependency_analysis": dependency_analysis,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.getenv("RAT_HOST", "0.0.0.0"),
        port=int(os.getenv("RAT_PORT", "8001")),
    )
