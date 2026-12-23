"""Launch tuicr and carry unchanged file marks into a new local review."""

import argparse
import copy
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def carry_forward(previous: dict, current: dict) -> tuple[dict, list[str]]:
    """Return a copy of a fresh local session with unchanged files marked read.

    Match tuicr's diff-content hash, not commit identifiers or line numbers.
    Preserve all current metadata and comments. Never combine marks from several
    old sessions, or restore marks into an already-reviewed target session.
    """
    result = copy.deepcopy(current)
    if previous.get("version") != "1.3" or current.get("version") != "1.3":
        return result, []
    if previous.get("pr_session_key") or current.get("pr_session_key"):
        return result, []
    sources = {"commit_range", "staged_unstaged_and_commits"}
    if previous.get("diff_source") not in sources:
        return result, []
    if current.get("diff_source") not in sources:
        return result, []
    if not previous.get("repo_path") or not current.get("repo_path"):
        return result, []
    if Path(previous["repo_path"]).resolve() != Path(current["repo_path"]).resolve():
        return result, []
    if (
        not current.get("branch_name")
        or previous.get("branch_name") != current["branch_name"]
    ):
        return result, []
    if (previous.get("diff_source"), previous.get("commit_range")) == (
        current.get("diff_source"),
        current.get("commit_range"),
    ):
        return result, []
    if current.get("review_comments") or any(
        file.get("reviewed")
        or file.get("reviewed_hunks")
        or file.get("file_comments")
        or file.get("line_comments")
        for file in current.get("files", {}).values()
    ):
        return result, []
    copied = []
    for path, file in result.get("files", {}).items():
        old_file = previous.get("files", {}).get(path, {})
        old_hash = old_file.get("content_hash")
        if (
            old_file.get("reviewed") is True
            and type(old_hash) is int
            and type(file.get("content_hash")) is int
            and old_hash == file.get("content_hash")
            and old_file.get("status") == file.get("status")
        ):
            file["reviewed"] = True
            copied.append(path)
    return result, copied


def editable_arguments(arguments: list[str]) -> list[str]:
    """Include local edits with a revision range unless the scope forbids it."""
    if os.environ.get("TUICR_INCLUDE_WORKTREE", "1") == "0":
        return arguments
    if any(arg in ("pr", "mr", "review", "update") for arg in arguments):
        return arguments
    if any(
        arg in ("-w", "--working-tree", "-p", "--path", "--file", "-A", "--all-files")
        or arg.startswith(("--path=", "--file=", "-p"))
        for arg in arguments
    ):
        return arguments
    if any(
        arg in ("-r", "--revisions") or arg.startswith(("--revisions=", "-r"))
        for arg in arguments
    ):
        return [*arguments, "-w"]
    return arguments


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError(f"expected an object in {path}")
    return value


def snapshots(binary: str, repo: Path) -> dict[Path, dict]:
    output = subprocess.check_output(
        [binary, "review", "list", "--repo", str(repo)], text=True, timeout=5
    )
    result = {}
    for row in json.loads(output):
        if row.get("kind") != "local":
            continue
        path = Path(row["path"]).resolve()
        try:
            result[path] = read_json(path)
        except (OSError, ValueError):
            continue
    return result


def same_context(previous: dict, current: dict) -> bool:
    sources = {"commit_range", "staged_unstaged_and_commits"}
    return (
        previous.get("diff_source") in sources
        and current.get("diff_source") in sources
        and previous.get("branch_name") == current.get("branch_name")
        and bool(current.get("branch_name"))
        and bool(previous.get("repo_path"))
        and bool(current.get("repo_path"))
        and Path(previous["repo_path"]).resolve()
        == Path(current["repo_path"]).resolve()
        and not previous.get("pr_session_key")
        and not current.get("pr_session_key")
    )


def latest_snapshot(saved: dict[Path, dict], current: dict) -> dict | None:
    eligible = [value for value in saved.values() if same_context(value, current)]
    if not eligible:
        return None
    return max(
        eligible,
        key=lambda value: datetime.fromisoformat(
            value["updated_at"].replace("Z", "+00:00")
        ),
    )


@contextmanager
def storage_lock(reviews: Path, timeout: float = 2):
    """Use tuicr's exclusive-create lock, without deleting other owners' locks."""
    path = reviews / ".tuicr.lock"
    deadline = time.monotonic() + timeout
    while True:
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise TimeoutError("review storage is busy; skipping carry-forward")
            time.sleep(0.025)
    try:
        with os.fdopen(descriptor, "w") as lock:
            lock.write(f"{os.getpid()} {datetime.now(timezone.utc).isoformat()}\n")
            lock.flush()
            os.fsync(lock.fileno())
        yield
    finally:
        path.unlink()


