import os
from typing import Any, Dict, List

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("github-repo-insight")

GITHUB_API = "https://api.github.com"
DEFAULT_TIMEOUT = 20.0


def _headers() -> Dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "github-repo-insight-mcp/1.0",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _github_get(path: str, params: Dict[str, Any] | None = None) -> Any:
    url = f"{GITHUB_API}{path}"
    with httpx.Client(timeout=DEFAULT_TIMEOUT, headers=_headers()) as client:
        response = client.get(url, params=params)

    if response.status_code == 404:
        raise ValueError("Resource not found. Check the repository owner/name or whether the repo is public.")

    if response.status_code == 403 and "rate limit" in response.text.lower():
        raise ValueError(
            "GitHub API rate limit reached. Add a GITHUB_TOKEN environment variable to increase the limit."
        )

    response.raise_for_status()
    return response.json()


def _repo_full_name(owner: str, repo: str) -> str:
    return f"{owner.strip()}/{repo.strip()}"


def _repo_info(owner: str, repo: str) -> Dict[str, Any]:
    return _github_get(f"/repos/{owner}/{repo}")


@mcp.tool()
def get_repo_summary(owner: str, repo: str) -> str:
    """Get a compact summary of a public GitHub repository."""
    data = _repo_info(owner, repo)

    topics = data.get("topics") or []
    topics_text = ", ".join(topics[:10]) if topics else "None listed"

    return (
        f"Repository: {data['full_name']}\n"
        f"Description: {data.get('description') or 'No description'}\n"
        f"Default branch: {data.get('default_branch')}\n"
        f"Language: {data.get('language') or 'Unknown'}\n"
        f"Stars: {data.get('stargazers_count', 0)}\n"
        f"Forks: {data.get('forks_count', 0)}\n"
        f"Open issues: {data.get('open_issues_count', 0)}\n"
        f"Watchers: {data.get('subscribers_count', 0)}\n"
        f"Created: {data.get('created_at')}\n"
        f"Last pushed: {data.get('pushed_at')}\n"
        f"License: {(data.get('license') or {}).get('spdx_id', 'None')}\n"
        f"Topics: {topics_text}\n"
        f"URL: {data.get('html_url')}"
    )


@mcp.tool()
def get_latest_release(owner: str, repo: str) -> str:
    """Get the latest release for a public GitHub repository."""
    try:
        data = _github_get(f"/repos/{owner}/{repo}/releases/latest")
    except ValueError as exc:
        if "not found" in str(exc).lower():
            return f"{_repo_full_name(owner, repo)} has no published latest release."
        raise

    body = (data.get("body") or "").strip()
    body_preview = body[:700] + ("..." if len(body) > 700 else "")

    return (
        f"Repository: {_repo_full_name(owner, repo)}\n"
        f"Release name: {data.get('name') or 'Unnamed release'}\n"
        f"Tag: {data.get('tag_name')}\n"
        f"Published at: {data.get('published_at')}\n"
        f"Draft: {data.get('draft')}\n"
        f"Prerelease: {data.get('prerelease')}\n"
        f"URL: {data.get('html_url')}\n"
        f"Notes preview:\n{body_preview or 'No release notes.'}"
    )


@mcp.tool()
def list_recent_commits(owner: str, repo: str, limit: int = 5) -> str:
    """List the most recent commits for a public GitHub repository."""
    limit = max(1, min(limit, 10))
    commits: List[Dict[str, Any]] = _github_get(
        f"/repos/{owner}/{repo}/commits",
        params={"per_page": limit},
    )

    if not commits:
        return f"No commits found for {_repo_full_name(owner, repo)}."

    lines = [f"Recent commits for {_repo_full_name(owner, repo)}:"]
    for idx, commit in enumerate(commits, start=1):
        commit_info = commit.get("commit", {})
        author = (commit_info.get("author") or {}).get("name", "Unknown")
        sha = commit.get("sha", "")[:7]
        message = (commit_info.get("message") or "").splitlines()[0]
        date = (commit_info.get("author") or {}).get("date", "Unknown date")
        lines.append(f"{idx}. {sha} | {author} | {date} | {message}")
    return "\n".join(lines)


