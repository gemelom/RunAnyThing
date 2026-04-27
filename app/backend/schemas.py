from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Stage(str, Enum):
    CLONING = "cloning"
    ANALYZING = "analyzing"
    BUILDING = "building"
    CONFIGURING = "configuring"
    TESTING = "testing"
    DONE = "done"


class StageStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ERROR = "error"


class CustomLLMConfig(BaseModel):
    """Custom LLM configuration for user-defined models."""

    name: str = Field(..., description="Display name for the custom LLM")
    model: str = Field(..., description="Model identifier")
    base_url: str = Field(..., description="API base URL")
    api_key: str = Field(..., description="API key")


class TaskCreate(BaseModel):
    repo_url: str = Field(..., description="GitHub repo URL or owner/repo format")
    llm_model: Optional[str] = Field(default="deepseek-chat")
    max_turns: int = Field(default=25)
    command_timeout: int = Field(default=300)
    test_timeout: int = Field(default=600)
    use_repo_dockerfile: bool = Field(default=False)
    use_uv: bool = Field(default=False)
    use_custom_plan: bool = Field(default=False)
    custom_llm: Optional[CustomLLMConfig] = Field(
        default=None, description="Custom LLM configuration"
    )


class StageUpdate(BaseModel):
    stage: Stage
    status: StageStatus
    message: str = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TaskResponse(BaseModel):
    task_id: str
    status: TaskStatus
    repo_url: str
    repo_name: str
    created_at: datetime


class TestCommand(BaseModel):
    command: str
    description: Optional[str] = None
    type: Optional[str] = None  # test, run, collect
    source: Optional[str] = None  # documentation, pyproject.toml, pytest.ini, etc.


class ToolCallEvent(BaseModel):
    tool_name: str
    tool_args: dict = Field(default_factory=dict)
    tool_description: Optional[str] = None
    stage: Optional[Stage] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TaskResult(BaseModel):
    task_id: str
    status: TaskStatus
    language: Optional[str] = None
    framework: Optional[str] = None
    base_image: Optional[str] = None
    dockerfile_content: Optional[str] = None
    commands: list[str] = []
    test_passed: Optional[bool] = None
    test_summary: Optional[str] = None
    test_commands: list[TestCommand] = []
    test_functions: list[dict] = []  # Individual test functions
    entry_point: Optional[str] = None
    error: Optional[str] = None
    completed_at: Optional[datetime] = None
    memory_summary: Optional[str] = None  # Configuration summary from memory.md
    logs: list[
        dict
    ] = []  # Full logs for replay: [{"line": str, "stage": str, "timestamp": str}]
    tool_calls: list[ToolCallEvent] = []
    container_id: Optional[str] = None  # Container ID after running the image
    image_name: Optional[str] = None  # Built image name


class LogEntry(BaseModel):
    timestamp: datetime
    line: str
    stage: Optional[Stage] = None


class ContainerExecRequest(BaseModel):
    """Request to execute a command in a container."""

    command: str = Field(..., description="Command to execute in the container")


class ContainerExecResponse(BaseModel):
    """Response from container command execution."""

    output: str = Field(..., description="Command output")
    exit_code: int = Field(..., description="Exit code")
    error: Optional[str] = Field(None, description="Error message if any")


class UserFeedback(BaseModel):
    """User feedback for configuration results."""

    feedback_id: Optional[str] = Field(None, description="Unique feedback ID")
    task_id: str = Field(..., description="Associated task ID")
    repo_name: str = Field(..., description="Repository name")
    status: str = Field(..., description="Task status: failed, partial, or success")

    # Rating fields
    overall_rating: int = Field(..., ge=1, le=5, description="Overall rating 1-5")
    ease_of_use_rating: int = Field(
        ..., ge=1, le=5, description="Ease of use rating 1-5"
    )

    # Text feedback
    what_went_well: Optional[str] = Field(None, description="What went well")
    what_could_improve: Optional[str] = Field(None, description="What could improve")
    additional_comments: Optional[str] = Field(None, description="Additional comments")

    # Metadata
    error_message: Optional[str] = Field(None, description="Error message if any")
    user_email: Optional[str] = Field(None, description="User email (optional)")
    created_at: Optional[datetime] = Field(None, description="Creation timestamp")
    updated_at: Optional[datetime] = Field(None)
