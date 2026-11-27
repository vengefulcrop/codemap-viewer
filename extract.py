# extract.py - reads the C/C++ sources of a project and writes the data of the code map (a JSON file).
#
# Use:  python -I extract.py [--config codemap.config.json] [--out <file.json>]
# No compiler: the script reads the text of the files. It finds:
#   - the folders and files, the line count, the agent tags (<agent_tag>:<agent>) and the @map lines,
#   - the #include "..." lines, resolved to files of the project,
#   - the free functions and the types that each header declares (its exports), with their doc comments,
#   - which file uses which export of a header it includes (a name match in the code, comments removed),
#   - optional: the start stage of each start function (config key "stages").
# Limits: calls through pointers, callbacks or vtables are not found.

import argparse
import json
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # python -I leaves the script folder off the path
from codemap_files import is_header, load_config, own_header, source_files  # noqa: E402


# ----------------------------------------------------------------------------------------------------------------------
RX_MAP      = re.compile(r"@map:\s*(\S.*?)\s*(?:\*/)?$")
RX_MAP_NOTE = re.compile(r"@map-note:\s*(\S.*?)\s*(?:\*/)?$")
RX_MAP_WHY  = re.compile(r"@map-why:\s*(\S.*?)\s*(?:\*/)?$")
RX_INCLUDE  = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.M)
RX_FUNC     = re.compile(r"^[\w:<>,\s\*&~]*?\b([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:const\s*)?(?:noexcept\s*)?(?:->\s*[\w:<>\*&\s]+)?;")
RX_EXTERN   = re.compile(r"^extern\s+(?!\"C\")[\w:<>,\s\*&]+?\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*;")
RX_FDEF     = re.compile(r"^(?:template\s*<.*>\s*)?(?:inline\s+|static\s+|constexpr\s+)*[\w:<>,\s\*&~]*?\b([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:const\s*)?(?:noexcept\s*)?(?:->\s*[\w:<>\*&\s]+)?$")
RX_TYPE     = re.compile(r"^\s*(?:class|struct|enum\s+class|enum)\s+(?:\w+\s+)?([A-Z]\w*)\s*(?:final\s*)?(?::[^{;]*)?\{")
RX_AGENT    = None  # set in main() from the config key "agent_tag"
RX_TAGSTRIP = None
KEYWORDS    = {"if", "for", "while", "switch", "return", "sizeof", "static_assert", "decltype", "alignof", "operator", "defined"}
LIFE        = re.compile(r"^(Install|Init|Shutdown|Uninstall|Register[A-Z]|Start|Stop)")
DATA        = re.compile(r"^(Get|Set|Color|Colour|Load|Save|Read|Write|Find|Is|Has)")


def strip_comments(text):
    """Remove // and /* */ comments and string literals, so a name match sees only code."""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    return re.sub(r'"(?:\\.|[^"\\\n])*"', '""', text)


def clean_doc(lines):
    """Join doc comment lines and remove the comment marks and the agent tags."""
    out = []
    for l in lines:
        l = re.sub(r"^\s*(///<?|//!|/\*\*|\*/|\*|//)\s?", "", l).strip()
        l = RX_TAGSTRIP.sub(" ", l).strip()
        if l and not l.startswith("@map"):
            out.append(l)
    return " ".join(out)


