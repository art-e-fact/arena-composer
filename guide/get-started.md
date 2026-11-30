# Get started

This page takes you through a first spec with arena-composer: you start one, open it in the visual
editor, change it, check its layouts, and draw it. A spec is the YAML that describes an
[IsaacLab-Arena](https://isaac-sim.github.io/IsaacLab-Arena/main/index.html) environment
([Specs](specs.md)). Isaac Sim does not start at any step.

You need arena-composer installed in the virtual environment Arena is installed in
([Install](../README.md#install)), and that environment active. A project made from the
[template](https://github.com/art-e-fact/artefacts-arena-template) has both after its
`source setup.sh`. Run the commands below from your project's folder. Any folder will do: the first
command makes `environments/` in it.

## Start a spec

```bash
arena-composer new environments/tasks/first_spec.yaml
```

```text
wrote environments/tasks/first_spec.yaml
wrote environments/scenes/first_spec.yaml
```

The two files are one spec. The scene holds a robot, a table, a banana and a bowl, and says that
the banana and the bowl are on the table. The task says that the robot picks up the banana and
places it in the bowl. [Specs](specs.md) shows both files.

## Open it in the visual editor

```bash
arena-view environments/tasks/first_spec.yaml
```

Arena's solver places the objects first. That takes some seconds, and longer the first time, while
the assets are downloaded. Then a window opens with three parts:

- **the view**, the layout in 3D: drag to orbit, right-drag to pan, scroll to zoom;
- **the panel**, beside the view, with a card for each entry of the spec: the robot, the table,
  each object, each relation and the task;
- **the dock**, under the view, with the asset browser, which lists the assets a spec can name.

## Change it

1. In the asset browser, search for an object, and drag its tile onto the table.
2. The editor writes two entries to the scene file: the object, and an `'on'` relation, which says
   that the object stands on the table ([Relations](specs.md#relations)). Within seconds, the view
   shows the new layout.
3. By default, Arena gives an environment a new layout each time it resets, so one spec gives
   many layouts. The editor solves five at a time: step through them with the arrows in the
   panel's header.

You can also leave the window open and edit the YAML in your text editor. The window redraws when
the files change.

## Check its layouts

Each layout is checked: that no two objects overlap, and that relations such as `'on'` hold. One
layout can pass by luck, so solve several and count how many pass:

```bash
arena-resolve-layout environments/tasks/first_spec.yaml --samples 8 --format text
```

The first line it prints is the count. For the spec as `new` wrote it:

```text
first_spec  (seed 42, valid layout; 8/8 samples passed, 8 distinct; not run: clutter_on_relation, align_with, next_to, not_next_to, face_to, physics_settled, ik_reachable)
```

All eight layouts passed. The checks under *not run* are for relation kinds this spec does not
use, and two that arena-composer does not run
([What is not checked](layouts.md#what-is-not-checked)).

## Draw it

```bash
arena-render environments/tasks/first_spec.yaml --view default --view top
```

```text
first_spec-default.png
first_spec-top.png
```

It draws the layout as two PNG files in the folder you are in, with no window: `default` shows the
scene in perspective, and `top` from above ([Commands](commands.md#arena-render)).

## Next steps

- [How it works](how-it-works.md): the whole picture on one page.
- [The visual editor](editor.md): everything the window does.
- [Working with an agent](agents.md): have an AI coding agent write the spec.
- [Specs](specs.md): what you can write in a spec.
