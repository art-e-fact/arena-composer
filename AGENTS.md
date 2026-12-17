# arena_composer

A live editor, headless renderer and MCP server for IsaacLab-Arena environment specs. A mixed
maturin project: **Python owns everything that needs OpenUSD** — Arena's registries, its placement
solver, reading the assets — and **Rust owns Bevy** and opens no USD. They meet in one MessagePack
payload, and both ends change together.

[README.md](README.md) and the [guide](guide/) are the user-facing side: what the commands do, how
to install a release, and how to use the editor and the agent tools. This file is the map for
working on the repo itself.

## Commands

```bash
uv pip install --python <Arena's venv>/bin/python -e .   # once; builds the extension (minutes)
cargo test
pytest
```

Run these from this repo with Arena's venv active. The `arena-*` commands run from an Arena project,
which owns the specs.
Python edits take effect at once; a Rust edit takes effect when that install runs again.

To change the Rust side without paying for Arena on every run, pack a payload once and run the dev
`arena-viewer` on it, in its window or headless. That loop, the screenshot variables, the opt-in
tests, the wheel and releasing are in [docs/development.md](docs/development.md).

A change to what the window looks like retakes the screenshots the README and the guide show:
`docs/screenshots/shoot.sh`, and the
[readme-screenshots](.claude/skills/readme-screenshots/SKILL.md) skill for changing what they show.
One to how it is used re-records its video: `docs/video/record.sh`, and the
[readme-video](.claude/skills/readme-video/SKILL.md) skill. One to how a scene is drawn redraws its
picture of the showcase: `python showcase/collage.py`. Each of the three only writes its files:
[docs/publish.sh](docs/publish.sh) then uploads them to the pull request, and points the README and
the guide at them.

## Where things are

### Python, under `python/arena_composer/`

| Path | What it is |
| --- | --- |
| [resolve_layout.py](python/arena_composer/resolve_layout.py) | a spec → the solved layout, without a SimulationApp; `arena-resolve-layout` |
| [payload.py](python/arena_composer/payload.py) | the layout and its geometry → MessagePack; the contract with Rust |
| [usd/](python/arena_composer/usd/) | reading asset geometry and materials into Arena's frame; has its own [AGENTS.md](python/arena_composer/usd/AGENTS.md) |
| [usd_assets.py](python/arena_composer/usd_assets.py) | mirroring remote USDs into the local asset cache |
| [catalog.py](python/arena_composer/catalog.py) | what a spec can name: assets, and relation and task kinds inferred from Arena's registries |
| [simready.py](python/arena_composer/simready.py) | the SimReady prop index and its pictures |
| [spec_edit.py](python/arena_composer/spec_edit.py) | the only writer of spec edits: routes each edit to the file that owns the key |
| [view.py](python/arena_composer/view.py) | `arena-view`: watches the spec, re-solves, serves the panel's requests |
| [viewer_process.py](python/arena_composer/viewer_process.py), [render_process.py](python/arena_composer/render_process.py) | the child processes Bevy runs in |
| [render.py](python/arena_composer/render.py) | `arena-render`: specs → PNGs, headless; and the one-shot render `render_views` shares |
| [mcp_server.py](python/arena_composer/mcp_server.py) | `arena-mcp` |
| [cli.py](python/arena_composer/cli.py) | `arena-composer init`: the MCP launcher, client configs and skill links; `arena-composer new`; the `--seed` and `--asset-cache` the spec commands share; the `arena-*` commands' entry points, which check Arena's version before importing it |
| [skills/](python/arena_composer/skills/) | Agent Skills the wheel ships and `init` links into a project; `new` copies `author-arena-spec`'s templates |
| [_core.pyi](python/arena_composer/_core.pyi) | typed signatures for the compiled extension |

### Rust, under `src/`

