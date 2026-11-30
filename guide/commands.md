# Commands

arena-composer installs five commands in the virtual environment that holds
[IsaacLab-Arena](https://isaac-sim.github.io/IsaacLab-Arena/main/index.html). Most work on a
[spec](specs.md), the YAML that describes an Arena environment, and its layout: where Arena's
solver puts each object ([Layouts and checks](layouts.md)). This page covers the commands you run
in a terminal, a script or CI: `arena-render`, which draws a spec's layout as PNG files,
`arena-resolve-layout`, which prints it, and `arena-composer`, which starts a spec or sets a
project up. The other two have a page each: `arena-view` in [The visual editor](editor.md), and
`arena-mcp` in [Working with an agent](agents.md).

Run a command from your project's folder. A spec is usually two files, a task and the scene it
includes, and a command takes the path of the task
([The task and the scene](specs.md#the-task-and-the-scene)). The examples use the spec that
[Get started](get-started.md) makes.

## `arena-render`

It solves each spec it is given and draws the layout, a PNG for each view:

```bash
arena-render environments/tasks/first_spec.yaml --view default --view top -o renders
```

```text
renders/first_spec-default.png
renders/first_spec-top.png
```

| Option | What it sets |
| --- | --- |
| `--view VIEW` | A view to draw. Repeat it to draw several. Without it, `default` is drawn |
| `--size PIXELS` | The width and height of each PNG, 768 by default |
| `-o DIR`, `--out-dir DIR` | The folder the PNGs go to, the working directory by default |

| View | What it shows |
| --- | --- |
| `default` | The scene in perspective, framed as the visual editor's window opens |
| `top` | The scene from above, without perspective. It shows where things stand, and what overlaps |
| `front` | The scene from the front, without perspective. It shows heights, gaps, and objects that float above their support |
| `side` | The scene from the side, without perspective: the same as `front`, along the other axis |

In `top`, `front` and `side`, the parts of the background between the camera and the objects are
left out, so a room is seen from inside.

What to expect:

- **One layout for each spec**: the first layout its seed gives, which is also the first one the
  visual editor shows for that seed.
- **The PNG paths on stdout**, one on each line. On stderr, one line for each spec says whether
  its layout passes its checks.
- **A layout that fails its checks is still drawn.** The line on stderr names the failed checks,
  and the exit status stays 0.
- **A spec that is wrong is not drawn.** Its reason is on stderr as `<spec>: <reason>`, the other
  specs are drawn, and the exit status is 1 ([Errors](errors.md)). A path with no file, or a scene
  file in place of its task, stops the run before anything is drawn, with exit status 2.
- **Several specs in one run are faster than one run each**, since Arena is loaded once.
- **No display is needed**, only a Vulkan driver. On a machine with no GPU,
  [Mesa](https://docs.mesa3d.org/)'s lavapipe draws on the CPU, once it is installed
  (`mesa-vulkan-drivers` on Ubuntu). To draw with lavapipe on a machine that has a GPU, point
  `VK_ICD_FILENAMES` at its file, `/usr/share/vulkan/icd.d/lvp_icd.json` on Ubuntu.

## `arena-resolve-layout`

It solves a spec and prints the layout, as JSON for a script to read, or as text:

```bash
arena-resolve-layout environments/tasks/first_spec.yaml --samples 8 --format text
```

| Option | What it sets |
| --- | --- |
| `--samples N` | How many layouts to solve, 1 by default. With more than one, it counts how many pass |
| `--format json`, `--format text` | The output format, JSON by default |
| `--output FILE` | A file to write to, in place of stdout |

As text, the first line says whether the first layout passes, and counts the layouts that pass
([Counting the layouts that pass](layouts.md#counting-the-layouts-that-pass)). Any warnings follow
it, then each asset with its position, rotation, bounding box, size and USD file.

As JSON, these keys hold the result:

| Key | What it holds |
| --- | --- |
| `placement` | Whether the first layout passes, and the count: `seed`, `success`, `failed_checks`, the checks `not_run`, `samples`, `passed`, `failed_samples`, `distinct_layouts`, and `check_failures`, the number of layouts that failed each check |
| `assets` | Each asset of the first layout: its id, its position and rotation, and its bounding box |
| `layouts` | With `--samples` above 1, each layout: whether it passes, and its assets |
| `warnings` | What passes every check and still cannot work in the simulator ([Warnings](layouts.md#warnings)) |

A layout that fails its checks is not an error for the command: the exit status stays 0, and the
output says which checks failed. A spec that is wrong ends the command with a Python traceback and
exit status 1.

## `arena-composer new`

`arena-composer new environments/tasks/<name>.yaml` starts a spec: it writes that task file, and
the scene it includes as `environments/scenes/<name>.yaml`. The spec is a pick-and-place that Arena
accepts with no change ([Specs](specs.md#the-task-and-the-scene)). When either file exists
already, it writes nothing.

## `arena-composer init`

`arena-composer init` sets the folder you are in up for an AI coding agent: it writes the files
that point the agent's client at arena-composer's MCP server, and links the skill the agent
follows ([Set up](agents.md#set-up)). A script or a config that exists already is kept as it is.

## Shared options

`arena-view`, `arena-render` and `arena-resolve-layout` take these:

| Option | What it sets |
| --- | --- |
| `--seed N` | The seed that fixes which layouts the solver finds. Without it, the spec's `placer_params.placement_seed` is used, or 42 where the spec has none ([Layouts and seeds](layouts.md#layouts-and-seeds)) |
| `--import MODULE` | A module of your project to import first, for the assets and kinds it registers. Repeat it for several ([Your project's assets and kinds](assets.md#your-projects-assets-and-kinds)) |
| `--asset-cache DIR` | The folder downloaded assets are kept in ([Where downloads are kept](assets.md#where-downloads-are-kept)) |

`arena-mcp` takes no options. In their place it reads the environment variables
`ARENA_COMPOSER_IMPORTS` and `ARENA_COMPOSER_ASSET_CACHE` ([Assets](assets.md)).

## See also

- [Get started](get-started.md): the commands in order, on a first spec.
- [Layouts and checks](layouts.md): what is checked in a layout, and what the count means.
- For contributors: [developing arena-composer](../docs/development.md).
