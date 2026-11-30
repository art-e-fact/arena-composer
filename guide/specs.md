# Specs

A spec describes one environment of
[IsaacLab-Arena](https://isaac-sim.github.io/IsaacLab-Arena/main/index.html), Arena for short, in
YAML: the robot, the background and the objects of a scene, how the objects relate to each other,
and the task the robot has. This page covers what a spec holds, as far as you need it to write one
with arena-composer. The format is Arena's own, and
[Arena's docs](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/environment/environment_definition.html)
describe it in full.

## The task and the scene

A spec is usually two files. The task file names the scene file in its `external_yaml` key, and
Arena reads the two as one document:

| File | Holds |
| --- | --- |
| The task, under `environments/tasks/` | `env_name`, `external_yaml` and `task`, which says what the robot has to do. Also the settings for running it, such as `placer_params`, the placement solver's settings |
| The scene, under `environments/scenes/` | [`embodiment`](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/embodiment/index.html), the robot, which Arena's `main` lets a scene leave out, and `background`, `objects`, `object_sets`, `object_references` and `relations`: what is in the scene, and where it may go |

Give arena-composer's [commands](commands.md), its [visual editor](editor.md) and
[your agent](agents.md) the path of the task. An edit goes to the file that holds the key it
changes. `external_yaml` can also list several files, such as a scene and a file of settings that
several tasks share.

To start a spec, run this in your project's folder ([Get started](get-started.md)):

```bash
arena-composer new environments/tasks/first_spec.yaml
```

It writes the task, and a scene of the same name under `environments/scenes/`. Together they
describe a pick-and-place: the robot picks up the banana and places it in the bowl. The task,
shown here without its comments:

```yaml
env_name: "first_spec"
external_yaml: "../scenes/first_spec.yaml"
task:
  composition: atomic
  description: pick up the banana and place it in the bowl
  subtasks:
  - kind: PickAndPlaceTask
    params:
      pick_up_object: banana
      destination_location: bowl
      background_scene: table
```

The scene, shown here without the empty `params: {}` and `reference: null` that `new` also writes:

```yaml
embodiment:
  id: droid
  registry_name: droid_abs_joint_pos
background:
  id: table
  registry_name: maple_table_robolab
objects:
- id: banana
  registry_name: banana_ycb_robolab
- id: bowl
  registry_name: bowl_ycb_robolab
relations:
- kind: is_anchor
  subject: table
- kind: 'on'
  subject: bowl
  reference: table
- kind: 'on'
  subject: banana
  reference: table
```

## Assets and ids

Each entry of a scene has two names:

- **`registry_name`** names an asset in Arena's
  [asset registry](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/scene/concept_assets_design.html),
  the list of assets Arena knows. [Assets](assets.md) covers which assets a spec can name, and how
  to find one.
- **`id`** is the name the asset has in this spec. Relations and the task refer to it by its `id`,
  as `pick_up_object: banana` does above.

## Relations

A spec says how the objects relate, and Arena's
[placement solver](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/object_placement/solver.html)
looks for a position for each object where every relation holds. A
[relation](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/object_placement/relations.html)
has a `kind`, such as `on` or `next_to`, and a `subject`, the object it places. A kind that relates
two objects also takes a `reference`, the object it places the subject against.

- **An anchor stays where it is.** `is_anchor` marks what the rest is placed against: usually the
  background, or a part of it, such as a tabletop. The solver does not move an anchor, so an anchor
  takes no other relation. A scene can have several anchors. A background that collides by its
  mesh (`collision_mode: mesh`) takes no relation at all: anchor a part of it instead
  ([Object references](#object-references)).
- **Every other object needs a relation that places it**, such as `'on'` a support, `next_to`
  another object, `at_position`, or one of the `position_limits` kinds. A light and a ground plane
  are the exceptions: they take no relation. An object that should stay at a fixed pose can take an
  `initial_pose` in its `params` instead.
- **`align_with` lines an object up** with another along one axis. It does not place the object, so
  give the object a placing relation as well.

> [!WARNING]
> Quote the kind `'on'`. Arena reads YAML 1.1, where an unquoted `on` is the boolean `true`. The
> visual editor and your agent's tools quote it for you. When you edit the YAML by hand, quote it
> yourself.

Which relation kinds and task kinds exist, and the parameters each takes, comes from the Arena you
have installed, so this page does not list them. The visual editor's menus list them, and so does
your agent's `list_kinds` tool.

## Object references

An object reference names a part of an asset, such as a tabletop or a drawer, so that objects can
stand on it, or the task can open it. Each is an entry under `object_references`:

```yaml
object_references:
- id: island_top
  parent_id: kitchen
  prim_path: island_island_group/top_geometry
  object_type: base
```

`parent_id` is the asset, and `prim_path` is the path of the part inside the asset's USD file,
below its root prim. Your agent's `get_prim_tree` tool lists the parts of an asset that a reference
can name, each with the path to write.

## Object sets

An object set is one id for several assets. Arena gives each environment one of the assets
([Rigid object sets](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/scene/concept_rigid_object_set.html)),
so a relation or a task that names the set holds for whichever asset an environment gets.

## See also

- [Assets](assets.md): the assets a spec can name, and where they come from.
- [Layouts and checks](layouts.md): the layouts a spec gives, and what is checked in each.
- [Errors](errors.md): what happens when a spec is wrong.
- [Arena's relations](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/object_placement/relations.html):
  each relation kind, from Arena's side.
