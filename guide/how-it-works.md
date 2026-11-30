# How it works

arena-composer is a set of tools for writing environment specs for
[IsaacLab-Arena](https://isaac-sim.github.io/IsaacLab-Arena/main/index.html), Arena for short. A
[spec](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/environment/environment_definition.html)
is a YAML description of a scene and a task: the robot, the background and the objects, how the
objects relate to each other, and what the robot has to do. Arena's solver turns the relations into
positions, and arena-composer shows you the result in seconds, without starting Isaac Sim.

This page gives the whole picture in four parts: the spec, how its objects are placed, how the
layout is drawn, and what is checked. Each part links the page that covers it.

```mermaid
flowchart TB
    accTitle: From an edit to a picture
    accDescr: The visual editor, your agent and your text editor all change the same YAML files. An edit from the editor or from the agent's edit tools is checked first, and refused if it would break the spec. The agent and your text editor also write the YAML directly. From the files, Arena's solver places the objects, and a small renderer draws the layout, in the editor's window or as PNGs.

    panel["<b>The visual editor</b><br><code>arena-view</code>"]
    agent["<b>Your agent</b><br>through <code>arena-mcp</code>"]
    text["<b>Your text editor</b>"]
    checks["<b>Checked first</b><br>an edit that would<br>break the spec is refused"]
    yaml[/"<b>The spec</b><br>a task and its scene"/]
    solve["<b>Arena places the objects</b><br>with its own solver"]
    draw["<b>A renderer draws them</b><br>in the window, or as PNGs"]

    panel --> checks
    agent -- "its edit tools" --> checks
    checks --> yaml
    agent -- "by hand" ---> yaml
    text ---> yaml
    yaml --> solve
    solve --> draw
```

The visual editor solves and draws again after every change to the files, whoever made it.
`arena-render` and your agent's tools solve and draw when they are asked.

## The spec

A spec is usually two YAML files, a task and the scene it includes, and nothing else keeps a copy
of it. You can change it in three ways, and all three change the same files:

- **The visual editor**, `arena-view`: a window with the layout in 3D, beside a panel that edits the
  spec ([The visual editor](editor.md)).
- **Your agent**: an AI coding agent, such as Claude Code. arena-composer's
  [MCP](https://modelcontextprotocol.io) server, `arena-mcp`, is a program that gives the agent
  tools to find assets, edit the spec and check it ([Working with an agent](agents.md)).
- **Your text editor**, on the YAML itself.

[Specs](specs.md) covers what a spec holds, and [Assets](assets.md) what it can name.

## Placement

A spec gives no positions. It says how the objects relate, such as "the bowl is on the table", and
Arena's own placement solver finds a position for each object. It is the same solver that places
the scene when the environment runs.

One spec gives many layouts: by default, Arena gives each environment a new layout every time it
resets. So arena-composer solves several layouts at once, and you see how much they differ
([Layouts and checks](layouts.md)).

## Rendering

arena-composer draws the layout itself. It takes the positions from Arena, reads the shape of each
asset from its USD file, and draws the scene. Isaac Sim does not start, so a change shows within
seconds. The visual editor draws in a window, and `arena-render` draws PNG files with no display
([Commands](commands.md)).

The picture shows where the solver put each object. No physics runs, so nothing settles or falls.

## Checks

A spec is checked at three points:

- **Before an edit is written.** The visual editor and your agent's edit tools refuse an edit that
  adds a problem to the spec, and the files stay as they were ([Errors](errors.md)).
- **After each solve.** Each layout is checked: that no two objects overlap, and that relations
  such as `'on'` and `next_to` hold. A layout that fails is still shown, with the names of the
  checks it failed ([Layouts and checks](layouts.md)).
- **In Isaac Sim.** Some things only the simulator decides, such as whether the objects stay where
  they are once physics starts. arena-composer does not check them.

## See also

- [Get started](get-started.md): a first spec, from a new file to a checked layout.
- [Arena's docs](https://isaac-sim.github.io/IsaacLab-Arena/main/index.html): what an environment
  is, and how to run one.
- For contributors: [how arena-composer is built](../docs/architecture.md).
