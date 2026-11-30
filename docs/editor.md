# The editor panel

What the panel does for someone using it is the guide's [visual editor](../guide/editor.md); this
page is how it is built. The window's right-hand panel draws the authored spec as a form and edits it over the pipe
([architecture.md](architecture.md#the-pipe)). A dock under the 3D view beside it holds the asset
browser and the spatial graph, a tab each, the way Isaac Sim docks its content browser. Start with
the module docs of [src/editor/mod.rs](../src/editor/mod.rs): immediate mode, no local copy of the
spec, every add picked from the vocabulary.

| File | What it is |
| --- | --- |
| [mod.rs](../src/editor/mod.rs) | `Form` (the last spec sent), the camera gate, the framing |
| [form.rs](../src/editor/form.rs) | the panel: its header, a section per top-level key, what each entry's card holds; `PanelState` |
| [card.rs](../src/editor/card.rs) | the card every entry is drawn as |
| [controls.rs](../src/editor/controls.rs) | the controls inside a card, each turning an edit into a `Request` |
| [dock.rs](../src/editor/dock.rs) | the dock under the view: its fold, and a tab each for the browser and the graph |
| [browser.rs](../src/editor/browser.rs) | the asset browser: its tree, tiles and details; what an add writes |
| [graph.rs](../src/editor/graph.rs) | the spatial graph: its layout, and a pick that opens a card |
| [thumbnails.rs](../src/editor/thumbnails.rs) | asset pictures, for the browser's tiles, the objects' cards and their nodes |
| [drop.rs](../src/editor/drop.rs) | dragging an asset onto the layout |
| [pick.rs](../src/editor/pick.rs) | a click in the view: what it picks, and the double click that focuses the camera |
| [highlight.rs](../src/editor/highlight.rs) | lighting up what is hovered: a tint, and a silhouette from a camera of its own |
| [menu.rs](../src/editor/menu.rs) | the right-click menu in the view: an entry's relations, a relation to add, its removal |
| [relations.rs](../src/editor/relations.rs) | a relation's shape drawn over the layout, as lines where it has no marks |
| [relations/marks.rs](../src/editor/relations/marks.rs) | the marks a relation lays on the surfaces: fills, walls, chevrons |
| [shapes.rs](../src/editor/shapes.rs) | the meshes the marks are drawn with, a pool kept between frames |

**Rust never writes YAML.** [spec_edit.py](../python/arena_composer/spec_edit.py) is the only
writer: it knows which file a value belongs in, keeps comments, and quotes what YAML 1.1 would read
as a boolean. Rust's half is a form that cannot reach an invalid state — ids come from dropdowns,
and a unary relation has no `reference` slot at all. What construction cannot prevent comes back in
the payload's `errors`. A message's errors are one toast in the corner of the 3D view (`toasts` in
[form.rs](../src/editor/form.rs)), and the same text again opens no second one. What is wrong with
the spec as it stands comes back as `problems` instead, each marked on the card of the entry it
names ([Cards](#cards)). A toast is an event, an edit refused or a solve failed, and stays until it
is closed, or until five newer ones push it out (`MAX_TOASTS`); a mark is the spec's state, and
disappears when its entry is fixed.

## The header

Over the cards, the panel's header steps the view through the layouts the last solve drew, one per
sample: each is the layout one env starts from, as `arena-resolve-layout --samples` solves them,
five by default (`arena-view --samples`). `Form::page` is the one on screen, and `viewer::turn_page`
draws whichever it names. Every page is spawned afresh, from the meshes and materials already built
for each geometry (`spawn::Built`): a page turn, or a solve that left an asset alone, builds nothing
again, and only a geometry no layout drew before is built — an object set's other member, an asset
an edit added. No entity of the old page survives the turn, so attach nothing to one that has to
survive it. See [architecture.md](architecture.md#geometry-sent-once). The page is kept across a
solve: the same env, solved again from the same start, moves only as far as an edit moved it.

Beside the pager is the verdict of the checks a dry solve runs on the layout on screen, and the seed
the layouts were drawn from. The ⟳ asks for new ones (`Request::Regenerate`):
`view._solve_when_asked` draws from a new random seed and keeps it for every solve after, as
`--seed` would keep one. While a solve runs, a spinner takes the ⟳'s place, as one takes the
browser's reindex button's.

## Cards

Every entry of the spec — the robot, the background, each object, set, reference, relation, the task
and each subtask — is a `Card`, modelled on Blender's modifier stack. The header is the fold arrow,
an icon, a ⚠ where the entry has problems, the title, and at the far edge the eye (relations only)
and the × that removes the entry. The robot, the background and the task have no ×. The title is the
entry's id, always a box to type in; a relation or subtask has no id, so its kind menu takes the
title's place, and the task's title is the box for its description. An object's icon is its asset's
picture, where the asset has one.

The ⚠ is red where the build would refuse the entry, and amber where Arena builds it and the sim
will not do what was meant, a solve's warning; hovering it reads every line (`card::mark`). Python
puts each line at its entry by the path or id it starts with (`payload._attributed`), and
`Form::problems_at` hands a card its own by the path the card is keyed by, so a line naming nothing
with a card, such as `placer_params`, is not shown, and a subtask's is on its own card alone. A
solve's warnings are about the spec that solve read: one kind names its entry by position, which an
edit can give to another, and any of them can stop being true after an edit. So they are sent only
while the file reads to the spec that solve read: after an edit they wait for its solve.

A node's card has the colours of its node in the graph, from `card::Role`: a stripe down its left
edge in the node's border colour, its fill tinted a little toward the node's fill, and its glyph in
white, as the graph draws it. Its folded summary is in the text colour, not egui's weak one, which
is chosen against the panel's own fill and is hard to read on a tint. A relation, the task and a
subtask are no node and stay grey, as they are in the graph. Keep the colour off the border: the
border is the picked and hovered outline, and the background's blue would look picked.

A section only says what goes in an entry's title and body; the card draws the rest. To give a new
part of the spec a panel, write a section function in [form.rs](../src/editor/form.rs) and add it
to `panel`. Four rules keep it working like the others:

- **A control is keyed by its spec path.** `Step` is hashable, and the path is the widget's id and
  the key of `PanelState::editing` and `typing`. Build paths with `controls::with`; never key a
  control by its label, which two cards can share.
- **A removal waits for the end of the frame.** A card reports its × click, and the section puts
  the path in `PanelState::removing`, which `panel` sends after everything else. A control that held
  the focus sends its edit as the click takes it, naming its entry by position; a removal sent first
  would give that position, and the edit, to the next entry.
- **A control's timing is tested in real frames.** egui reports a lost focus on two frames running,
  so a control that sends on it can send twice or lose an edit, and only frames show it. The tests
  in [controls.rs](../src/editor/controls.rs) drive a headless `egui::Context` with clicks and keys
  and read what was sent (`send` collects instead of writing under `cfg(test)`).
- **Only glyphs egui bundles.** An icon or label glyph missing from egui's fonts draws as a box.
  Check a new one against `Ubuntu-Light`, `NotoEmoji-Regular` and `emoji-icon-font` in
  `epaint_default_fonts`, or look at a screenshot.

## The dock

The dock runs along the bottom of the space the spec panel leaves, and is drawn after it, which is
what keeps that panel the window's full height. Its header is the fold, a tab each for the asset
browser and the graph, and the open tab's own controls. Folded, it is its header alone, and a tab
clicked there opens it on that tab ([dock.rs](../src/editor/dock.rs)).

## The asset browser

The browser is the dock's first tab: a folder tree, a grid of tiles and the details of the tile
picked, each a panel docked inside it.

The tree is built each frame from the assets themselves: Arena's under `Arena/` by role, and each
SimReady prop under `SimReady/` by the `category` the index recorded for it. A folder whose assets a
search filters out stays in the tree with a count of zero, so the tree does not change shape as
someone types.

A tile is painted rather than laid out: it is one widget sensing clicks, and drags where it is an
object, so it can be picked up anywhere, and a label laid over it would take the pointer. Tiles are
all one size, which the slider in the browser's header sets, because the grid draws only the rows on
screen. The browser takes its pictures through a closure rather than
[thumbnails.rs](../src/editor/thumbnails.rs) itself, which is what lets the tests in
[browser.rs](../src/editor/browser.rs) drive the grid in a headless `egui::Context`.

## The spatial graph

The dock's second tab draws the spec as Arena's review GUI draws it with Mermaid: a node per id, an
edge per relation naming a reference, from its subject to it and labelled with its kind, and a
dashed edge from each object reference to its parent. A node's colours and glyph are `card::Role`'s,
the ones its card has in the panel, so a person can match the two by looking. A relation naming no
other node — a unary one, or one naming its own subject — is a chip on its subject's node. Nothing
in it knows a relation kind's name.

It reads down the way the scene stands: what a node is placed against is drawn below it, so the
anchor, the background and whatever nothing names are at the bottom. The layout is Sugiyama's
layered one, dagre's, the one Mermaid draws with, built afresh every frame from the spec; `layout`
in [graph.rs](../src/editor/graph.rs) lists its steps. A label takes a place in a row of its own
between two rows of nodes, so no label is drawn over a node or another label.

A click on a node, chip or label picks that entry, and the panel opens its card. The pick is passed
as an `Item` — a node by its id, a relation by its position, as pins keep one — which the panel
turns into the card's spec path at the start of every frame (`PanelState::pick`). A change to the
spec drops the pick: a rename or a removal can give its id or position to another entry. For
`REVEAL` seconds after the click, the card's section and the card itself are unfolded and
`Response::scroll_to_me(None)` is asked for on every frame: the card grows as it unfolds, so how far
to scroll changes until it is open, and `None` scrolls no further than the card needs. After that
the card is only outlined, until something else is picked, a click lands on the graph's background
or on nothing in the view, or the spec changes. The pick reaches the
panel a frame late, since the dock is drawn after it.

Hovering a relation in the graph draws its shape in the view, as hovering its card does. Hovering a
node lights up its object (`highlight`), which hovering the node's card does not. A relation the
view is drawing is orange in the graph too, the colour of a relation's subject there: one hovered
or pinned in the panel lights its edge or chip.

The pan and zoom are the graph's own, a `TSTransform` from its points to the pane's. Keep it off
`egui::Scene`: a scene draws text at the graph's size and scales the mesh, so at any zoom but 1:1
thin strokes disappear first, and an id like `table_top` reads as `table top`. Here text is laid out
at the size it is drawn. The wheel zooms the graph about the pointer; a scene
would pan with it.

## Keeping the camera off the panels

`PanOrbitCamera` takes any drag inside its viewport and does not know about the panels over it, so
`keep_the_camera_off_the_panel` turns it off while the pointer belongs to egui. The gate is the
union of `PointerOverPanel` — measured in `form::draw` over the spec panel and the browser's dock
both, because egui reports nothing over a docked panel — and `EguiWantsInput`, for popups, menus and
mid-drag widgets above it. It is latched while a button is held, and runs in `PostUpdate` between
`EguiPostUpdateSet::ProcessOutput` and `PanOrbitCameraSystemSet`. Each of those reasons is a doc
comment in [mod.rs](../src/editor/mod.rs).

**Check a change here in a real window.** No unit test builds the full schedule, and the failure is
silent: every drag, click and scroll reaches the camera.

**Do not turn on `bevy_panorbit_camera`'s `bevy_egui` feature** to replace the gate. Since 0.36 it
builds against the panel's `bevy_egui`, but it asks egui alone, and egui reads the pointer as off
the docked panel (`PointerOverPanel`'s doc comment says why), so a press on the panel orbits.
`EguiFocusIncludesHover` adds egui's hover test, which misses the panel the same way.

## Framing in what the panels leave

`form::draw` sets the camera's `sub_camera_view` every frame from the rect the two panels leave
(`in_the_view` in [mod.rs](../src/editor/mod.rs)). The picture is drawn as though the window were
that rect alone: centred in it, with the vertical field of view spanning its height, so a taller
dock zooms the layout out rather than covering it, and a side panel alone moves the picture without
zooming it. Picking needs nothing extra: `Camera::viewport_to_world` reads the same matrix.

Culling does. Bevy builds a camera's `Frustum` from its projection and never from
`sub_camera_view`, so it culls against a picture the window's shape. Wherever the view is wider for
its height than the window, that frustum is narrower than the picture, and what stands at the
view's edges is not drawn. `cull_to_the_picture` rebuilds the frustum from `Camera::clip_from_view`
between Bevy's `UpdateFrusta` and `CheckVisibility`.

Keep it one camera. Narrowing it with `Camera::viewport` instead needs a second camera for egui,
because `bevy_egui` sizes a context to its camera's viewport and the panel would dock inside the
space it had just taken.

## The backdrop

The window clears to `BACKDROP` ([viewer.rs](../src/viewer.rs)); `arena-render` keeps Bevy's
default. It is a flat colour because that is all `ClearColorConfig` offers.

A gradient has to be a `bevy_ui` node, and `bevy_ui`'s pass runs
`after(Core3dSystems::PostProcess)` on whichever camera owns it, so the node covers the layout.
Putting one behind costs a second `Camera2d` at `order: -1` to carry it, `ClearColorConfig::None` on
the layout's camera, and three markers it does not otherwise need: `IsDefaultUiCamera`,
`PrimaryEguiContext` and `EguiGlobalSettings::auto_create_primary_context = false`. Without that
last one `bevy_egui` marks a camera of its own, chosen by the archetype order of an `Added<Camera>`
query rather than by spawn order, and two primary contexts panic every system that draws into
egui's pass.

Keep a backdrop out of the 3D pass. Everything drawn there is tonemapped, so a backdrop built as
geometry would need its colour passed through the inverse of a curve this code does not define: an
unlit dome authored `#39414f` was drawn as `#8b94a3`, with its whole gradient flattened.
`ClearColor` is written into the target rather than shaded, and a UI node is drawn past the
tonemapper, so both are drawn exactly as authored.

## Relation marks

Hovering a relation draws its shape over the layout, and the eye toggle keeps it drawn. The shapes
are the ones Arena's loss strategies score
(`isaaclab_arena/relations/optimization/losses/relation_loss_strategies.py`), rebuilt from the
solved poses; see the module docs of [relations.rs](../src/editor/relations.rs).
Two rules there are documented at their functions: the reported box already carries `Object.scale`
(`layout::world_aabb`), and a spec's params are read with the vocabulary's defaults behind them.

`on`, `next_to`, `face_to` and the two position limits lie on the surfaces the objects stand on
([relations/marks.rs](../src/editor/relations/marks.rs)), each kind of mark with one job: a rimmed
fill is where the subject may go, a wall fading upward is a bound the loss holds, moving chevrons
show the relation's direction, and a thin gizmo line traces a mark through whatever stands on it.
The other kinds keep their gizmo lines. The subject is lit as a hovered object is, and outlined; the
reference is tinted at half strength and not traced (`Highlight::tint`). A cross marks the subject's
origin only for the kinds whose loss holds the origin itself — the position limits, `at_position`,
`not_next_to` — where an object can stand half out of a limits box and still pass. For the other
kinds the origin, seldom the box's middle, would only distract.

The marks are meshes from a pool ([shapes.rs](../src/editor/shapes.rs)), asked for every frame as
gizmos are and kept between frames, with a material per colour; so a fading chevron steps its alpha
in eighths, where a new alpha every frame would make a new material every frame. **A ray cast into
the view skips `shapes::Piece`**, or a pick or a drop lands on the mark under the pointer and not on
what it is drawn over. The marks are blended and depth-tested, held off the surface under them by
`LIFT`, so an object standing on one hides it: the gizmo traces are what show through, since
`RelationGizmos` draws over everything.

Chevrons move by `Time`, which costs nothing: the window redraws every frame anyway. A recording
(`ARENA_VIEWER_RECORD`) steps the clock a frame at a time, so it comes out the same every run, and
a screenshot (`ARENA_VIEWER_SCREENSHOT`) holds them still.

`on` is red where nothing can stand: the margin leaves nothing of the top, or the subject is wider
or deeper than what is left, as Arena's `OnRelationValidator` finds (`relations::fits`). A drop has
no subject yet, so it goes by the margin alone.

Not done yet: the marks are sized in metres, so zoomed out to a whole kitchen their strokes fall
under a pixel and only the traces are left. The trace of a `next_to` slot runs across the subject
standing in it, where only its hidden part should show. And `on` with `overlap` keeps a closed rim,
though the subject then only has to touch the support.

A number being dragged is previewed before it is sent. `PanelState::editing` holds the value and
its spec path, and `form::pending` lays it over the relation the gizmos are built from, so the
shape follows the drag while the object stays where the last solve left it. The edit goes out once,
when the drag ends. A side of a `range`, such as `position_limits_box`'s `x_limits`, is held at its
index under the param's path and sent as the whole pair, the one leaf a spec without it can take;
`controls::range` has the rest.

## Picking in the view

A click on something in the 3D view picks it as a click on its node in the graph does, through the
same `Pick`: the panel opens its card and scrolls to it, and the graph outlines its node. Hovering
lights up what a click would pick, as hovering its node does, and a double click turns the orbit
camera to it, as far off as `layout::fitting_distance` would frame it. A click on the backdrop drops
the pick, as a click on the graph's background does. All of it is [pick.rs](../src/editor/pick.rs).

What a hit stands for is `pick::picked`: of the asset whose mesh the ray hit and that asset's own
object references, the smallest box that holds the hit point, by the drop's rule (`drop::target`).
So a click on the island's top picks `island_top`, the reference, and not the kitchen whose mesh the
ray hit — a reference draws nothing of its own. The mesh decides first because a box alone cannot: a
robot placed by its stand (`placement_bbox_stand_only`) reports the stand's box, and a hit on its arm
lies in no box but the room's. Unlike a drop, a click can land on the robot.

The click travels as a `Clicked` message, which `form::draw` takes up a frame later as it takes the
graph's pick, since the view is read after the panel. The ray is cast when the pointer moves with no
button held, when a button is let go, when the wheel turns and when a new layout arrives, not every
frame. A move with a button held casts none: a drag is turning the view, not pointing at it. Whether
the pointer is the view's at all is the camera gate's own answer, `pointer_in_the_view`
([mod.rs](../src/editor/mod.rs)), so whatever press the camera would take, the pick takes too, and
neither takes one on the panels or on an asset being carried.

## Lighting up what is hovered

The hovered object is tinted and its silhouette traced ([highlight.rs](../src/editor/highlight.rs)).
The tint swaps each piece's material for a copy pulled towards the subject's orange; it is
depth-correct, so the part of an object hidden behind another stays as it was. The silhouette shows
through other objects: the lit pieces also go on a layer of their own (`MASK`), which a second
`Camera3d` under the window's camera draws into a window-sized image, and a full-window `UiMaterial`
traces that image's alpha, under the panels egui draws. So a mug inside a cabinet is traced, and the
robot's stand under the table. The background is traced alone, since the pointer rests on it
whenever it is on a wall or the floor, and an object reference, which draws nothing, keeps its box
(`relations::Painter::light`).

Two rules follow. **Any query for the view's camera filters on `PanOrbitCamera`**: there are two
`Camera3d` from the first frame the view's camera exists, the view's and the mask's, and a bare
`Single<&Camera>` stops matching, which skips its system with no message. And the highlight is
state, not a gizmo: the callers ask for it every frame (`Painter::light`, which goes on to
`Highlight::show`, or `Highlight::tint` for a tint alone), and `apply` puts back whatever was not
asked for again, so it turns off when its caller stops asking. A piece asked for in another look is
put back and lit afresh, keeping what it had before the first. The mask camera and the overlay are
off while nothing is traced.

## The menu in the view

A right click on something in the view opens a menu on what a click there would pick
([menu.rs](../src/editor/menu.rs)): its id, every relation naming it as subject or reference,
`+ relation`, and `remove` where it is an entry of a list. A row picks its entry through the same
`Clicked` a click in the view sends, and a relation's row, hovered, is drawn over the layout as
hovering its card draws it. `+ relation` writes a whole entry, so the solve after it is not spent on
a placeholder: the kind, then the reference where the kind takes one, each from a submenu, with the
required parameters filled as the panel's `+ relation` fills them (`form::relation_entry`), and an
`on` onto an object overlapping as a drop's does (`browser::on_params`).

It is egui's own menu, a `Popup` opened by hand at the pointer. `Response::context_menu` needs a
widget to hang off, and a widget sensing clicks over the view would take every press from the
camera. `secondary_clicked` is a press let go where it went down, so a right drag still pans. While
the menu is open, egui reports a popup open, `EguiWantsInput::wants_any_pointer_input` holds, and
the camera gate and the pick both leave the view alone: the layout does not move behind the menu,
and the click that closes it does nothing else. `remove` is offered only for an entry of a list; the
robot and the background are swapped, as on their cards.

## Adding an object

A click on a tile picks it. The details' add button, or a double click, adds it onto the node named
in the menu beside the button: the anchor, unless another is picked. A drag drops it onto whatever
it is let go over. Either way the add is two inserts — the object, then an `on` naming it — which
`view._serve_requests` applies in order. With nothing to stand it on, no target and no anchor, the
object goes in alone. Why an add carries an `on`, and which `on` params it
gets, is in `additions` and `on_params` in [browser.rs](../src/editor/browser.rs). The drag, and how
the target under the cursor is picked, is in [drop.rs](../src/editor/drop.rs) (module docs and
`target`).

A background or a robot is set from the details alone, with the `Set` of the registry name its
card's menu sends: its tile senses no drag, and a double click only picks it. Either replaces a
whole part of the scene, which an accidental click should not do.
