import json
import os
import re
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen


OWNER = "mohakuu"
START = "<!-- recent-repositories:start -->"
END = "<!-- recent-repositories:end -->"
JST = timezone(timedelta(hours=9), "JST")
PAGE_SIZE = 100
RECENT_COUNT = 5
MAX_PAGES = 10


def recent_repository_lines():
    lines = []
    for page in range(1, MAX_PAGES + 1):
        url = (
            f"https://api.github.com/users/{OWNER}/repos"
            f"?type=owner&sort=pushed&direction=desc&per_page={PAGE_SIZE}&page={page}"
        )
        request = Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "mohakuu-profile-readme",
            },
        )
        with urlopen(request, timeout=15) as response:
            repositories = json.load(response)

        if not isinstance(repositories, list):
            raise ValueError("Expected a repository list from GitHub")

        for repository in repositories:
            line = repository_line(repository)
            if line is not None:
                lines.append(line)
                if len(lines) == RECENT_COUNT:
                    return lines

        if len(repositories) < PAGE_SIZE:
            break
    else:
        if not lines:
            raise ValueError("Reached the page limit while checking public repositories")

    if not lines:
        return [f"[公開リポジトリの一覧を見る](https://github.com/{OWNER}?tab=repositories)"]
    return lines


def repository_line(repository):
    if not isinstance(repository, dict):
        raise ValueError("Expected a repository object from GitHub")

    name = repository.get("name")
    excluded = [repository.get(key) for key in ("private", "fork", "archived")]
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise ValueError("GitHub returned an invalid repository name")
    if not all(isinstance(flag, bool) for flag in excluded):
        raise ValueError(f"GitHub omitted repository flags for {name}")
    if name.casefold() == OWNER.casefold() or any(excluded):
        return None

    size = repository.get("size")
    if type(size) is not int or size < 0 or "pushed_at" not in repository:
        raise ValueError(f"GitHub omitted push information for {name}")
    pushed_at = repository["pushed_at"]
    if pushed_at is None or size == 0:
        return None
    if not isinstance(pushed_at, str):
        raise ValueError(f"GitHub returned an invalid push date for {name}")
    pushed = datetime.fromisoformat(pushed_at.replace("Z", "+00:00"))
    if pushed.tzinfo is None:
        raise ValueError(f"GitHub's push date has no time zone for {name}")
    pushed = pushed.astimezone(JST)

    label = re.sub(r"(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])", r"\\_", name)
    parts = [f"**[{label}](https://github.com/{OWNER}/{name})**"]
    if "language" not in repository:
        raise ValueError(f"GitHub omitted the language field for {name}")
    language = repository["language"]
    if language is not None:
        if not isinstance(language, str) or not language.isprintable() or not language.strip():
            raise ValueError(f"GitHub returned an invalid language for {name}")
        language = language.strip()
        if "`" in language:
            fence = "`" * (max(len(run) for run in re.findall(r"`+", language)) + 1)
            parts.append(f"{fence} {language} {fence}")
        else:
            parts.append(f"`{language}`")
    parts.append(f"{pushed.year}年{pushed.month}月{pushed.day}日に更新")
    return " · ".join(parts)


def update_readme(path):
    original = path.read_bytes().decode("utf-8")
    lines = original.splitlines(keepends=True)
    markers = [line.rstrip("\r\n") for line in lines]
    if original.count(START) != 1 or original.count(END) != 1:
        raise ValueError("Expected exactly one pair of recent-repositories markers")
    start, end = markers.index(START), markers.index(END)
    if start >= end:
        raise ValueError("The recent-repositories markers are out of order")

    newline = "\r\n" if lines[start].endswith("\r\n") else "\n"
    snapshot = [f"- {line}" for line in recent_repository_lines()]
    section = newline.join(("", *snapshot, "", ""))
    updated = "".join(lines[: start + 1]) + section + "".join(lines[end:])
    if updated == original:
        return

    # Replace the README atomically so an interrupted write keeps the old snapshot.
    with tempfile.TemporaryDirectory(dir=path.parent) as temporary_directory:
        replacement = Path(temporary_directory) / path.name
        replacement.write_bytes(updated.encode("utf-8"))
        replacement.chmod(path.stat().st_mode)
        os.replace(replacement, path)


if __name__ == "__main__":
    try:
        update_readme(Path("README.md"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"Could not update recent repositories: {error}") from error