| Path | What it is |
| --- | --- |
| [lib.rs](src/lib.rs) | crate root; the architecture in one paragraph |
| [scene.rs](src/scene.rs) | the payload's layout half, and the Z-up → Y-up convention |
| [spec.rs](src/spec.rs) | the payload's editor half — spec and vocabulary — and `Request`, what the panel sends back |
| [wire.rs](src/wire.rs) | length-prefixed framing on the pipe, both directions; fills in the geometry a layout names by id |
| [layout.rs](src/layout.rs) | putting a layout in a world and framing it; shared by the window and the renderer |
| [spawn.rs](src/spawn.rs) | payload geometry → meshes and materials, built once per geometry and kept by its id |
| [viewer.rs](src/viewer.rs) | the windowed app: applies incoming messages, draws the page the panel's header is on (`turn_page`) and the status line (`hud_line`) |
| [editor/](src/editor/) | the panel: a card per spec entry, the dock with the asset browser and the spatial graph, drag-and-drop, picking, the hover highlight and a right-click menu in the view, the relations drawn over the layout |
| [render.rs](src/render.rs) | headless renders, a PNG per view |
| [tour.rs](src/tour.rs), [record.rs](src/record.rs) | the README's video: a storyboard played with a pointer of its own, and recorded |
| [python.rs](src/python.rs) | the PyO3 wrapper, behind the `python` feature |
| [main.rs](src/main.rs) | the dev `arena-viewer`: a packed payload off disk, in the window or, given `VIEW=PNG` pairs, headless |
| [web.rs](src/web.rs) | the window in a browser, on wasm32, over the payloads the page hands it. [web/](web/)'s page fetches one and only logs the panel's requests, so it is read-only; a page with a server behind it carries both |

