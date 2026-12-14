# Errors

A [spec](specs.md), the YAML that describes an
[IsaacLab-Arena](https://isaac-sim.github.io/IsaacLab-Arena/main/index.html) environment, is often
wrong while you write it: a name that nothing registers, an id that no entry declares, a parameter
that a relation does not take. arena-composer finds most such problems in milliseconds, and says
what to fix. This page covers what you can rely on, how to read an error, when each kind of
problem is found, and where it shows.

## What you can rely on

- **An edit that would break the spec is refused**, whether it comes from the
  [visual editor](editor.md) or from the edit tools of [your agent](agents.md). The files stay as
  they were. This holds for every problem that is found in milliseconds
  ([When a problem is found](#when-a-problem-is-found)).
- **A spec that is already wrong can still be fixed**, one edit at a time. The problems it already
  had do not refuse an edit. The exception is a spec whose files cannot be read at all, such as a
  file that is not YAML, or a scene file that is missing: fix that in your text editor first.
- **An edit keeps the rest of the file**: your comments, and the order of your keys.
- **A rename is followed.** When you rename an entry in the visual editor, the relations and the
  task that name it are renamed too.
- **A removal takes what depends on it.** Removing an object also removes the relations that name
  it, and the object references inside it. An object that the task names cannot be removed until
  the task names another.
- **Your own edits to the YAML are never refused.** The files are yours. The spec is checked the
  next time the visual editor or a tool reads it.

## Reading an error

A refused edit, and your agent's `check_spec` tool, report each problem as one line:

```text
../scenes/first_spec.yaml: objects.1.registry_name: Unknown asset registry_name 'bowl_ycb'. Check the spelling. For a component from an external package, install that package with an isaaclab_arena.plugins entry point for its registration module. Did you mean 'bowl_ycb_robolab'?
```

- **The file** that holds the entry, as the task's `external_yaml` names it. It is given when the
  spec is a task and a scene.
- **The entry.** `objects.1` is the second entry of `objects`, counting from 0.
- **What is wrong, and the closest names that exist.** The sentences in the middle are Arena's:
  a name nothing has registered comes from a package installed as an Arena plugin
  ([Your project's assets and kinds](assets.md#your-projects-assets-and-kinds)). When no registered
  name is close, the line ends there.

## When a problem is found

| When | What is found |
| --- | --- |
| In milliseconds: before an edit is written, and on every check | A file that is not YAML, a name that nothing registers, an id that no entry declares, a parameter that a relation or a task does not take |
| In seconds: when the layout is solved | What needs the assets, such as an asset file that is not where the spec says, or a param an object does not take |
| In minutes: when the environment runs in Isaac Sim | What only the simulator finds, such as objects that do not stay where they are |

## Where errors show

| Where you are | What you see |
| --- | --- |
| The visual editor | Once Arena can load the spec, a ⚠ marks each entry that is wrong: hover it to read the lines ([Cards](editor.md#cards)). A refused edit, or a change to the files that does not load or build, shows as an error in the corner of the 3D view until you close it, and the view keeps the last layout. |
| Your agent | The lines, in the tool's answer. A tool that solves or draws a spec answers with what stopped the solve. |
| `arena-render` | `<spec>: <reason>` on stderr for each spec that is wrong. It draws the other specs, and exits with status 1 ([Commands](commands.md#arena-render)). |
| `arena-resolve-layout` | A Python traceback, which ends with the reason. |

## See also

- [Layouts and checks](layouts.md): what is checked in a layout once the spec loads.
- [Working with an agent](agents.md#troubleshooting): what to do when the agent's tools fail.
- For contributors: [how a wrong spec is found](../docs/errors.md).
