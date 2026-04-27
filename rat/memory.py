#!/usr/bin/env python3
"""
Minimal persistent setup history for SetupAgent.

This module intentionally stores only the information that is both:
- available from the current SetupAgent workflow
- consumed by future SetupAgent runs
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List


class EnvConfigMemory:
    """Persistent setup-history store used by SetupAgent."""

    def __init__(self, memory_dir: str = ".memory"):
        self.memory_dir = Path(memory_dir)
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.history_file = self.memory_dir / "setup_history.json"
        self.setup_history = self._load_setup_history()

    def _load_setup_history(self) -> List[Dict[str, Any]]:
        if not self.history_file.exists():
            return []

        try:
            with open(self.history_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception as e:
            print(f"⚠️ Failed to load setup history: {e}")
            return []

    def _save_setup_history(self) -> None:
        try:
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(self.setup_history, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"⚠️ Failed to save setup history: {e}")

    def record_setup_result(
        self, project: str, analysis: Dict[str, Any], result: Dict[str, Any]
    ) -> None:
        """Persist the outcome of one SetupAgent run."""
        entry = {
            "project": project,
            "language": analysis.get("language", "unknown"),
            "version": analysis.get("version", "latest"),
            "frameworks": list(analysis.get("frameworks", [])),
            "dependencies": list(analysis.get("dependencies", [])),
            "recommended_base_image": result.get("recommended_base_image", ""),
            "selected_version": result.get("selected_version", ""),
            "build_successful": result.get("build_successful", False),
            "timestamp": datetime.now().isoformat(),
        }
        self.setup_history.append(entry)
        self._save_setup_history()

    def retrieve_similar_setups(
        self, analysis: Dict[str, Any], top_k: int = 3, min_score: float = 0.3
    ) -> List[Dict[str, Any]]:
        """Return the most similar historical setup results."""
        scored = []
        for entry in self.setup_history:
            score = self._calculate_similarity(analysis, entry)
            if score >= min_score:
                scored.append({"entry": entry, "similarity": score})

        scored.sort(
            key=lambda item: (
                item["similarity"],
                item["entry"].get("timestamp", ""),
            ),
            reverse=True,
        )
        return scored[:top_k]

    def _calculate_similarity(
        self, analysis: Dict[str, Any], entry: Dict[str, Any]
    ) -> float:
        language = analysis.get("language")
        if not language or language != entry.get("language"):
            return 0.0

        score = 0.5

        if analysis.get("version") and analysis.get("version") == entry.get("version"):
            score += 0.1

        frameworks_a = set(analysis.get("frameworks", []))
        frameworks_b = set(entry.get("frameworks", []))
        if frameworks_a and frameworks_b:
            overlap = len(frameworks_a & frameworks_b) / len(
                frameworks_a | frameworks_b
            )
            score += 0.25 * overlap

        deps_a = set(analysis.get("dependencies", []))
        deps_b = set(entry.get("dependencies", []))
        if deps_a and deps_b:
            overlap = len(deps_a & deps_b) / len(deps_a | deps_b)
            score += 0.15 * overlap

        return min(score, 1.0)

    def format_history_hint(self, analysis: Dict[str, Any], top_k: int = 2) -> str:
        """Format historical suggestions as a weak prompt hint / log message."""
        matches = self.retrieve_similar_setups(analysis, top_k=top_k)
        if not matches:
            return ""

        lines = ["Historical setup hints:"]
        for match in matches:
            entry = match["entry"]
            lines.append(
                f"  - {entry.get('project')}: {entry.get('recommended_base_image')} "
                f"(score={match['similarity']:.2f}, build_successful={entry.get('build_successful', False)})"
            )
        return "\n".join(lines)

    def get_statistics(self) -> Dict[str, Any]:
        successful = sum(
            1 for entry in self.setup_history if entry.get("build_successful", False)
        )
        return {
            "setup_history_count": len(self.setup_history),
            "successful_build_count": successful,
            "history_file": str(self.history_file),
        }

    def __repr__(self) -> str:
        stats = self.get_statistics()
        return (
            "EnvConfigMemory("
            f"history={stats['setup_history_count']}, "
            f"successful_builds={stats['successful_build_count']})"
        )


def create_memory(memory_dir: str = ".memory") -> EnvConfigMemory:
    """Create an EnvConfigMemory instance."""
    return EnvConfigMemory(memory_dir)
