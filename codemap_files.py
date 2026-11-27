# codemap_files.py - loads the project config and gives the one list of the files that the code map shows.
# extract.py, render.py and check_map_tags.py all use it.

import json
import pathlib


# ----------------------------------------------------------------------------------------------------------------------
DEFAULTS = {
    "title":       "Code Map",
    "src":         ".",
    "out":         "codemap_out/codemap.html",
    "agent_tag":   "agent",
    "headers":     [".h", ".hpp", ".hh", ".hxx"],
    "sources":     [".cpp", ".cc", ".cxx", ".c"],
    "skip_dirs":   ["build", "out", "bin", "external", "third_party", "vendor", "tests", ".git", "codemap_out"],
    "skip_files":  [],
    "head_lines":  15,
    "max_words":   25,
    "stages":      None,
    "folders":     {},
    "roles":       {},
    "light_roles": [],
    "agents":      {},
}


def load_config(path):
    """Read the config file. Relative paths in it ("src", "out") are relative to the folder of the config file."""
    path = pathlib.Path(path).resolve()
    if not path.is_file():
        raise SystemExit(f"codemap: no config file at {path}. Copy codemap.config.example.json there and edit it.")
    cfg = dict(DEFAULTS)
    cfg.update({k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if not k.startswith("_")})
    cfg["src"] = (path.parent / cfg["src"]).resolve()
    cfg["out"] = (path.parent / cfg["out"]).resolve()
    cfg.setdefault("root_name", cfg["src"].name)
    return cfg


def is_header(rel, cfg):
    return pathlib.PurePosixPath(rel).suffix in cfg["headers"]


def own_header(rel, have, cfg):
    """The header with the same name as a source file, or "" when there is none."""
    if is_header(rel, cfg):
        return ""
    stem = rel.rsplit(".", 1)[0]
    return next((stem + h for h in cfg["headers"] if stem + h in have), "")


def source_files(cfg):
    """All headers and sources under "src", as paths relative to "src", with forward slashes."""
    base  = cfg["src"]
    exts  = set(cfg["headers"]) | set(cfg["sources"])
    skipd = set(cfg["skip_dirs"])
    skipf = set(cfg["skip_files"])
    out   = []
    for p in sorted(base.rglob("*")):
        if p.suffix not in exts or not p.is_file():
            continue
        rel = p.relative_to(base)
        if any(part in skipd for part in rel.parts[:-1]) or p.name in skipf or rel.as_posix() in skipf:
            continue
        out.append(rel.as_posix())
    return out


def map_files(cfg):
    """The files that need an @map: line: every header, and every source file that has no header of the same name."""
    files = source_files(cfg)
    have  = set(files)
    return [f for f in files if is_header(f, cfg) or not own_header(f, have, cfg)]
