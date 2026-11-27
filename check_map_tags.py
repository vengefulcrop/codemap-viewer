# check_map_tags.py - the gate check of the code map: every header, and every source file without its own header,
# must have exactly one "@map:" line near the top.
#
# Use:  python -I check_map_tags.py [--config codemap.config.json] [--list] [patterns...]
# Exit code 0 = all files have a tag, 1 = files without a tag (the script prints them).

import argparse
import fnmatch
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # python -I leaves the script folder off the path
from codemap_files import load_config, map_files  # noqa: E402


# ----------------------------------------------------------------------------------------------------------------------
TAG = re.compile(r"@map:\s*(\S.*?)\s*(?:\*/)?$")


def tag_lines(path, n):
    """Return the @map: texts in the first n lines of a file."""
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            if i >= n:
                break
            m = TAG.search(line)
            if m:
                out.append(m.group(1).strip())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="codemap.config.json")
    ap.add_argument("--list", action="store_true", help="print the files that need a tag, then stop")
    ap.add_argument("paths", nargs="*", help="limit the check to these fnmatch patterns (relative to src), for example core/*")
    a = ap.parse_args()

    cfg   = load_config(a.config)
    files = [p for p in map_files(cfg) if not a.paths or any(fnmatch.fnmatch(p, x) for x in a.paths)]
    if a.list:
        print("\n".join(files))
        return 0

    bad = []
    for rel in files:
        tags = tag_lines(cfg["src"] / rel, cfg["head_lines"])
        if len(tags) != 1:
            bad.append(f"{rel}: {len(tags)} @map lines in the first {cfg['head_lines']} lines (need 1)")
        elif len(tags[0].split()) > cfg["max_words"]:
            bad.append(f"{rel}: @map text has {len(tags[0].split())} words (max {cfg['max_words']})")

    print(f"map tags: {len(files) - len(bad)} of {len(files)} files ok")
    for b in bad:
        print("  " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
