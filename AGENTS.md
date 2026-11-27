# Instructions for AI agents

This file tells an AI agent how to set up, run and keep the code map current.
Read `README.md` for the full config table and the meaning of the page.

## Rules

1. Run every script with `python -I` (Python 3.8 or newer). Do not install packages. The scripts use only the standard library.
2. Do not edit `vendor/`. Do not edit `viewer.html` unless the user asks for a change to the page.
3. Judge a run from the script output and the exit code. Do not judge it from a screenshot.
4. Do not commit the output folder (`codemap_out/` by default). It is build output.

## Set up the map in a project

1. Copy `codemap.config.example.json` to the project root as `codemap.config.json`.
2. Set `"src"` to the source folder, relative to the config file.
3. List the top folders under `src`. Add one entry for each to `"folders"`, with a `title`, a `role` and a one-sentence `desc`.
4. Give each role a colour in `"roles"`. Put roles with a light colour (yellow, orange, cyan) in `"light_roles"`.
5. Add build, vendored and test folders to `"skip_dirs"`.
6. Run `python -I <tool folder>/render.py --config codemap.config.json`.
7. Make sure that the output says `codemap: N files, M wires, K files without @map`. N must not be 0.

If N is 0: `src` is wrong, or `headers` and `sources` do not match the file extensions of the project.

## Write the @map lines

1. Run `python -I <tool folder>/check_map_tags.py --config codemap.config.json`. It lists the files without a line.
2. For each file, read the file. Then add one line in its first 15 lines:
   `// @map: <one sentence>`.
3. Write the sentence for a reader who does not program. Use 8 to 20 words.
   Say what the file does for the user of the program. Do not name files, classes, functions or addresses.
4. Put only one `@map:` line in a file. A second line fails the check.
5. A source file that has a header of the same name does not need a line. It takes the summary of its header.
6. Run the check again. Exit code 0 means all files are done.

Good: `// @map: Saves the open level to disk and makes a backup copy first.`
Bad: `// @map: LevelSaver class, wraps WriteFile() and calls Backup().`

## Keep the map current

1. When you add a header, or a source file without a header, add its `@map:` line in the same change.
2. When a change makes a summary wrong, correct the line.
3. When you add a top folder, add it to `"folders"` in the config.
4. Run `check_map_tags.py` before you finish. It must give exit code 0.
5. Optional: add `check_map_tags.py` to the test suite or CI of the project, so a missing line fails the build.

## Agent tags

If the project tags comments by author, the tag is `<agent_tag>:<name>`, for example `agent:claude`.
Use the tag name that the project gives you. Add a new name to `"agents"` in the config.

## Check the output

- `render.py` exit code 0, and the line `render: <path> (<size> KB)`.
- The page is one file, about 2 MB or more. It needs no other files.
- To check the page in a browser tool: open the file, wait 2 seconds, and read `document.getElementById("crumb").innerText`.
  It shows the root name and the counts of folders and files. The console must show no errors.