[tests/](tests/) is Python only. Rust tests are inline `#[cfg(test)]` modules beside the code.
[showcase/](showcase/) is a gallery of renders for a person to look over, outside `pytest`'s run:
see [docs/development.md](docs/development.md#the-showcase). [parity/](parity/) compares the composer's
renders with Isaac Sim's, the one place here that starts Isaac Sim, in a process of its own: see
[docs/development.md](docs/development.md#the-isaac-sim-comparison).

## Docs

Two kinds, each for its own reader and in its own style. How a page of either is written, linked,
checked and kept true is the writing guide, [docs/AGENTS.md](docs/AGENTS.md), which Claude Code
loads with any page in `docs/` or `guide/`. `pytest` fails a link in any Markdown file here that
leads to nothing, an anchor with no heading behind it, and a link to a line number.

**The guide** is for people using the commands, the panel and the MCP tools: the README, the pages
in [guide/](guide/) and the changelog, which make up the site. Write it to the reader: what to type
or click and what comes back, the idea before the detail, and never a private name or how the code
does it. Its nav in [zensical.toml](zensical.toml) lists every page, and so does the README. `pytest`
fails a page in `guide/` left off either, or one that names a private symbol.

**The internals** are for whoever changes the code, agents included: the pages below and the nested
AGENTS.md. Rules, the reasons for them and pointers into the code, as dense as they need to be. They
are read on GitHub, not on the site.

- [docs/architecture.md](docs/architecture.md) — the split, the payload, the processes, the pipe, why geometry is sent once, and why an edit is answered twice
- [docs/editor.md](docs/editor.md) — the panel; read before touching the camera gate, framing, backdrop, the relation marks or drag-and-drop
- [docs/assets.md](docs/assets.md) — SimReady props, the index, pictures, reindexing
- [docs/mcp.md](docs/mcp.md) — rules for the MCP server, and `arena-composer init`
- [docs/errors.md](docs/errors.md) — how a wrong spec is found, how an edit on one is judged, where
  the lines come out; read before adding a check
- [docs/development.md](docs/development.md) — setup, iterating on a packed payload, tests, the guide's site, the wheel, releasing
- [python/arena_composer/usd/AGENTS.md](python/arena_composer/usd/AGENTS.md) — how assets are read, and what does not render yet

## Rules

The rules a change most often breaks. Each says what it is, why, and what catches a change that
breaks it, where anything does.

- **No USD under `src/`.** Python bakes geometry into Arena's frame — Z-up, metres, transforms in
  the vertex positions — so USD's conventions are reconciled once, in Python, and Rust holds only
  the turn from Arena's Z-up to Bevy's Y-up
  ([docs/architecture.md](docs/architecture.md#the-payload)). No test catches a USD reader added to
  Rust: [Cargo.toml](Cargo.toml) names no USD crate, so keep it that way.
- **stdout is a protocol, in two places.** The viewer child's stdout carries framed requests up to
  Python: Bevy logs to stderr, and one `println!` desynchronises the reader. No test catches one.
  `arena-mcp`'s stdout is the MCP stream: tools work inside `_quiet()`, because Arena and the solver
  `print`. [tests/test_mcp_server.py](tests/test_mcp_server.py) fails when a line printed during a
  resolve, `check_spec` or `list_kinds` reaches stdout, so a new tool is covered once it has such a
  test.
- **Nothing imports Isaac Sim.** Importing `isaacsim` runs Kit's EULA check, which asks on stdout
  and exits where there is no terminal to answer, and nothing here accepts the EULA for the user.
  Arena's registries, its solver and `pxr` need none of it. [tests/conftest.py](tests/conftest.py)
  fails the run when something imports it. The one exception is
  [parity/isaac_capture.py](parity/isaac_capture.py), which renders Isaac Sim's side of the
  comparison: `compare.py` runs it in a process of its own, and the person running it accepts the EULA.
- **Rust never writes YAML.** [spec_edit.py](python/arena_composer/spec_edit.py) is the only writer
  of edits: it knows which file of a spec a value belongs in, keeps comments, and validates by
  reading the text back with PyYAML, the YAML 1.1 reader Arena uses, where a bare `on` is `true`. A
  second writer would have to do all three. The one other place that writes a spec is
  `arena-composer new` in [cli.py](python/arena_composer/cli.py), which copies the skill's templates
  and quotes the two values it fills in. No test catches a new writer.
- **MCP tools are documented in their docstrings and `INSTRUCTIONS`, nowhere else.** That is what
  the client shows the model, and a second copy goes stale. The
  [author-arena-spec](python/arena_composer/skills/author-arena-spec/SKILL.md) skill is procedure:
  it names tools and result fields but defines none, and a test fails when it leaves a tool out.
  The guide's table of tools is drawn from each docstring's first paragraph, so a person reads that
  paragraph too. Nothing checks that a page defines no tool.
- **A window you drive never opens on the desktop.** A screenshot, a tour or a recording of the
  viewer runs on an X server of its own that draws in memory, Xvfb, with lavapipe: see
  [docs/development.md](docs/development.md#iterating-on-the-rust-side). The desktop's `DISPLAY`, or
  Xephyr, whose screen is itself a window there, puts it in front of whoever is at the machine.
  Nothing stops a command that does: `docs/screenshots/shoot.sh` and `docs/video/record.sh` start
  an Xvfb of their own, and anything else has to as well.
- **Bevy's default features stay off.** Its audio and gamepad support link libasound and libudev,
  which a manylinux wheel may not. Name each feature you need in [Cargo.toml](Cargo.toml), and
  check what the wheel links after adding one
  ([docs/development.md](docs/development.md#the-wheel)).
- **The `python` feature is off by default**, so plain `cargo check`/`clippy`/`test` never compile
  `src/python.rs`: pass `--features python`. `extension-module` is for building the extension
  alone, as maturin and `docs/video/record.sh` do. It unlinks libpython and breaks `cargo run` and
  `cargo test`.
- **CI has no Arena.** A test file that imports it goes in `collect_ignore` in
  [tests/conftest.py](tests/conftest.py), or CI fails.
- **A change people using the package can see goes in [CHANGELOG.md](CHANGELOG.md)**, in the same
  pull request: a line under `## [Unreleased]`, in `Added`, `Changed`, `Fixed` or `Removed`, saying
  what changed for someone running the commands, the panel or the MCP tools, not what changed in
  the code. CI fails a pull request that changes `src/`, `python/`, `Cargo.toml` or
  `pyproject.toml` without one. It skips `.md` files, so it does not ask for a line when the shipped
  skill changes: add one under `Changed` anyway, since the skill reaches users' agents. Where
  nothing they can see changed — a refactor, a test — label
  the pull request `no changelog` instead (`gh pr edit <n> --add-label "no changelog"`). A released
  version's section is never edited. A change that earns a line also updates the guide page that
  shows what changed.
