# Architecture

How arena-composer is put together. What it does, and the path from an edit to a picture, are in
the guide's [How it works](../guide/how-it-works.md).

One package, two languages. Python owns everything that needs [OpenUSD](https://openusd.org), the
format Arena's assets are in: Arena's registries, its placement solver, and reading the assets'
geometry and materials. Rust owns [Bevy](https://bevy.org), the game engine that draws them, and
opens no USD. They meet in one [MessagePack](https://msgpack.org) payload. Python places the objects
([resolve_layout.py](../python/arena_composer/resolve_layout.py)), reads their geometry and packs it
([usd/](../python/arena_composer/usd/), [payload.py](../python/arena_composer/payload.py)); Rust
unpacks it ([scene.rs](../src/scene.rs), [spec.rs](../src/spec.rs)) and draws it, in a window to
edit in ([viewer.rs](../src/viewer.rs), [editor/](../src/editor/)) or as PNGs
([render.rs](../src/render.rs)).

The dev binary `arena-viewer` reads the same payload from a file, and draws it in the window or
headless. That is how the Rust side is changed without running Arena
([development.md](development.md#iterating-on-the-rust-side)).

## The payload

Why MessagePack, how the arrays travel and how the payload splits into a layout half and an editor
half is in the docstring of [payload.py](../python/arena_composer/payload.py). The Rust ends are
[scene.rs](../src/scene.rs) (what is drawn) and [spec.rs](../src/spec.rs) (what the panel edits). On
a payload with megabytes of geometry, JSON spent ~760 ms formatting it as decimal text, against ~2
ms for `bin` blobs.

- **Arena's frame.** Geometry arrives Z-up, in metres, with every transform inside an asset baked
  into its vertex positions ([scene.rs](../src/scene.rs), module docs). Each asset's solved pose and
  scale come beside it, and the viewer applies them (`scene::Asset::transform`). So the Rust side
  holds no USD up-axis, no unit scale, no xform-op order and no matrix convention: USD composes
  row-vector transforms and glam column-vector ones, and that is reconciled once, in Python. Its one
  convention is the turn from Arena's Z-up to Bevy's Y-up, made once at the scene's root
  (`scene::arena_to_bevy`). What baking costs — a repeated mesh emitted twice, nothing movable at
  runtime — is in [usd/extract.py](../python/arena_composer/usd/extract.py). How assets are read is
  [usd/AGENTS.md](../python/arena_composer/usd/AGENTS.md).
- **An absent key means no change.** Everything around the arrays is an ordinary map: unknown keys
  are ignored, absent ones default. On a message, six fields absent each mean "keep what you have":
  `assets` (the layout), `remote`, `indexing`, `errors`, `solving` and `problems`
  ([scene.rs](../src/scene.rs) `Scene`). The rest of the layout half is sent with `assets` and read
  only with it: `layouts`, every layout the solve drew with `assets` the first, the `seed` they were
  drawn from, `geometries`, `lighting`, `viewer` and `env_name`. Every message carries the whole
  editor half — spec, file owners and vocabulary — so `editor::Form::take` never has to put one
  together from parts.
- **The JSON dump stays the readable artifact.** `arena-resolve-layout` writes the resolver's full
  dump as JSON, for a person or an agent to read. The payload's layout half takes from it only the
  fields a renderer needs, and adds what the dump has no field for: the geometry, and the editor
  half.

## Processes

```mermaid
flowchart LR
    accTitle: The processes, and what each pipe carries
    accDescr: arena-view starts the viewer child and sends it scenes down its stdin, and the viewer sends the panel's edits back up its stdout. arena-render, and arena-mcp when an agent calls render_views, start a render child for each render, which takes one scene on its stdin, writes the PNGs and exits.

    view["<b>arena-view</b><br>Python<br><code>view.py</code>"]
    viewer["<b>viewer child</b><br>Bevy, the window<br><code>viewer.rs</code>"]
    view -- "stdin: scenes" --> viewer
    viewer -- "stdout: edits" --> view

    render["<b>arena-render</b><br>Python<br><code>render.py</code>"]
    mcp["<b>arena-mcp</b><br>Python, an agent's tools<br><code>mcp_server.py</code>"]
    child["<b>render child</b><br>Bevy, no window:<br>writes PNGs, exits<br><code>render.rs</code>"]
    render -- "stdin: one scene" --> child
    mcp -- "stdin: one scene" --> child
```

| Process | Where | Why a process of its own |
| --- | --- | --- |
| `arena-view` parent | [view.py](../python/arena_composer/view.py) | asyncio, holds Arena between resolves; one task per concern |
| viewer child | [viewer_process.py](../python/arena_composer/viewer_process.py) → [viewer.rs](../src/viewer.rs) | Bevy's event loop takes the main thread and does not return it |
| render child | [render_process.py](../python/arena_composer/render_process.py) → [render.rs](../src/render.rs) | one Bevy app per process; exits when the PNGs are written |
| `arena-mcp` | [mcp_server.py](../python/arena_composer/mcp_server.py) | stdio MCP server; see [mcp.md](mcp.md) |

The module docstrings above give the reasoning. The parent polls the spec and the files its
`external_yaml` includes, re-resolves on change, and sends the result down the child's stdin; the
viewer swaps the layout without closing the window or moving the camera. A change that will not
build is answered as an edit from the panel that will not solve: the layout stays, and the reason
comes with the spec (`view._reload_on_change`, `payload.encode_spec`;
[errors.md](errors.md#where-a-problem-comes-out)).

### Headless renders

[render.py](../python/arena_composer/render.py) draws a packed scene from named views — `default`
(perspective, framed like the window) and orthographic `top`, `front`, `side` — with no window and
no display server. `arena-render` is its command, and `render_views` its MCP tool; each names the
file every view goes to. [render.rs](../src/render.rs) runs Bevy with `synchronous_pipeline_compilation`,
without which the first frames come back empty.

An asset Bevy cannot load does not stop it drawing: it writes the picture around the gap, so a
failed load looks like a good frame with an object missing. `render.render` therefore treats any
`ERROR` line on the child's stderr as a failed render and raises.

## The pipe

Both directions carry one MessagePack message behind its length in four big-endian bytes, because a
pipe has no message boundaries ([wire.rs](../src/wire.rs), `viewer_process.pack_scene`). The end of
the stream closes the window.

- **Down stdin** — scenes. The editor half is tens of kilobytes against megabytes of geometry, so it
  is sent with every message, not on request. The vocabulary — assets, and every relation and task
  kind with a control for each parameter a form can edit, the others listed under the kind's
  `other_params` — is inferred from Arena's registries in
  [catalog.py](../python/arena_composer/catalog.py), never listed by hand. The SimReady props are
  the exception: they are sent as `remote` ([assets.md](assets.md)).
- **Up stdout** — `spec::Request` ([spec.rs](../src/spec.rs)): three edits (`Set`, `Insert`,
  `Remove`) applied through `spec_edit.apply`; `Reindex`, served by `view._serve_assets`; and
  `Regenerate`, a solve from a new seed, answered as an accepted edit is but with nothing written.
  The child's stdout is this channel and nothing else: Bevy logs to stderr.

### Geometry, sent once

A kitchen's layout is ~90 MB, nearly all of it geometry, and an edit seldom changes more than an
asset's worth. So each geometry carries an id, a SHA-256 of its packed nodes (`payload._geometry`),
and `view._send_layout` sends whole only what the last layout it sent did not draw; the rest go as
`{"id": …}` alone. The viewer's decoder (`wire::Decoder`, which `wire::SceneReader` reads the pipe
through) fills those back in, so past it every geometry has its nodes. The two ends agree on one
rule and nothing else: the window holds the last layout's geometry, which each layout replaces and a
message without one leaves alone. So every layout bound for the window goes through `_send_layout`,
the one place that rule is kept on this side: one sent any other way would change what the window
holds without this side knowing. A geometry named by an id the decoder does not hold ends the stream
rather than drawing nothing.

The window keeps the meshes and materials it built, by id (`spawn::Built`), and drops what a
new solve does not draw. A page turn, or a solve that left an asset alone, builds and uploads
nothing again. Every other payload — a render's, a `--payload` file, the web page's — goes whole
(`payload.encode`).

### Two answers per edit

Writing the YAML takes milliseconds and solving the layout takes seconds, so an edit is answered
twice: the editor half at once with `solving: true`, and the full payload when the solve finishes. A
refused edit is answered once, with the unchanged spec, the reason and `solving: false`.

```mermaid
sequenceDiagram
    accTitle: An edit, answered twice
    accDescr: An edit made in the panel goes up the viewer's stdout to arena-view. arena-view refuses an edit that would not load, and answers with the spec as it was and the reason. Otherwise it writes the file and answers at once with the new spec, so the card shows the edit while the view says it is behind. Seconds later the solve finishes, and arena-view sends the layout, if it solved, then the spec as the file now reads, which ends the wait unless more edits arrived during the solve.

    participant panel as Panel<br>(viewer child)
    participant view as arena-view<br>(Python)
    participant file as spec.yaml

    Note over panel: you change a value<br>on a card
    panel->>view: the edit, up stdout:<br>Set, Insert or Remove
    alt it would not load
        view-->>panel: the spec as it was,<br>and the reason
    else it would
        view->>file: write it
        view-->>panel: the new spec,<br>solving: true
        Note over panel: the card shows the edit,<br>the view says it is behind
        Note over view: solving, for seconds.<br>Edits arriving now<br>share the next solve
        opt it solved
            view-->>panel: the layout
        end
        view-->>panel: the spec as the file<br>now reads, solving: false<br>unless edits are waiting
        Note over panel: the view catches up
    end
```

Each step is documented where it happens:

| Step | Where |
| --- | --- |
| answer the edit at once, or refuse it | `view._serve_requests`, `payload.encode_spec` |
| one solver for edits and changes on disk, and one solve per burst of them | `view._solve_when_asked` |
| the edit's own write, kept from the watcher so it is not solved twice | `view._serve_requests` |
| a fresh spec behind every layout, which ends the spinner unless edits arrived during the solve | `view._draw`, `view._solve_when_asked` |
| take the newest layout and the newest spec-only message separately | `viewer::apply_updates` |
| open the panel from a layout's own spec, once | `viewer::setup` |
| drop a half-made edit only on a new spec or a refusal | `editor::Form::take` |

Do not lower Arena's `ObjectPlacerParams.max_placement_attempts` to make the solve cheaper. Arena
solves `attempts × results` candidates in one batch, so fewer costs the same and ranks a worse
layout first.