def exports_of(text):
    """Free functions and types declared at namespace level of a header, with the comment lines above them.
    The project uses Allman braces: a '{' often stands alone on the next line, so the line before it names the block."""
    out, stack, doc, prev = [], [], [], ""
    for raw in text.split("\n"):
        s = raw.strip()
        at_ns = all(k == "ns" for k in stack)
        if s.startswith("//") or s.startswith("/*") or s.startswith("*"):
            doc.append(raw)
            continue
        code = strip_comments(raw).strip()
        if not code:
            doc = [] if not s else doc
            continue
        if at_ns and not code.startswith("#"):
            m = RX_FUNC.match(code)
            mx = RX_EXTERN.match(code)
            if mx:
                out.append({"n": mx.group(1), "k": "var", "d": clean_doc(doc)})
            if m and m.group(1) not in KEYWORDS and not code.startswith(("using", "typedef", "return", "friend")) and "=" not in code.split("(")[0]:
                trail = raw.split("///<")[1] if "///<" in raw else ""
                out.append({"n": m.group(1), "k": "fn", "d": clean_doc(doc + ([trail] if trail else []))})
        for i, ch in enumerate(code):
            if ch == "{":
                head = code[:i].strip() or prev
                if re.search(r"\bnamespace\b|\bextern\s*\"C", head):
                    stack.append("ns")
                elif all(k == "ns" for k in stack) and RX_FDEF.match(head) and RX_FDEF.match(head).group(1) not in KEYWORDS \
                        and not re.match(r"^(?:template\s*<.*>\s*)?(?:class|struct|enum|union)\b", head) and "=" not in head.split("(")[0]:
                    # a function with its body in the header (inline or template) is an export too
                    out.append({"n": RX_FDEF.match(head).group(1), "k": "fn", "d": clean_doc(doc)})
                    stack.append("fn")
                else:
                    tm = re.match(r"^(?:template\s*<.*>\s*)?(?:class|struct|enum\s+class|enum|union)\s+(?:\w+\s+)?([A-Za-z_]\w*)", head)
                    if tm and all(k == "ns" for k in stack):
                        out.append({"n": tm.group(1), "k": "type", "d": clean_doc(doc)})
                    stack.append("type")
            elif ch == "}" and stack:
                stack.pop()
        prev = code if "{" not in code and "}" not in code else ""
        doc = []
    seen, uniq = set(), []
    for e in out:
        if e["n"] not in seen and e["n"] not in KEYWORDS:
            seen.add(e["n"])
            uniq.append(e)
    return uniq


def kind_of(e):
    if e["k"] in ("type", "var"):
        return "data"
    if LIFE.match(e["n"]):
        return "life"
    return "data" if DATA.match(e["n"]) else "call"


def first_doc(text):
    """The first sentence of the first comment block, when the file has no @map line."""
    block = []
    for l in text.split("\n")[:40]:
        s = l.strip()
        if s.startswith("//") or s.startswith("/*") or s.startswith("*"):
            block.append(l)
        elif block:
            break
    d = clean_doc(block)
    d = re.sub(r"^(@file\s+)?[\w./-]+\.(?:h|hh|hpp|hxx|c|cc|cpp|cxx)\s*[-:]\s*", "", d)
    d = re.sub(r"^layer \d:\s*", "", d, flags=re.I)
    return re.split(r"(?<=[.!?])\s", d, maxsplit=1)[0][:220] if d else ""


def resolve(inc, frm, all_files):
    """Find the project file of an #include: next to the file, then from the project root, then by a unique name."""
    base = pathlib.PurePosixPath(frm).parent
    for cand in (base / inc, pathlib.PurePosixPath(inc)):
        parts = []
        for p in cand.parts:
            if p == "..":
                parts = parts[:-1]
            elif p != ".":
                parts.append(p)
        c = "/".join(parts)
        if c in all_files:
            return c
    name = pathlib.PurePosixPath(inc).name
    hits = [f for f in all_files if f.endswith("/" + name) or f == name]
    return hits[0] if len(hits) == 1 else None


