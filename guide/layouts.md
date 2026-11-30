# Layouts and checks

A [spec](specs.md), the YAML that describes an
[IsaacLab-Arena](https://isaac-sim.github.io/IsaacLab-Arena/main/index.html) environment, says how
its objects relate and gives no positions. A layout is the positions that Arena's placement solver
finds for them. One spec gives many layouts, and arena-composer checks each layout it solves. This
page covers how many layouts you get, how a seed fixes them, what is checked and what is not, and
how to count the layouts that pass.

## Layouts and seeds

By default, Arena gives each environment a new layout every time it resets, drawn from a
[pool of layouts](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/object_placement/pooled_placement.html#layout-behavior-across-resets)
that its solver found beforehand. arena-composer solves several layouts with the same solver:

- **The [visual editor](editor.md)** solves five by default. It shows them one at a time, and
  solves new ones when you ask ([The window](editor.md#the-window)).
- **`arena-resolve-layout --samples N`** solves `N`, and counts how many pass
  ([Commands](commands.md#arena-resolve-layout)).

These layouts show the kind of layout the environment gets when it runs. Arena solves its own
then, so the environment does not start from exactly these.

A seed fixes which layouts the solver finds, so that you can compare the layouts before and after a
change to the spec. Give a command one with `--seed N`. Without it, the solver uses the spec's
`placer_params.placement_seed`, or 42 where the spec has none.

## What is checked

Each layout is checked: that no two objects overlap, and that its
[relations](specs.md#relations) hold, for each relation kind that has a check. An object that is
`'on'` a table has to rest on it, for example. A layout that fails names the checks it failed: the
visual editor's header shows them for the layout on screen, and the commands print them
([Counting the layouts that pass](#counting-the-layouts-that-pass)).

## What is not checked

A layout that passes here can still fail when the environment runs. Two things are not checked:

- **Whether the robot can reach the objects its task names.** Arena checks that for some robots,
  when it builds the environment.
- **Whether the objects stay still once physics starts.** That shows only in Isaac Sim.

## Warnings

A warning names something that passes every check and still cannot work in the simulator:

- an object that nothing places, which would start at the origin;
- a relation that places an anchor, which the solver ignores. An anchor is an entry marked
  `is_anchor`, such as the table: the solver leaves it where it is
  ([Relations](specs.md#relations));
- a robot that starts inside an anchor;
- a background that would fall, since nothing holds it up.

`arena-resolve-layout --format text` prints each as a line that starts with `warning:`, and the
`describe_scene` tool of [your agent](agents.md) lists them. In the visual editor, an amber ⚠ marks
the entry in the panel ([Cards](editor.md#cards)).

## Counting the layouts that pass

One layout can pass by luck. So before you call a spec done, solve several layouts and count how
many pass. With the spec that [Get started](get-started.md) makes, in your project's folder:

```bash
arena-resolve-layout environments/tasks/first_spec.yaml --samples 8 --format text
```

The first line it prints is the count:

```text
first_spec  (seed 42, valid layout; 8/8 samples passed, 8 distinct; not run: clutter_on_relation, align_with, next_to, not_next_to, face_to, physics_settled, ik_reachable)
```

- **`8/8 samples passed, 8 distinct`**: all eight layouts passed, and they are eight different
  layouts.
- **`valid layout`** is the verdict on the first layout alone. When the first layout fails, it
  reads `INVALID layout, failed:` and the names of its failed checks. The other layouts show only
  in the count.
- **`not run`** lists the checks for relation kinds the spec does not use, and the two from
  [What is not checked](#what-is-not-checked): `physics_settled` and `ik_reachable`.

Your agent solves the same eight samples, and fixes the spec until all eight pass.

## See also

- [Errors](errors.md): what happens when a spec is wrong, before any layout is solved.
- [Commands](commands.md): `arena-resolve-layout` and `arena-render`, with their options.
- [Arena's placement solver](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/object_placement/solver.html):
  how Arena finds a layout.