@mcp.tool()
def list_open_issues(owner: str, repo: str, limit: int = 5) -> str:
    """List open issues for a public GitHub repository. Pull requests are excluded."""
    limit = max(1, min(limit, 10))
    issues: List[Dict[str, Any]] = _github_get(
        f"/repos/{owner}/{repo}/issues",
        params={"state": "open", "per_page": max(limit * 2, 10)},
    )

    filtered = [issue for issue in issues if "pull_request" not in issue][:limit]

    if not filtered:
        return f"No open issues found for {_repo_full_name(owner, repo)}."

    lines = [f"Open issues for {_repo_full_name(owner, repo)}:"]
    for issue in filtered:
        labels = ", ".join(label["name"] for label in issue.get("labels", [])) or "No labels"
        lines.append(
            f"- #{issue['number']}: {issue['title']} | created {issue.get('created_at')} | "
            f"comments {issue.get('comments', 0)} | labels: {labels} | {issue.get('html_url')}"
        )
    return "\n".join(lines)


@mcp.tool()
def analyze_repo_health(owner: str, repo: str) -> str:
    """Create a higher-level health summary for a public GitHub repository using metadata, releases, commits, and issues."""
    repo_data = _repo_info(owner, repo)
    name = repo_data["full_name"]

    try:
        release_data = _github_get(f"/repos/{owner}/{repo}/releases/latest")
        latest_release = (
            f"Latest release {release_data.get('tag_name')} published {release_data.get('published_at')}"
        )
    except Exception:
        latest_release = "No latest release found"

    commits: List[Dict[str, Any]] = _github_get(
        f"/repos/{owner}/{repo}/commits",
        params={"per_page": 5},
    )
    issues: List[Dict[str, Any]] = _github_get(
        f"/repos/{owner}/{repo}/issues",
        params={"state": "open", "per_page": 15},
    )
    issues = [issue for issue in issues if "pull_request" not in issue][:5]

    pushed_at = repo_data.get("pushed_at", "unknown")
    archived = repo_data.get("archived", False)
    stars = repo_data.get("stargazers_count", 0)
    forks = repo_data.get("forks_count", 0)
    open_issues = repo_data.get("open_issues_count", 0)

    health_signals = []
    if archived:
        health_signals.append("Repository is archived, which usually means low active maintenance.")
    else:
        health_signals.append("Repository is not archived.")

    health_signals.append(f"Last push timestamp: {pushed_at}.")
    health_signals.append(f"Popularity indicators: {stars} stars and {forks} forks.")
    health_signals.append(f"Reported open issues count: {open_issues}.")
    health_signals.append(latest_release + ".")

    if commits:
        latest_commit = commits[0].get("commit", {})
        health_signals.append(
            "Most recent commit: "
            f"{(latest_commit.get('author') or {}).get('date', 'unknown')} - "
            f"{(latest_commit.get('message') or '').splitlines()[0]}"
        )

    issue_lines = []
    for issue in issues:
        issue_lines.append(
            f"#{issue['number']} {issue['title']} (comments: {issue.get('comments', 0)}, created: {issue.get('created_at')})"
        )

    return (
        f"Repository health summary for {name}\n\n"
        f"Description: {repo_data.get('description') or 'No description'}\n"
        f"Default branch: {repo_data.get('default_branch')}\n"
        f"License: {(repo_data.get('license') or {}).get('spdx_id', 'None')}\n\n"
        f"Key signals:\n- " + "\n- ".join(health_signals) + "\n\n"
        f"Top open issues to inspect:\n" + ("\n".join(f"- {line}" for line in issue_lines) if issue_lines else "- No open issues found")
    )


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
