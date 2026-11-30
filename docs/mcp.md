# The MCP server

[mcp_server.py](../python/arena_composer/mcp_server.py) is a stdio MCP server for authoring specs.
Its module docstring explains which tools exist and why. What each tool does lives in its own
docstring and in `INSTRUCTIONS`, because that is what the client shows the model. **Document the
tools there and nowhere else.** The `author-arena-spec` skill, under
[skills/](../python/arena_composer/skills/), names tools and their result fields but defines none.
It is the procedure for writing a spec with them, and a test fails when it misses a tool. The
guide's [Working with an agent](../guide/agents.md) is the same server from the side of someone
using it, and its table of tools is drawn from the first paragraph of each docstring as the site is
built ([site/stage.py](site/stage.py)), so write that paragraph for a person too.

Rules for changing it:

- **stdout is the protocol.** Arena and the solver report progress with `print`, and one stray line
  stops the client parsing the message it lands in. Every tool does its work inside `_quiet()`, and
  [test_mcp_server.py](../tests/test_mcp_server.py) checks it for a resolve, `check_spec` and
  `list_kinds`. Do not rely on the SDK for it: the stdio transport of mcp 2.3 points fd 1 at stderr
  while it serves, but `pyproject.toml` allows any `mcp>=2`, and a tool called in the same process,
  as the tests call it, has no transport around it. A tool that reports
  progress does it through its `ctx: Context`, with `_Progress`, as `describe_scene` and
  `render_views` do. `_Progress.run` adds a heartbeat while the work runs in its thread, and keeps
  one climbing count across the call, as the protocol asks. Not `ctx.info(...)`: the protocol
  deprecated logging (SEP-2577), and a client has to opt in per request to receive any, so a log
  line reaches nobody by default.
- **No session.** The server holds nothing about a spec between calls. Every tool that works on a
  spec takes its path and leaves its result on disk, so an `arena-view`
  window on the same spec redraws itself as the agent works.
- **A failure reaches the agent with its reason.** A spec an agent got wrong is the normal case,
  and the agent repairs it from the errors: an edit, `check_spec` and `describe_scene` return
  `{"ok": false, "errors": [...]}`. Where a tool has no such result to give, it raises a
  `ToolError`: for a wrong argument, a render or a prim listing of a spec that does not build, and
  a reindex that cannot list the props. Let no other exception out: the SDK sends the agent only
  `Error executing tool` for one. How the errors are found and worded, and which surface answers
  how, is [errors.md](errors.md).
- **Edits go through [spec_edit.py](../python/arena_composer/spec_edit.py).** It writes with
  `ruamel.yaml`, so comments and key order survive, and validates by reading the text back with
  PyYAML — the reader Arena uses. PyYAML is YAML 1.1, where a bare `on` is `true`, so the `on`
  relation kind has to go out quoted. Validating the in-memory document would not catch that.
- **Extensions load on the first tool call, not at startup.** `_quiet()` calls
  `catalog.load_extensions()`, which imports the project's modules, and Arena with them. In `main()`
  those seconds would delay the handshake, and a module that fails to import would end the server
  where only the client's log shows why. On the first call it is a `ToolError` the agent reads.

## Starting it from a client

`arena-composer init [PROJECT]` writes `bin/arena-mcp` and the `.mcp.json`, `.vscode/mcp.json` and
`.cursor/mcp.json` that name it. It keeps any that already exist. Why all three name one launcher,
how each client finds it, and why the launcher prints only to stderr are the comments in
[cli.py](../python/arena_composer/cli.py). `--import MODULE` writes `ARENA_COMPOSER_IMPORTS` into
the launcher, the only place a client's stripped environment can get it from. A kept launcher is
not rewritten, so `init` prints the line to add instead.

`init` also links each skill under `skills/` into `.agents/skills/` and `.claude/skills/`, the
directories clients read skills from. A symlink rather than a copy, so a new release updates the
skill. It is relative when the install is inside the project, as the launcher's server path is. A
link left pointing at another install, from a switch between a release and an editable checkout, is
re-pointed. That is the one exception to keeping what exists. `arena-composer new` copies the
skill's own templates, so the scaffold and the skill describing it cannot come to differ.
