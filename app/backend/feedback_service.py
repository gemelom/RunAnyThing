import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import uuid4

from .schemas import UserFeedback


class FeedbackService:
    """Service for managing user feedback with JSON file storage."""

    def __init__(self, data_dir: str | None = None):
        if data_dir is None:
            data_dir = os.environ.get(
                "RAT_DATA_DIR",
                os.path.join(
                    os.path.expanduser("~"), ".runanything", "data", "feedback"
                ),
            )
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.index_file = self.data_dir / "index.json"
        self._ensure_index()

    def _ensure_index(self):
        """Ensure index file exists."""
        if not self.index_file.exists():
            self.index_file.write_text(json.dumps({"feedbacks": []}, indent=2))

    def _load_index(self) -> dict:
        """Load the feedback index."""
        try:
            return json.loads(self.index_file.read_text())
        except (json.JSONDecodeError, FileNotFoundError):
            return {"feedbacks": []}

    def _save_index(self, index: dict):
        """Save the feedback index."""
        self.index_file.write_text(json.dumps(index, indent=2, default=str))

    def submit_feedback(self, feedback: UserFeedback) -> UserFeedback:
        """Submit new feedback."""
        if not feedback.feedback_id:
            feedback.feedback_id = str(uuid4())
        if not feedback.created_at:
            feedback.created_at = datetime.utcnow()

        # Save feedback to file
        feedback_file = self.data_dir / f"{feedback.feedback_id}.json"
        feedback_file.write_text(
            json.dumps(feedback.model_dump(), indent=2, default=str)
        )

        # Update index
        index = self._load_index()
        index["feedbacks"].append(
            {
                "feedback_id": feedback.feedback_id,
                "task_id": feedback.task_id,
                "repo_name": feedback.repo_name,
                "status": feedback.status,
                "overall_rating": feedback.overall_rating,
                "created_at": feedback.created_at.isoformat(),
            }
        )
        self._save_index(index)

        return feedback

    def get_feedback(self, feedback_id: str) -> Optional[UserFeedback]:
        """Get a specific feedback by ID."""
        feedback_file = self.data_dir / f"{feedback_id}.json"
        if not feedback_file.exists():
            return None

        try:
            data = json.loads(feedback_file.read_text())
            # Convert ISO format strings back to datetime if needed
            if isinstance(data.get("created_at"), str):
                data["created_at"] = datetime.fromisoformat(
                    data["created_at"].replace("Z", "+00:00")
                )
            if isinstance(data.get("updated_at"), str):
                data["updated_at"] = datetime.fromisoformat(
                    data["updated_at"].replace("Z", "+00:00")
                )
            return UserFeedback(**data)
        except (json.JSONDecodeError, ValueError) as e:
            return None

    def get_all_feedback(self, skip: int = 0, limit: int = 50) -> list[UserFeedback]:
        """Get all feedback with pagination."""
        index = self._load_index()
        feedbacks = []

        for item in index["feedbacks"][skip : skip + limit]:
            feedback = self.get_feedback(item["feedback_id"])
            if feedback:
                feedbacks.append(feedback)

        return feedbacks

    def get_feedback_by_task(self, task_id: str) -> list[UserFeedback]:
        """Get all feedback for a specific task."""
        index = self._load_index()
        feedbacks = []

        for item in index["feedbacks"]:
            if item["task_id"] == task_id:
                feedback = self.get_feedback(item["feedback_id"])
                if feedback:
                    feedbacks.append(feedback)

        return feedbacks

    def get_stats(self) -> dict:
        """Get feedback statistics."""
        index = self._load_index()
        feedbacks = index["feedbacks"]

        if not feedbacks:
            return {
                "total": 0,
                "avg_overall_rating": 0,
                "avg_ease_of_use_rating": 0,
                "by_status": {},
            }

        total = len(feedbacks)
        avg_overall = sum(f["overall_rating"] for f in feedbacks) / total
        avg_ease = sum(f.get("ease_of_use_rating", 0) for f in feedbacks) / total

        by_status = {}
        for feedback in feedbacks:
            status = feedback["status"]
            by_status[status] = by_status.get(status, 0) + 1

        return {
            "total": total,
            "avg_overall_rating": round(avg_overall, 2),
            "avg_ease_of_use_rating": round(avg_ease, 2),
            "by_status": by_status,
        }

    def delete_feedback(self, feedback_id: str) -> bool:
        """Delete feedback by ID."""
        feedback_file = self.data_dir / f"{feedback_id}.json"
        if not feedback_file.exists():
            return False

        feedback_file.unlink()

        # Update index
        index = self._load_index()
        index["feedbacks"] = [
            f for f in index["feedbacks"] if f["feedback_id"] != feedback_id
        ]
        self._save_index(index)

        return True
