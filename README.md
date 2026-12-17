# arena-composer

[![Artefacts CI: showcase](https://app.artefacts.com/api/artefacts/arena-composer/badges/showcase.png)](https://app.artefacts.com/artefacts/arena-composer)
[![Artefacts CI: parity](https://app.artefacts.com/api/artefacts/arena-composer/badges/parity.png)](https://app.artefacts.com/artefacts/arena-composer)
[![Guide](https://img.shields.io/badge/guide-online-5b4ca9)](https://art-e-fact.github.io/arena-composer/)
[![PyPI](https://img.shields.io/pypi/v/arena-composer?color=5b4ca9)](https://pypi.org/project/arena-composer/)


#### A visual editor, headless renderer and MCP server for authoring [IsaacLab-Arena YAML environment specs.](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/environment/environment_definition.html)

A spec is a YAML description of a scene and a task: the robot, the background and the objects, how
the objects relate to each other, and what the robot has to do. Arena's solver turns the relations
into positions, a layout, and arena-composer shows you that layout in seconds, without starting
Isaac Sim.

> [!WARNING]
> Under heavy development. Expect the commands, the visual editor and the MCP tools to change
> between releases, and things to break.

> [!TIP]
> To start developing with IsaacLab-Arena quickly, we recommend making your project from the
> [artefacts-arena-template](https://github.com/art-e-fact/artefacts-arena-template). One
> `source setup.sh` installs Arena, Isaac Lab and arena-composer, and the project comes with the MCP
> server and skills wired into Claude Code, VS Code and Cursor, specs to start from, and
> Experiments that evaluate a policy on them.

<table>
  <tr>
    <!-- assets.png -->
    <td width="50%"><a href="https://github.com/user-attachments/assets/33e51349-87b4-4560-90e6-fc65695e0f6f"><img src="https://github.com/user-attachments/assets/33e51349-87b4-4560-90e6-fc65695e0f6f" alt="The visual editor with the asset browser searched"></a></td>
    <!-- graph.png -->
    <td width="50%"><a href="https://github.com/user-attachments/assets/1e155fc1-fa29-487d-a94d-c0e8f498b9aa"><img src="https://github.com/user-attachments/assets/1e155fc1-fa29-487d-a94d-c0e8f498b9aa" alt="The visual editor with the spatial graph and a relation drawn over the layout"></a></td>
  </tr>
  <tr>
    <td>Search Arena's assets and NVIDIA's SimReady props, and drag one onto the layout. Every entry of the spec is a card in the panel.</td>
    <td>The spatial graph: a node per object, an edge per relation. A click opens its card, and the view draws the relation's shape over the layout.</td>
  </tr>
</table>

<!-- arena-composer.mp4 -->
https://github.com/user-attachments/assets/e12f425a-10ce-4ce5-8244-f8821096652d

## Contents

- [Highlights](#highlights)
- [Commands](#commands)
- [The guide](#the-guide)
- [Compared with Arena's Agentic Environment Generation](#compared-with-arenas-agentic-environment-generation)
- [Install](#install)
    - [Which Arena it runs on](#which-arena-it-runs-on)
- [Developing](#developing)
- [License](#license)

## Highlights

- **Kit-less scene renderer.** Arena's solved layouts, drawn live and headless without Isaac Sim;
  no GPU required.
- **CAD-style visual editor for humans.** Drag assets in, set the relations between them, and watch
  Arena's solver place them.
- **MCP tools for agents.** Search assets, edit the spec, and check the solved layout by its
  numbers or in pictures.

## Commands

- `arena-view <spec>.yaml` opens the visual editor, a window with the layout Arena solves for the
  spec in 3D, beside a form that edits the spec.
- `arena-mcp` is an [MCP](https://modelcontextprotocol.io) server: it gives an AI coding agent tools
  that search assets, add and remove objects, and describe and render the solved layout.
- `arena-render <spec>.yaml...` draws the solved layout headless, a PNG per `--view`: `default`
  (perspective), or orthographic `top`, `front` and `side`. It needs no display, and a machine
  with no GPU draws through Mesa's lavapipe.
- `arena-resolve-layout <spec>.yaml` prints the solved layout as JSON or text.
- `arena-composer new environments/tasks/<name>.yaml` starts a spec: a task, and the scene it
  includes, holding a pick-and-place that validates, solves and builds.

A project that registers its own assets or kinds installs its package as an Arena plugin, and
every command finds them
([Your project's assets and kinds](guide/assets.md#your-projects-assets-and-kinds)).

## The guide

The YAML is the source of truth: the visual editor, your agent's MCP tools and your text editor all
change the same files, and the view follows whichever one did. Edits from the editor and the tools
are checked before they are written, Arena's own solver places the objects, and a lightweight Rust
renderer draws them, so Isaac Sim never loads.

The [guide](https://art-e-fact.github.io/arena-composer/) covers each part on a page of its own:

- [Get started](guide/get-started.md): a first spec, from a new file to a checked layout.
- [How it works](guide/how-it-works.md): the whole picture on one page.
- [Specs](guide/specs.md): what a spec holds.
- [Assets](guide/assets.md): what a spec can name, and where it comes from.
- [Layouts and checks](guide/layouts.md): the layouts a spec gives, and what is checked in each.
- [Errors](guide/errors.md): what happens when a spec is wrong.
- [The visual editor](guide/editor.md): the window, the cards, the asset browser and the graph.
- [Working with an agent](guide/agents.md): the MCP server, the skill and its tools.
- [Commands](guide/commands.md): `arena-render`, `arena-resolve-layout` and `arena-composer`.

## Compared with Arena's Agentic Environment Generation

Arena's [Agentic Environment Generation](https://github.com/isaac-sim/IsaacLab-Arena/tree/main/isaaclab_arena/agentic_environment_generation)
works on the same specs, and a spec it generates opens here like any other. Arena now calls that
pipeline legacy, and has removed its page from the docs.

<table>
  <tr><th></th><th>Agentic Environment Generation</th><th>arena-composer</th></tr>
  <tr><th>Starts from</th><td>a natural-language prompt</td><td>a spec you have, or the one <code>arena-composer new</code> writes</td></tr>
  <tr><th>3D view</th>
    <td>a sim preview in Isaac Sim: builds the environment and records a zero-action rollout</td>
    <td>a lightweight Rust renderer, live as the spec changes, and headless PNG renders; no physics</td></tr>
  <tr><th>Spatial graph</th><td>objects as nodes, relations as edges</td>
    <td>the same, with each object's picture on its node</td></tr>
  <tr><th>Placement</th><td colspan="2" align="center">Arena's relation solver</td></tr>
  <tr><th>Assets</th><td colspan="2" align="center">Arena's registry, plus NVIDIA's SimReady props</td></tr>
  <tr><th>Editing</th><td>the YAML as text, validated as you type</td>
    <td>the visual editor (a form, and drag-and-drop from an asset browser) and MCP tools</td></tr>
  <tr><th>LLM</th><td>calls one itself, with an NVIDIA or OpenAI API key</td>
    <td>none; MCP tools for the agent you use</td></tr>
  <tr><th>The model sees</th><td>the catalogs and validation errors</td>
    <td>also where the solver put things, and renders</td></tr>
  <tr><th>An invalid spec</th><td>retried, then handed back with its errors</td>
    <td>an edit that would make one is refused; the files stay as they were</td></tr>
  <tr><th>Tasks and relations</th><td>a list Arena picks: three tasks, six relations</td><td>every registered one</td></tr>
</table>

## Install

A project made from the [template](https://github.com/art-e-fact/artefacts-arena-template) needs
none of this: its `source setup.sh` installs a pinned release and runs `init`. The steps below add
arena-composer to an Arena install of your own.

Install it from [PyPI](https://pypi.org/project/arena-composer/) into the virtual environment
[Arena is installed](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/quickstart/installation.html)
in. `isaaclab_arena` is not on PyPI, so the package goes where Arena already is. It needs Linux on
x86_64, and Python 3.12 or newer.

```bash
uv pip install --python <Arena's venv>/bin/python arena-composer
```

Then set your project up for your agent. `init` writes the files that point Claude Code, VS Code
and Cursor at the MCP server, and links the `author-arena-spec` skill, the procedure an agent
follows to write a spec with the MCP tools ([Set up](guide/agents.md#set-up)):

```bash
<Arena's venv>/bin/arena-composer init <project>
```

### Which Arena it runs on

Each release is synced with one commit of IsaacLab-Arena's `main`, and runs on the Arena release
its row names, if any. One Arena version number spans many commits, on `main` and on its release
branches alike, so arena-composer checks only the version, as each `arena-*` command starts:
install a release into an Arena venv at a commit its row names.

| arena-composer | IsaacLab-Arena `main` | IsaacLab-Arena release |
| --- | --- | --- |
| 0.9.0 | [443e9508c7](https://github.com/isaac-sim/IsaacLab-Arena/commit/443e9508c7) (2026-12-16), on Isaac Lab 3.1 | [release/0.4.0](https://github.com/isaac-sim/IsaacLab-Arena/tree/release/0.4.0) at [0170057531](https://github.com/isaac-sim/IsaacLab-Arena/commit/0170057531) (2026-12-11) |
| 0.8.0 | [0e4283bce6](https://github.com/isaac-sim/IsaacLab-Arena/commit/0e4283bce6) (2026-11-29), on Isaac Lab 3.0 | [release/0.4.0](https://github.com/isaac-sim/IsaacLab-Arena/tree/release/0.4.0) at [6372cd6e4a](https://github.com/isaac-sim/IsaacLab-Arena/commit/6372cd6e4a) (2026-11-29) |
| 0.7.0 | [1a73ce1d00](https://github.com/isaac-sim/IsaacLab-Arena/commit/1a73ce1d00) (2026-11-03), on Isaac Lab 3.0 | none |
| 0.6.0 | [f8c3e789b2](https://github.com/isaac-sim/IsaacLab-Arena/commit/f8c3e789b2) (2026-10-27), on Isaac Lab 3.0 | none |

Release 0.5.0 is synced with [dc77564](https://github.com/isaac-sim/IsaacLab-Arena/commit/dc77564362)
(2026-10-20). arena-composer's `main` is synced with 0.9.0's commits. On release/0.4.0, a collider
authored as a proxy or a guide has no box to place by, so `get_prim_tree` leaves it out; Arena's
`main` places by it.

## Developing

See [AGENTS.md](AGENTS.md) and [docs/](docs/).

<!-- showcase.png -->
<a href="https://github.com/user-attachments/assets/a82d5e72-f245-4f24-9e4c-f698a74dd346"><img src="https://github.com/user-attachments/assets/a82d5e72-f245-4f24-9e4c-f698a74dd346" alt="Six showcase environments, drawn by arena-render: an AgiBot, a Galbot and a DROID in Lightwheel kitchens, a KUKA arm over a bench of hand tools, a DROID in a Replicator kitchen, and a GR1's kitchen from above"></a>

The picture above shows six of the twenty or so environments in the
[showcase](docs/development.md#the-showcase). After a change to how scenes are drawn, we run the
showcase on [Artefacts](https://app.artefacts.com/artefacts/arena-composer), our platform for
testing robots. It draws each environment from four views, fails a test for one that does not build
or draw, and puts every picture on the run's page, so we can check by eye that the rest still look
right. A second job, the [Isaac Sim comparison](docs/development.md#the-isaac-sim-comparison), draws
a handful of specs from the same cameras in Isaac Sim and in arena-composer, and shows the two
pictures side by side. The badges at the top of this page show how the latest runs went.

## License

Licensed under either of

- Apache License, Version 2.0 ([LICENSE-APACHE](LICENSE-APACHE))
- MIT license ([LICENSE-MIT](LICENSE-MIT))

at your option.

Unless you explicitly state otherwise, any contribution intentionally submitted for
inclusion in this work by you, as defined in the Apache-2.0 license, shall be dual
licensed as above, without any additional terms or conditions.
