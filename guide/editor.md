# The visual editor

`arena-view` opens a [spec](specs.md), the YAML that describes an
[IsaacLab-Arena](https://isaac-sim.github.io/IsaacLab-Arena/main/index.html) environment, in a
window. The window shows the layout in 3D: where Arena's solver puts each object
([Layouts and checks](layouts.md)). Beside it, a panel holds the spec as cards to edit, and a dock
underneath holds the asset browser and the spatial graph. What you change is written to the YAML
at once, and after every change to the files, whoever made it, the layout is solved again and
redrawn.

For the spec that [Get started](get-started.md) makes:

```bash
arena-view environments/tasks/first_spec.yaml
```

<!-- assets.png -->
[![The visual editor with the asset browser searched](https://github.com/user-attachments/assets/33e51349-87b4-4560-90e6-fc65695e0f6f)](https://github.com/user-attachments/assets/33e51349-87b4-4560-90e6-fc65695e0f6f)

> [!TIP]
> Leave it open while you edit the YAML in your text editor, or while
> [your agent](agents.md) works on it: the window redraws when the files change.

## The window

- **The view** is the layout in 3D. Drag to orbit, right-drag to pan, scroll to zoom. Hovering an
  object shows what a click would pick. Click it to pick it: its card opens, and its node in the
  graph is outlined. A double-click turns the camera to it. A right-click opens a menu: the
  relations that name the object, *+ relation* to add a relation that places it, and *remove*,
  except on the robot and the background.
- **The panel**, beside the view, is the spec: a section each for the embodiment (the robot), the
  background, the objects, the relations and the task, and for object sets and object references
  where the spec has any. Each section names the file its entries are in, the task or the scene.
- **The panel's header** steps through the layouts of the last solve, five by default
  (`--samples N` sets how many). It says whether the layout on screen passes its checks, or which
  checks it fails. The ⟳ button solves new layouts from a new seed, and shows the seed beside it,
  so that you can get the same layouts again with `--seed`. While a solve runs, a spinner takes
  the button's place.
- **The dock**, under the view, has two tabs: the asset browser, and the spatial graph. Fold it to
  give the view more room.

## Cards

Every entry of the spec is a card in the panel, folded to one line or open to its fields:

- **Its title is its id.** Type in it to rename the entry, and the relations and the task that
  name it are renamed too. A relation or a subtask has no id, so its kind is its title, and the
  task's title is its description.
- **× removes it,** with the relations that name it. The robot, the background and the task have
  no ×, and an object that the task names cannot be removed until the task names another.
- **A field is a menu where the choices are known.** You pick an id, a kind or an asset from those
  that exist, so a card cannot name one that does not.
- **A number left unset shows as —,** which is not zero: an unset axis of `at_position` is left to
  the solver. A limit, such as the `x_limits` of `position_limits_box`, is a minimum and a maximum
  side by side. Leave one unset for no limit on that side, and press the × beside a set one to
  unset it.
- **⚠ marks an entry that is wrong.** Hover it to read what is wrong. Red is an error, which Arena
  would refuse to build ([Errors](errors.md)). Amber is a warning, which Arena builds but which
  cannot work in the simulator, such as an object with no relation to place it
  ([Warnings](layouts.md#warnings)). The mark disappears when the entry is fixed, in the panel or
  in the files.

An object's card shows its asset's picture, and has the colours of its node in the spatial graph.

## Add an object

1. **Find it** in the asset browser. Search its name and tags, or open the folders: Arena's assets
   by role, NVIDIA's SimReady props by category ([Assets](assets.md)).
2. **Click its tile** to see its details.
3. **Put it in the scene.** Drag the tile onto what it should stand on. Or press ✚ add, or
   double-click the tile, to stand it on what the menu beside the button names. The menu starts on
   the anchor: the entry the others are placed against, usually the table or the floor.

An add writes two entries: the object, and an `'on'` relation naming what it stands on. In a spec
with no anchor, where the menu reads *nothing*, it writes the object alone.

A spec has one background and at most one robot, so these are replaced, not added: click a robot's
or a background's tile and press *use as the robot* or *use as the background*, or choose another
from the menu in its card. Their tiles cannot be dragged. A spec with no robot, which Arena's `main`
takes, has none to replace, and the panel cannot add one: write its `embodiment` into the YAML.

SimReady props show in the browser after you press ⟳ in its header once, which lists them and
fetches their pictures ([SimReady props](assets.md#simready-props)).

## The spatial graph

<!-- graph.png -->
[![The visual editor with the spatial graph and a relation drawn over the layout](https://github.com/user-attachments/assets/1e155fc1-fa29-487d-a94d-c0e8f498b9aa)](https://github.com/user-attachments/assets/1e155fc1-fa29-487d-a94d-c0e8f498b9aa)

The spatial graph draws the spec as a graph: a node for each object, and an edge for each
relation, labelled with its kind. An object is drawn above what it is placed against, so the anchor
is at the bottom. A relation that names one object only, such as `is_anchor`, is a small label on
that object's node, a chip.

- **Click** a node, a chip or an edge's label to open its card in the panel.
- **Hover** one to highlight it in the view: the object, or the relation's shape
  ([Relations drawn over the layout](#relations-drawn-over-the-layout)).
- **Drag** to pan, and **scroll** to zoom. *fit*, or a double-click on the background, shows the
  whole graph.

## Relations drawn over the layout

Hover a relation's card to draw the relation over the layout, and click the 👁 on the card to keep
it drawn:

- **The subject, the object the relation places, is lit and outlined in orange**, and what it is
  placed against is tinted aqua.
- **An aqua patch shows where the subject may stand**, on the surface the objects stand on. Red
  shows where it cannot stand, for example where the support is narrower than the subject.
- **Drag a number of the relation** in its card to change it, and the shape follows. The edit is
  written when you release it.

## After an edit

1. **The file changes at once.** Your edit is written to the YAML, and the card shows it.
2. **The view catches up.** Solving the new layouts takes seconds. Until then, a spinner in the
   header shows that the view is behind the files, and the edits you make meanwhile are solved
   together. The header stays on the layout you were looking at, so you see what your edit changed.
3. **A refused edit changes nothing.** An edit that would add an error to the spec is not written,
   and the reason shows in the corner of the view, to copy or close ([Errors](errors.md)). An edit
   that only adds a warning is written.

Changes from anywhere else, your text editor or your agent, are solved and drawn too. One that
Arena cannot build keeps the last layout on screen, with the reason as an error.

## See also

- [How it works](how-it-works.md): the whole picture, from an edit to a drawn layout.
- [Assets](assets.md): what the asset browser lists, and where it comes from.
- [Working with an agent](agents.md): the same edits, made by an agent while you watch.
- For contributors: [how the panel is built](../docs/editor.md).
