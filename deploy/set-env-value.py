#!/usr/bin/env python3
"""Set one KEY=VALUE entry in an environment file.

The value is read from standard input so it does not show in process arguments.
The update is atomic and keeps the file owner and mode.
"""

import os
import stat
import sys
import tempfile


def main() -> int:
    if len(sys.argv) != 3:
        print(f"usage: {sys.argv[0]} PATH KEY", file=sys.stderr)
        return 2
    path, key = sys.argv[1], sys.argv[2]
    if not key or "=" in key or any(char in key for char in "\r\n\0"):
        print("invalid key", file=sys.stderr)
        return 2
    value = sys.stdin.readline().rstrip("\r\n")
    if not value.strip():
        print("value must not be empty", file=sys.stderr)
        return 2
    if any(char in value for char in "\r\n\0"):
        print("value must be one line", file=sys.stderr)
        return 2

    with open(path, encoding="utf-8") as handle:
        lines = handle.readlines()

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

    info = os.stat(path)
    directory = os.path.dirname(os.path.abspath(path))
    fd, temporary = tempfile.mkstemp(prefix=f".{os.path.basename(path)}.", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.writelines(updated)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, stat.S_IMODE(info.st_mode))
        os.chown(temporary, info.st_uid, info.st_gid)
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