def atomic_json(path: Path, value: dict) -> None:
    descriptor, name = tempfile.mkstemp(prefix=".carry-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "w") as output:
            json.dump(value, output, indent=2)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def active_path(reviews: Path, pid: int) -> Path | None:
    registry = read_json(reviews / "active_sessions.json")
    matches = [
        entry for entry in registry.get("sessions", []) if entry.get("pid") == pid
    ]
    if len(matches) != 1:
        return None
    path = Path(matches[0]["path"]).resolve()
    if path.parent != (reviews / "sessions").resolve():
        raise ValueError("active session is outside the review sessions directory")
    return path


def restore(reviews: Path, path: Path, pid: int, saved: dict[Path, dict]) -> int:
    """Re-check the new process's session under the native lock, then back it up."""
    with storage_lock(reviews):
        if active_path(reviews, pid) != path or path in saved:
            return 0
        current = read_json(path)
        previous = latest_snapshot(saved, current)
        if previous is None:
            return 0
        updated, copied = carry_forward(previous, current)
        if not copied:
            return 0
        index_path = reviews / "index.json"
        index = read_json(index_path)
        if index.get("version") != "2.0":
            raise ValueError("unsupported review index format; skipping carry-forward")
        entries = [
            entry
            for group in index["entries"].values()
            for entry in group
            if (reviews / entry["path"]).resolve() == path
        ]
        if len(entries) != 1:
            raise ValueError("review index has no unique entry for the new session")
        updated["updated_at"] = datetime.now(timezone.utc).isoformat()
        entries[0]["updated_at"] = updated["updated_at"]
        entries[0]["display"]["reviewed_count"] = sum(
            file.get("reviewed") is True for file in updated["files"].values()
        )
        backup = reviews / "carry-forward-backups" / uuid.uuid4().hex
        backup.mkdir(parents=True, mode=0o700)
        shutil.copy2(path, backup / "session.json")
        shutil.copy2(index_path, backup / "index.json")
        atomic_json(path, updated)
        try:
            atomic_json(index_path, index)
        except OSError:
            atomic_json(path, current)
            raise
        return len(copied)


def reviews_directory(saved: dict[Path, dict]) -> Path:
    if saved:
        return next(iter(saved)).parent.parent
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/tuicr/reviews"
    return (
        Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
        / "tuicr/reviews"
    )


def restore_when_ready(
    process: subprocess.Popen, reviews: Path, saved: dict[Path, dict]
) -> int:
    deadline = time.monotonic() + 8
    while process.poll() is None and time.monotonic() < deadline:
        try:
            path = active_path(reviews, process.pid)
            if path is not None and path.exists():
                return restore(reviews, path, process.pid, saved)
        except FileNotFoundError:
            pass
        time.sleep(0.05)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--ready-file", type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    arguments = parser.parse_args()
    command = arguments.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("expected -- followed by the tuicr command")
    repo = arguments.repo.resolve()
    command = [command[0], *editable_arguments(command[1:])]
    warning = ""
    saved = {}
    if os.environ.get("TUICR_CARRY_FORWARD", "1") != "0":
        try:
            saved = snapshots(command[0], repo)
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            subprocess.SubprocessError,
        ) as error:
            warning = f"Could not read previous review: {error}"
    try:
        process = subprocess.Popen(command, cwd=repo)
    except OSError as error:
        if arguments.ready_file:
            atomic_json(arguments.ready_file, {"restored": 0, "warning": str(error)})
        raise
    for signum in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(
            signum,
            lambda number, frame: (
                process.send_signal(number) if process.poll() is None else None
            ),
        )
    restored = 0
    try:
        if saved:
            restored = restore_when_ready(process, reviews_directory(saved), saved)
    except (OSError, ValueError, KeyError, TypeError) as error:
        warning = f"Could not carry reviewed marks forward: {error}"
    finally:
        if arguments.ready_file:
            try:
                atomic_json(
                    arguments.ready_file, {"restored": restored, "warning": warning}
                )
            except OSError as error:
                print(
                    f"[tuicr] Could not report carry-forward result: {error}",
                    file=sys.stderr,
                )
    status = process.wait()
    return status if status >= 0 else 128 - status


if __name__ == "__main__":
    raise SystemExit(main())
