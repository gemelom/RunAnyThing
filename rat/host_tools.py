"""Lightweight host-side tool implementations.

These tools execute on the **host machine** (not inside the Docker container)
and call external APIs.  They return raw data for the CodeAgent LLM to
analyse — no nested LLM calls.
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path

import requests

logger = logging.getLogger(__name__)

_HEADERS = {"User-Agent": "Mozilla/5.0 (RunAnyThing/1.0)"}
_TIMEOUT = 15  # seconds


# ---------------------------------------------------------------------------
# search_web
# ---------------------------------------------------------------------------


def search_web(query: str, max_results: int = 5) -> str:
    """Search Stack Overflow and GitHub Issues for *query*.

    Returns a formatted text block with results from both sources.
    """
    parts: list[str] = []

    # --- Stack Overflow ---
    try:
        so_results = _search_stackoverflow(query, limit=max_results)
        if so_results:
            parts.append("## Stack Overflow Results\n")
            for i, r in enumerate(so_results, 1):
                parts.append(
                    f"{i}. [{r['title']}]({r['link']}) (score: {r['score']})\n"
                    f"   {r['body_preview']}\n"
                )
                if r.get("top_answer"):
                    parts.append(f"   Top answer: {r['top_answer']}\n")
    except Exception as e:
        parts.append(f"Stack Overflow search failed: {e}\n")

    # --- GitHub Issues ---
    try:
        gh_results = _search_github_issues(query, limit=max_results)
        if gh_results:
            parts.append("## GitHub Issue Results\n")
            for i, r in enumerate(gh_results, 1):
                parts.append(
                    f"{i}. [{r['title']}]({r['link']}) "
                    f"({r['state']}, comments: {r['comments']})\n"
                    f"   {r['body_preview']}\n"
                )
    except Exception as e:
        parts.append(f"GitHub Issues search failed: {e}\n")

    if not parts:
        return f"No results found for query: {query}"
    return "\n".join(parts)


def _search_stackoverflow(query: str, limit: int = 5) -> list[dict]:
    """Search Stack Overflow via the Stack Exchange API."""
    api_url = "https://api.stackexchange.com/2.3/search/advanced"
    params = {
        "q": query,
        "order": "desc",
        "sort": "relevance",
        "site": "stackoverflow",
        "pagesize": limit,
        "filter": "withbody",
    }
    resp = requests.get(api_url, params=params, timeout=_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()

    results = []
    for item in data.get("items", [])[:limit]:
        body = re.sub(r"<[^>]+>", "", item.get("body", ""))
        body_preview = body[:300].replace("\n", " ")

        entry: dict = {
            "title": item.get("title", ""),
            "link": item.get("link", ""),
            "score": item.get("score", 0),
            "body_preview": body_preview,
            "top_answer": None,
        }

        # Fetch the top answer.
        qid = item.get("question_id")
        if qid:
            try:
                ans_url = f"https://api.stackexchange.com/2.3/questions/{qid}/answers"
                ans_params = {
                    "order": "desc",
                    "sort": "votes",
                    "site": "stackoverflow",
                    "filter": "withbody",
                    "pagesize": 1,
                }
                ans_resp = requests.get(ans_url, params=ans_params, timeout=_TIMEOUT)
                ans_resp.raise_for_status()
                ans_data = ans_resp.json()
                if ans_data.get("items"):
                    ans_body = re.sub(
                        r"<[^>]+>", "", ans_data["items"][0].get("body", "")
                    )
                    entry["top_answer"] = ans_body[:500]
            except Exception:
                pass

        results.append(entry)
    return results


def _search_github_issues(query: str, limit: int = 5) -> list[dict]:
    """Search GitHub Issues via the GitHub Search API."""
    api_url = "https://api.github.com/search/issues"
    params = {
        "q": query,
        "sort": "relevance",
        "order": "desc",
        "per_page": limit,
    }
    resp = requests.get(api_url, params=params, headers=_HEADERS, timeout=_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()

    results = []
    for item in data.get("items", [])[:limit]:
        body = (item.get("body") or "")[:300].replace("\n", " ")
        results.append(
            {
                "title": item.get("title", ""),
                "link": item.get("html_url", ""),
                "state": item.get("state", "unknown"),
                "comments": item.get("comments", 0),
                "body_preview": body,
            }
        )
    return results


# ---------------------------------------------------------------------------
# retrieve_image
# ---------------------------------------------------------------------------


def retrieve_image(repo_path: str, query_limit: int = 10) -> str:
    """Search Docker Hub for base images relevant to the repository.

    Returns a formatted text listing matching images and their available tags.
    """
    # Infer language from repo contents.
    language = _detect_language(repo_path)
    search_terms = [language] if language else []
    search_terms += _extract_image_keywords(repo_path)

    if not search_terms:
        return "Could not determine search terms for Docker Hub."

    all_images: list[dict] = []
    seen_names: set[str] = set()

    for term in search_terms:
        try:
            images = _search_docker_hub(term, limit=query_limit)
            for img in images:
                name = img.get("repo_name", "")
                if name not in seen_names:
                    seen_names.add(name)
                    all_images.append(img)
        except Exception as e:
            logger.warning("Docker Hub search for '%s' failed: %s", term, e)

    if not all_images:
        return f"No Docker Hub images found for: {', '.join(search_terms)}"

    # Build output.
    lines = [f"## Docker Hub Image Results (language: {language})\n"]
    for i, img in enumerate(all_images[:15], 1):
        name = img.get("repo_name", "unknown")
        desc = img.get("short_description", "")
        stars = img.get("star_count", 0)
        official = img.get("is_official", False)
        badge = " [OFFICIAL]" if official else ""
        lines.append(f"{i}. **{name}**{badge} — {desc} (stars: {stars})")

        # Fetch tags for top results.
        if "/" in name:
            ns, repo = name.split("/", 1)
        else:
            ns, repo = "library", name
        try:
            tags = _fetch_docker_hub_tags(ns, repo, limit=10)
            if tags:
                tag_names = [t.get("name", "") for t in tags]
                lines.append(f"   Tags: {', '.join(tag_names)}")
        except Exception:
            pass

    return "\n".join(lines)


def _search_docker_hub(query: str, limit: int = 10) -> list[dict]:
    """Search Docker Hub repositories."""
    url = "https://hub.docker.com/v2/search/repositories"
    resp = requests.get(
        url, params={"query": query, "page_size": limit}, timeout=_TIMEOUT
    )
    resp.raise_for_status()
    return resp.json().get("results", [])


def _fetch_docker_hub_tags(
    namespace: str, repository: str, limit: int = 10
) -> list[dict]:
    """Fetch available tags for a Docker Hub repository."""
    url = f"https://hub.docker.com/v2/repositories/{namespace}/{repository}/tags"
    resp = requests.get(url, params={"page_size": limit}, timeout=_TIMEOUT)
    resp.raise_for_status()
    return resp.json().get("results", [])


def _detect_language(repo_path: str) -> str | None:
    """Heuristic: detect primary language from repo file extensions."""
    if not os.path.isdir(repo_path):
        return None
    ext_counts: dict[str, int] = {}
    for root, _dirs, files in os.walk(repo_path):
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext:
                ext_counts[ext] = ext_counts.get(ext, 0) + 1
    lang_map = {
        ".py": "python",
        ".java": "java",
        ".js": "node",
        ".ts": "node",
        ".rs": "rust",
        ".go": "go",
    }
    for ext, _count in sorted(ext_counts.items(), key=lambda x: -x[1]):
        if ext in lang_map:
            return lang_map[ext]
    return None


def _extract_image_keywords(repo_path: str) -> list[str]:
    """Extract extra Docker Hub search keywords from repo config files."""
    keywords: list[str] = []
    for filename in ("Dockerfile", "docker-compose.yml", ".python-version"):
        if os.path.exists(os.path.join(repo_path, filename)):
            keywords.append(os.path.splitext(filename)[0])
    return keywords


# ---------------------------------------------------------------------------
# retrieve_issue
# ---------------------------------------------------------------------------


def retrieve_issue(error_message: str, repo: str | None = None) -> str:
    """Search GitHub Issues for *error_message*.

    If local issue data exists at ``<repo_path>/issues.json``, search that
    first (mirroring the original tool's local-search behaviour).  Otherwise
    fall back to the GitHub Search API.
    """
    results: list[dict] = []

    # Try GitHub Search API.
    query = error_message[:200]
    if repo:
        query = f"repo:{repo} {query}"
    try:
        results = _search_github_issues(query, limit=5)
    except Exception as e:
        logger.warning("GitHub issue search failed: %s", e)

    if not results:
        return f"No GitHub issues found for: {error_message[:100]}"

    lines = ["## GitHub Issue Results\n"]
    for i, r in enumerate(results, 1):
        lines.append(
            f"{i}. [{r['title']}]({r['link']}) "
            f"({r['state']}, comments: {r['comments']})\n"
            f"   {r['body_preview']}\n"
        )
    return "\n".join(lines)