def main():
    global RX_AGENT, RX_TAGSTRIP
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="codemap.config.json")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    cfg  = load_config(a.config)
    root = cfg["src"]
    out  = pathlib.Path(a.out) if a.out else cfg["out"].with_suffix(".json")
    tag  = re.escape(cfg["agent_tag"])
    RX_AGENT    = re.compile(tag + r":([a-z][a-z0-9_]*)")
    RX_TAGSTRIP = re.compile(r"\s*" + tag + r":[a-z0-9_]+\s*[-:]?\s*")

    rels  = source_files(cfg)
    have  = set(rels)
    texts = {r: (root / r).read_text(encoding="utf-8", errors="replace") for r in rels}
    code  = {r: strip_comments(t) for r, t in texts.items()}

    # optional stages: start function name -> (feature id, stage), from a macro or call pattern in one file
    stages = {}
    st = cfg.get("stages")
    if st and st.get("file") in texts:
        for fid, stage, fn in re.findall(st["regex"], texts[st["file"]]):
            stages[fn] = (fid, stage)

    files = {}
    for r in rels:
        t = texts[r]
        head = t.split("\n")[:15]
        mp   = next((RX_MAP.search(l).group(1) for l in head if RX_MAP.search(l)), "")
        note = next((RX_MAP_NOTE.search(l).group(1) for l in t.split("\n")[:40] if RX_MAP_NOTE.search(l)), "")
        why  = next((RX_MAP_WHY.search(l).group(1) for l in t.split("\n")[:40] if RX_MAP_WHY.search(l)), "")
        tags = {}
        for ag in RX_AGENT.findall(t):
            tags[ag] = tags.get(ag, 0) + 1
        exps = []
        if is_header(r, cfg):
            for e in exports_of(t):
                exps.append({"n": e["n"], "k": kind_of(e), "d": e["d"]})
        incs = []
        for inc in RX_INCLUDE.findall(t):
            res = resolve(inc, r, have)
            if res and res != r and res not in incs:
                incs.append(res)
        own = own_header(r, have, cfg)
        files[r] = {"id": r, "dir": str(pathlib.PurePosixPath(r).parent) if "/" in r else "",
                    "lines": t.count("\n") + 1, "tags": tags, "sum": mp or first_doc(t), "tagged": bool(mp),
                    "note": note, "why": why, "impl": own, "out": exps, "inc": incs}
        for e in exps:
            if e["n"] in stages:
                files[r]["feature"], files[r]["stage"] = stages[e["n"]]

    # a .cpp without @map takes the summary of its own header
    for f in files.values():
        if f["impl"] and not f["tagged"]:
            f["sum"] = files[f["impl"]]["sum"]
            f.setdefault("stage", files[f["impl"]].get("stage"))

    # wires: provider header, export name ("*" = only the include), user file
    # a file sees the exports of every header that it includes directly or through other headers.
    # A use of a name wires the header that declares it. A direct include with no use gives one "*" wire.
    def closure(r):
        seen, todo = [], list(files[r]["inc"])
        while todo:
            h = todo.pop(0)
            if h in seen or h == r:
                continue
            seen.append(h)
            todo += files[h]["inc"]
        return seen

    def is_used(e, text):
        n = re.escape(e["n"])
        if e["k"] == "data":
            return re.search(r"\b" + n + r"\b", text)
        return re.search(r"\b" + n + r"\s*[\(<]", text) or re.search(r"&\s*(?:\w+::)*" + n + r"\b", text)

    life_home = {}
    for h, fh in files.items():
        for e in fh["out"]:
            if e["k"] == "life":
                life_home.setdefault(e["n"], []).append(h)
    life_home = {n: hs for n, hs in life_home.items() if len(hs) == 1}

    wires = []
    for r, f in files.items():
        hit = set()
        for h in closure(r):
            if not is_header(h, cfg) or h == f["impl"]:
                continue
            used = [e["n"] for e in files[h]["out"] if is_used(e, code[r])]
            if used:
                hit.add(h)
                wires += [[h, n, r] for n in used]
        # a start function (start function) that a file declares itself, without the header, still wires its one header
        for n in set(re.findall(r"\b((?:Install|Init|Shutdown|Register)[A-Z]\w*)\s*\(", code[r])):
            for h in life_home.get(n, []):
                if h not in hit and h != f["impl"] and h != r:
                    wires.append([h, n, r])
        for h in f["inc"]:
            if h != f["impl"] and h not in hit:
                wires.append([h, "*", r])

    try:
        rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip()
        br  = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip()
    except OSError:
        rev, br = "", ""

    data = {"title": cfg["title"], "root": cfg["root_name"], "roles": cfg["roles"], "light_roles": cfg["light_roles"],
            "agents": cfg["agents"], "agent_tag": cfg["agent_tag"],
            "rev": rev, "branch": br, "files": list(files.values()), "wires": wires, "folders": cfg["folders"],
            "untagged": sum(1 for f in files.values() if not f["tagged"] and not f["impl"])}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"codemap: {len(files)} files, {len(wires)} wires, {data['untagged']} files without @map -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
