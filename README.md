# Code map viewer

A code map is one HTML page that shows a C or C++ project as a node graph, in the style of the Blender node editor.
It shows one node for each file and one frame for each folder. Wires show which file uses which.
Each file carries a one-line summary in plain English, so a reader who does not read C++ can follow the code.

![The code map of the example project at the Details level](docs/screenshot.png)

- One Python 3 install is the only requirement. No pip packages, no compiler, no web access.
- The output is one self-contained `.html` file. Open it in any browser, or send it to a person.
- It runs on Windows, Linux and macOS.

AI agents: read [AGENTS.md](AGENTS.md). It tells you how to set up the map, run it and keep the summary lines current.

## Quick start

1. Copy this folder into your project, for example to `tools/codemap/`. Or keep it in a separate folder.
2. Copy `codemap.config.example.json` to the root of your project as `codemap.config.json`.
3. Set `"src"` to your source folder. Set `"title"`.
4. Run:

   ```
   python -I tools/codemap/render.py --config codemap.config.json
   ```

5. Open the file that the script prints, by default `codemap_out/codemap.html`.

The folder `example/` holds a small project. To try the map on it:

```
cd example
python -I ../render.py
```

## The @map line

Each header, and each source file that has no header of the same name, gets one summary line in its first 15 lines:

```cpp
// @map: Keeps the list of settings that the Preferences window shows, and saves their values.
```

Rules for the summary:

1. Write one sentence of 8 to 20 words in plain English.
2. Write for a reader who does not program. Say what the file does, not how it does it.
3. Do not use file names, class names, function names or addresses.

Two optional lines give more detail in the sidebar (in the first 40 lines):

```cpp
// @map-note: The windows run on the main thread, so the theme paints them.
// @map-why: No crypto library here, because this code runs before the libraries load.
```

A file without a `@map:` line still shows. Its summary is the first sentence of its first comment block.

To find the files without a line:

```
python -I check_map_tags.py --config codemap.config.json
```

The exit code is 0 when all files have a line, and 1 when files miss it. Use it as a CI check or a test.

## Agent tags (optional)

The map can show which AI agent or person wrote the comments of a file.
Put a tag `<agent_tag>:<name>` in the comments, for example `// agent:claude Reads the config.`
The sidebar then shows the share of each name. The config key `"agents"` gives each name a logo, a label and a colour.

## Config

All keys are optional except `"src"`. Paths are relative to the folder of the config file.

| Key | Default | Meaning |
|---|---|---|
| `title` | `"Code Map"` | The page title |
| `src` | `"."` | The source folder that the map shows |
| `out` | `"codemap_out/codemap.html"` | The HTML file to write. The JSON data goes next to it. |
| `root_name` | name of `src` | The label of the root folder |
| `headers` | `.h .hpp .hh .hxx` | File extensions of headers |
| `sources` | `.cpp .cc .cxx .c` | File extensions of source files |
| `skip_dirs` | `build out bin external third_party vendor tests .git codemap_out` | Folder names to leave out, at any depth |
| `skip_files` | `[]` | File names, or paths relative to `src`, to leave out |
| `head_lines` | `15` | The `@map:` line must be in this many first lines |
| `max_words` | `25` | The check fails a summary with more words |
| `folders` | `{}` | For each top folder (key `""` is the root): `title`, `role`, `desc` |
| `roles` | `{}` | Role name to colour, for example `{"core": "#ffcc00"}`. A role without a colour is grey. |
| `light_roles` | `[]` | Roles with a light colour. Their node headers get dark text. |
| `agent_tag` | `"agent"` | The prefix of agent tags |
| `agents` | `{}` | Tag name to `{logo: "claude"\|"agy"\|"", name, model, col}` |
| `stages` | none | Optional `{file, regex}`. The regex has 3 groups: feature id, stage, start function. The sidebar then shows the stage of each start function. |

A sub-folder takes the colour of its top folder. Its description comes from the `@map` line of its main file
(the file with the same name as the folder), or of its first tagged file.

## Read the map

The top bar has three detail levels.

| Level | What it shows |
|---|---|
| Folders | One node for each folder, in a frame for each top folder. One wire joins two top folders. The number on a wire is the count of links. |
| Files | The files of the open folder in dependency columns, and the neighbour folders (click a chevron to expand). |
| Details | The same files, with every export and every use on its own row. |

- Click a node or a frame title. The sidebar shows the summary, the exports, the uses and the agents.
- Double-click a folder to open it.
- Type a file name in the search field to open its folder.

Wire colours:

| Colour | Kind |
|---|---|
| Red | Start or stop: `Install*`, `Init*`, `Shutdown*`, `Register<Name>`, `Start*`, `Stop*` |
| Teal | Call: a function that does work |
| Purple | Data: a type, or a function that gives or stores values (`Get*`, `Set*`, `Load*`, `Is*` ...) |
| Grey | Include: the file is included, but no single export was found in use |

## What extract.py finds, and its limits

The script reads the text of the files. It does not compile them.

1. It finds the folders and files, the line count, the agent tags and the `@map` lines.
2. It resolves each `#include "..."` to a file of the project: next to the file, then from `src`, then by a unique file name.
3. It finds the exports of each header: free functions (also the ones with a body in the header), types and `extern` variables at namespace level, with the comment lines above them.
4. It marks a use when a file has the name of an export in its code, and the file includes the header directly or through other headers. Comments and strings do not count.

Limits:

- A call through a function pointer, a callback or a virtual function does not make a wire.
- Class members are not exports. A use of a class shows as a use of the type.
- Two exports with the same name in different headers can give a false wire.
- `#include <...>` lines are system includes and do not make wires.
- Large maps (more than about 1000 files) take some seconds to lay out in the browser.

## Files

| File | Job |
|---|---|
| `render.py` | Runs `extract.py`, then fills `viewer.html` and writes the page |
| `extract.py` | Reads the sources and writes the JSON data |
| `check_map_tags.py` | The check for `@map:` lines |
| `codemap_files.py` | Reads the config, and gives the one list of files that the map shows |
| `viewer.html` | The page template: layout with ELK.js, nodes, sidebar |
| `codemap.config.example.json` | A config to copy |
| `example/` | A small project to try the map on |
| `vendor/` | ELK.js 0.9.3, the Inter font, two agent logos |

## Licences

The code of this repository is under the MIT licence (`LICENSE`).
`vendor/elk.bundled.js` is ELK.js 0.9.3 under the Eclipse Public License 2.0 (`vendor/ELK_LICENSE.md`).
`vendor/Inter.woff2` is the Inter font under the SIL Open Font License 1.1 (`vendor/INTER_LICENSE.txt`).
The Claude and Antigravity logos belong to their owners. They only mark agent tags. Replace them if you do not use those agents.
