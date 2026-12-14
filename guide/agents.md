# Working with an agent

`arena-mcp` is arena-composer's [MCP](https://modelcontextprotocol.io) server: a program that gives
an AI coding agent, in Claude Code, VS Code or Cursor, tools to work on a [spec](specs.md), the
YAML that describes an
[IsaacLab-Arena](https://isaac-sim.github.io/IsaacLab-Arena/main/index.html) environment. With
them the agent finds assets, edits the spec, and checks the layouts that Arena's solver finds for
it, by their numbers and in pictures ([Layouts and checks](layouts.md)). The `author-arena-spec`
[skill](https://agentskills.io), a set of instructions the agent loads, is the procedure it
follows: from your request to a spec whose layouts all pass their checks.

> [!TIP]
> Open the spec in the [visual editor](editor.md), `arena-view`, while the agent works: the window
> redraws after every change the agent makes.

## Set up

A project made from the [template](https://github.com/art-e-fact/artefacts-arena-template) is set up
already: its `source setup.sh` does all of this. Otherwise, run this in your project's folder,
with the virtual environment that holds Arena and arena-composer active
([Install](../README.md#install)):

```bash
arena-composer init
```

`init` writes `bin/arena-mcp`, a script that starts the server, and a config file that names the
script for each client: `.mcp.json` for Claude Code, `.vscode/mcp.json` for VS Code and
`.cursor/mcp.json` for Cursor. It does not write over one that exists already. It also links the
skill into `.agents/skills/` and `.claude/skills/`. Restart the client, and the tools of the
server, which the configs name `arena`, appear.

If your project registers assets or kinds of its own, install its package as an Arena plugin, and
the server finds them ([Your project's assets and kinds](assets.md#your-projects-assets-and-kinds)).

## Ask for a scene

Ask in plain words, and name what matters to you:

> A kitchen where the robot puts the mug in the sink.

With the skill, the agent:

1. **Starts from a spec:** the one `arena-composer new` writes, or one you name.
2. **Picks the robot and the background,** and finds every object by searching the assets. It never
   guesses an asset's name.
3. **Writes the relations and the task** in the YAML itself, and checks the spec after each such
   edit.
4. **Solves eight layouts,** and fixes the spec until all eight pass their checks, with no warnings
   ([Layouts and checks](layouts.md)).
5. **Looks at a picture** when the numbers leave a question open, such as whether something rests
   on its support or faces the right way, or when you say that something looks wrong.
6. **Reports** the files it wrote, how many layouts passed, and what only Isaac Sim can decide.

You can step in at any point: edit in the visual editor or in the YAML while the agent works, and
tell it what you changed. Its tools read the files again on every call, so it works from your
edits.

## The tools

Each tool describes itself to your agent, and that description is the reference. What each one is
for:

<!-- mcp-tools -->
See the docstrings in [mcp_server.py](../python/arena_composer/mcp_server.py).
<!-- /mcp-tools -->

A read-only tool changes none of your files, so your client may run it without asking you.
Checking and editing take milliseconds. Solving and rendering take seconds, since they place every
object again and read every asset, so the agent makes several edits and then solves once. A picture
costs it about a thousand tokens to read.

## Troubleshooting

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| The agent has no `arena` tools | `init` has not run in this project, or the client has not restarted since | Run `arena-composer init`, then restart the client |
| An unknown asset your project registers | Its package is not installed in Arena's venv as an Arena plugin | Install it as one ([Your project's assets and kinds](assets.md#your-projects-assets-and-kinds)), then restart the client |
| Every tool answers `Arena plugin '...' does not import` | A package installed in Arena's venv raises an error as Arena imports it | Fix the module the line names, or uninstall its package, then restart the client |
| A tool answers with nothing but `Error executing tool` | A bug in arena-composer: a failure it expects comes with its reason | [Report it](https://github.com/art-e-fact/arena-composer/issues), with the spec |
| Some of the eight layouts fail | A spec whose layouts pass only by luck | Let the agent fix the failing check. Choosing a seed whose layouts pass only hides it |
| A spec that passes here fails in Isaac Sim | arena-composer does not check everything, such as whether the objects stay still once physics starts ([What is not checked](layouts.md#what-is-not-checked)) | Run the environment in Isaac Sim, as the template's Experiments do |

## See also

- [The skill](../python/arena_composer/skills/author-arena-spec/SKILL.md): the procedure your agent
  follows, the conventions it keeps, and its playbook of errors and their fixes.
- [Layouts and checks](layouts.md) and [Errors](errors.md): what the tools report.
- [The visual editor](editor.md): watching the agent's work, and editing beside it.
- For contributors: [the rules for the MCP server](../docs/mcp.md).
