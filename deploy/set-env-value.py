#!/usr/bin/env python3
"""Set one KEY=VALUE entry in an environment file.

The value is read from standard input so it does not show in process arguments.
The update is atomic, keeps the file owner and mode, and uses a directory lock
to serialize concurrent updates.
"""

from __future__ import annotations

import fcntl
import os
import re
import stat
import sys
import tempfile

KEY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class EnvFileError(Exception):
    """Raised when the environment file cannot be updated."""


def validate_key(key: str) -> None:
    if not KEY_RE.fullmatch(key):
        raise ValueError("invalid key")


def read_value(stream) -> str:
    raw = stream.read()
    if raw.endswith("\n"):
        raw = raw[:-1]
    if raw.endswith("\r"):
        raw = raw[:-1]
    if any(char in raw for char in "\r\n\0"):
        raise ValueError("value must be one line")
    if not raw.strip():
        raise ValueError("value must not be empty")
    return raw


def update_env_file(path: str, key: str, value: str) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    try:
        lock_fd = os.open(directory, os.O_RDONLY)
    except OSError as exc:
        raise EnvFileError(f"cannot open directory {directory}: {exc}") from exc
    try:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            with open(path, encoding="utf-8") as handle:
                lines = handle.readlines()
                info = os.fstat(handle.fileno())
        except OSError as exc:
            raise EnvFileError(f"cannot read {path}: {exc}") from exc

        prefix = key + "="
        updated = []
        replaced = False
        for line in lines:
            if line.startswith(prefix):
                if not replaced:
                    updated.append(f"{prefix}{value}\n")
                    replaced = True
            else:
                updated.append(line)
        if not replaced:
            if updated and not updated[-1].endswith("\n"):
                updated[-1] += "\n"
            updated.append(f"{prefix}{value}\n")

        try:
            fd, temporary = tempfile.mkstemp(
                prefix=f".{os.path.basename(path)}.", dir=directory
            )
        except OSError as exc:
            raise EnvFileError(f"cannot create temporary file in {directory}: {exc}") from exc
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.writelines(updated)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.chown(temporary, info.st_uid, info.st_gid)
            except OSError as exc:
                raise EnvFileError(
                    f"cannot preserve owner {info.st_uid}:{info.st_gid} of {path}: {exc}"
                ) from exc
            try:
                os.chmod(temporary, stat.S_IMODE(info.st_mode))
            except OSError as exc:
                raise EnvFileError(f"cannot preserve mode of {path}: {exc}") from exc
            try:
                os.replace(temporary, path)
            except OSError as exc:
                raise EnvFileError(f"cannot replace {path}: {exc}") from exc
            try:
                os.fsync(lock_fd)
            except OSError as exc:
                raise EnvFileError(f"cannot sync directory {directory}: {exc}") from exc
        except BaseException:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
    finally:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
        finally:
            os.close(lock_fd)


def main() -> int:
    if len(sys.argv) != 3:
        print(f"usage: {sys.argv[0]} PATH KEY", file=sys.stderr)
        return 2
    path, key = sys.argv[1], sys.argv[2]
    try:
        validate_key(key)
        value = read_value(sys.stdin)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    try:
        update_env_file(path, key, value)
    except (EnvFileError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
