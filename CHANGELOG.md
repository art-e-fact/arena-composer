# Changelog

What changed for someone using arena-composer: the `arena-*` commands, the editor panel, the MCP
tools. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are
the wheel's, from `Cargo.toml`, and each is a GitHub Release whose notes are its section here.

## [Unreleased]

## [0.9.0] - 2026-12-17

### Changed

- Assets, relation kinds and task kinds that your own package registers are found once the package
  is installed in Arena's venv as an Arena plugin, listing its modules under the
  `isaaclab_arena.plugins` entry point, as Arena's own runners find them. The commands, the panel
  and the MCP tools load every installed plugin, with no option to set. A plugin that raises as it
  is imported stops `arena-view`, `arena-render` and `arena-resolve-layout`, and each MCP tool,
  with one line that names it, as does one that needs `isaacsim` as it loads.
- arena-composer runs on IsaacLab-Arena's `main` at 443e9508c7, on Isaac Lab 3.1, and on
  `release/0.4.0` at 0170057531, which load Arena plugins, and no longer on 0.8.0's commits, which do
  not. It requires `isaaclab_arena` 0.4: each `arena-*` command, `arena-mcp` among them, checks it
  as it starts, and refuses another version, or a venv with no Arena, with one line on stderr.
- The error for an unknown asset, relation kind or task kind holds Arena's advice to install the
  package that registers it as a plugin, with the closest registered names after it:
  `Unknown asset registry_name 'bowl_ycb'. Check the spelling. ... Did you mean 'bowl_ycb_robolab'?`.
  Where no name is close, the note about `--import` is gone.
- The `author-arena-spec` skill tells the user to install a package as an Arena plugin for an
  unknown asset of their own, and passes on a plugin that does not import.

### Removed

- `--import MODULE` on `arena-view`, `arena-render` and `arena-resolve-layout`, the environment
  variable `ARENA_COMPOSER_IMPORTS`, and `arena-composer init --import MODULE`. Install the package
  that registers your assets as an Arena plugin instead. A `bin/arena-mcp` that `init --import`
  wrote still sets the variable, which nothing reads now: delete that line.

### Fixed

- On the Arena commits 0.9.0 runs on, a robot on a stand, such as DROID, no longer comes out with no
  geometry, failing its spec with `no bounded geometry found`, on the run that downloads the robot's
  files.
- Installing arena-composer into Arena's venv no longer changes Arena's own packages, beyond the
  newer `pydantic` and `uvicorn` its MCP server needs. On Arena's `main` since 2026-12-15, it took
  `viser` down from 1.1.1 to 0.2.23, which Isaac Lab's viser visualizer does not run on. Arena is no
  longer a dependency of the package: the commands check its version instead.

## [0.8.0] - 2026-11-30

### Added

- A server can drive the editor in a browser tab as `arena-view` drives its window: the browser
  build takes the scenes after its first through `push` and hands the panel's requests to the
  page's `globalThis.arena_request`, and `view.serve` draws in any window that carries the same
  messages. When one process runs both, a solve and an MCP tool wait for each other, and two edits
  to one spec take turns rather than one writing over the other. `arena-view` itself is unchanged.
- The SimReady Central props Arena now registers by name, such as `simready_central_small_wrench`
  and `simready_central_slotted_screwdriver`, show their picture in the asset browser and are found
  by their file name.
- arena-composer runs on IsaacLab-Arena's `release/0.4.0` too, the first Arena release it runs on
  (tested at 6372cd6e4a). There a collider authored as a proxy or a guide has no box Arena places
  by, so `get_prim_tree` leaves it out and an object reference to one is refused, as before.
- A spec with no robot, which Arena's `main` now takes, resolves, renders and opens in the panel,
  which shows no robot card and the spatial graph no robot node. `describe_scene`'s `frame` then
  gives `up` alone. Neither the panel nor `set_embodiment` adds a robot to such a spec: write its
  `embodiment` into the YAML.

### Changed

- arena-composer runs on IsaacLab-Arena's `main` at 0e4283bce6 and no longer on 1a73ce1d00, where
  Arena's SimReady Central loader sat elsewhere: install it into an Arena venv at that commit, or on
  `release/0.4.0`. On `main`, reinstall Arena there too, since it moved its G1 and policy packages
  into folders of their own. `next_to` layouts differ from the ones 1a73ce1d00 solved from the same
  seed, on either Arena: it now starts the subject on the side asked for and takes any gap within
  `tolerance_m`, where it pulled the gap to `distance_m`.
- On Arena's `main`, `check_spec` asks for the `initial_pose` of the object a lift task lifts only
  for `LiftObjectTaskRL`. Arena's `main` replaced `LiftObjectTask` with a task that measures the
  object's resting height as the episode runs, so it needs none, and it can be a spec's only subtask.
- On Arena's `main`, `get_prim_tree` lists a collider authored as a proxy or a guide, which Arena
  now places by there, and an object reference to one is no longer refused. One to the prim that
  holds such colliders still is, and the line says to name the collider.
- `check_spec` says what is wrong with a bare `on` under a relation's `kind` in Arena's words:
  `YAML reads an unquoted 'on' as True; quote it: kind: 'on'`.
- A SimReady Central prop already downloaded resolves offline, from the Hugging Face cache, when
  huggingface.co cannot be reached.
- A relation on a background with `collision_mode: mesh`, `is_anchor` included, is refused by
  Arena's solve, and the `author-arena-spec` skill tells the agent to anchor an object reference to
  the background's floor or counter instead.
- The bimanual YAM, `yam_bimanual_abs_joint_pos`, new in Arena's `main`, resolves and draws as one
  arm at the middle of its rig, inside the box that holds both arms.
- A relation drawn over the layout lies on the surfaces its objects stand on, where it was lines in
  the air. What it allows is a tinted patch, rimmed where the relation bounds it and fading out
  where it leaves a side open. A bound `position_limits_box` or `position_limits_cylindrical` sets
  stands up as a glowing wall. `next_to` and `face_to` show their way as a string of chevrons
  marching toward where the relation ends. The subject is lit and ringed in orange, where it was
  boxed, and what the relation refers to is tinted aqua. The other kinds keep their lines.
- `on` is drawn in red where its subject can never fit inside the margin, as Arena's placement
  check finds: a banana on a bowl at the default 5 cm margin, say. It was drawn as if it fit.
- The descriptions of the MCP tools `search_assets`, `describe_scene`, `get_prim_tree`,
  `remove_object`, `set_embodiment`, `check_spec` and `list_kinds` open with a plainer sentence,
  which is also the tool's row in the guide's table of tools.
- The MCP tools' descriptions and the server's instructions are corrected where they said more than
  the tools do. `search_assets` finds the assets that hold every word of the query, and no longer
  mentions Isaac Cap assets, which Arena removed. `describe_scene` warns of an object only when it
  has no relation and no `initial_pose`, and its errors are Arena's own messages, so the
  instructions say to run `check_spec` first for the file and the closest names. `remove_object` is
  also refused while a CLI override names the object. `get_prim_tree` no longer says that a
  reference can name only a prim in physics or collision.
- `reindex_assets`'s description says to run it again after an upgrade moves Isaac Sim's bucket,
  since an index of the old bucket finds no props, and that its index is in the asset cache, shared
  with a viewer that uses the same cache. `describe_scene`'s names two more refusals, a local
  `usd_path` that is not there and an object reference whose prim has no box, says that a scene
  where nothing has a relation reports no `success`, and no longer mentions the KUKA-Allegro, which
  Arena removed.
- The `author-arena-spec` skill names the two position-limit relation kinds as a spec writes them,
  `position_limits_box` and `position_limits_cylindrical`. It says to anchor each surface things
  stand on, where it said to give the scene one anchor. To move an anchor that is an object
  reference, it says to move the asset the reference is part of.

### Fixed

- `reindex_assets` says why when the SimReady props cannot be listed, with no network for example.
  The agent got a bare `Error executing tool`.
- `--help` gives the asset cache's default as it is, `~/.cache/arena-composer/usd`.
- Removing an object or an object reference takes the references nested inside its references with
  it, as Arena now lets a reference's parent be an earlier reference, a cabinet's drawer say. The
  removal was refused, and an edit to a spec holding one reported the inner reference's parent as
  neither the background nor an object.
- A fresh install no longer takes huggingface-hub 2, which leaves out the `httpx` that fetching a
  SimReady Central package needs.
- An asset registered with Arena's `register_asset_factory`, a function rather than a class, is
  checked like any other: its params against the function's own, its object type and tags as it
  declares them. What it builds shows only when it is built, so a task param that asks for a class,
  such as an Openable, accepts it. Naming one stopped the checks of task params with
  `TypeError: issubclass() arg 1 must be a class` on stderr, and so did a task param naming an id of
  the wrong class, in any project that registers one.

### Removed

- `list_kinds` no longer says which kinds are `agent_ready`: Arena dropped the mark. Its own agent
  now offers a fixed list, three tasks and six relations.

## [0.7.0] - 2026-11-04

### Changed

- arena-composer runs on IsaacLab-Arena's `main` at 1a73ce1d00 and no longer on f8c3e789b2, where
  Arena's placement modules sat elsewhere: install it into an Arena venv at that commit. Layouts can
  differ from the ones f8c3e789b2 solved, from the same seed, as Arena now draws each candidate's
  seed from the spec's seed by a hash.
- `position_limits_box` takes each axis as a pair, `x_limits: [min, max]`, with `null` for an open
  side, as Arena now does, and no longer `x_min` to `z_max`: a spec still naming them is refused,
  saying which to write. Its card edits an axis as a min and a max side by side, each with its own
  × to open it again. A pair the wrong way round, or not two long, is refused naming the relation,
  where Arena's build names only the axis. One written as `position_limits`, Arena's older name for
  it, draws its shape too.
- Hovering an object in `arena-view`'s window, or its node in the graph, tints it and outlines its
  silhouette, where it drew its box. The robot lights up whole, where the box held its stand alone,
  and the outline shows through whatever stands in front. The background is outlined alone, and an
  object reference, which draws nothing of its own, keeps its box.
- A relation drawn over the layout marks its subject's origin with a + only where the relation
  places the origin itself: `position_limits_box`, `position_limits_cylindrical`, `at_position` and
  `not_next_to`. Elsewhere the mark is gone; it sat wherever the asset's origin happened to be,
  often in the middle of a table.
- After an edit, `arena-view`'s window builds only the assets the edit changed, and turning to
  another layout builds nothing: the rest is kept from the layout before, where the whole scene was
  sent and built again. For a kitchen, an edit's layout is a tenth of a megabyte rather than 90. A
  scene written with `--payload` by an earlier version no longer opens: write it again.
- `arena-render`, `render_views` and `arena-view`'s window keep a scene's textures on the GPU
  alone, with no second copy in memory: a scene with large textures, such as a humanoid's or a
  workshop's, renders in 40–50% less memory, and about a third of a second sooner.
- `arena-render`, `render_views` and `arena-view`'s window draw shadows: the sun casts them, from
  higher in the sky, so whatever stands on a table or a counter sits on it, and ambient occlusion
  darkens creases, hollows and the ground around it. The sky lights a face turned up more than one
  turned down, which gives a shape its form where the sun misses it. A scene draws about a tenth
  darker overall, most of it in the shadows. A render takes up to a fifth of a second longer, and
  about twice as long on a machine without a GPU. The viewer in a browser draws the shadows and the
  sky as well, but no ambient occlusion, which its WebGL2 lacks.

### Fixed

- An object added from the panel or by `add_object` goes to the scene when another file the task
  includes holds objects too, as every RoboLab task includes a file of the lights they all share.
  It went to that file, and so into every task including it, while its `on` went to the scene. An
  object added to a task that holds objects of its own, but nothing else of the scene, goes to the
  scene too, with its `on`.
- A background Arena spawns kinematic, as it now spawns RoboLab's `table_oak_robolab`,
  `table_black_robolab` and `table_bamboo_robolab`, is no longer warned about as falling in the sim.
- A number typed into a card's unset box, one showing —, is the number set, where it set 0.
- Isaac Sim's five replicator kitchens, the `replicator_kitchen_*` backgrounds, drew half of each
  floor, wall and ceiling darker than the other half: their normals, written one per face corner,
  were read as one per point.

## [0.6.0] - 2026-10-28

### Added

- Arena's new `align_with` relation, which lines an object's centre up with another's along one
  axis, at an offset: the panel and the view's right-click menu add and edit it, the graph draws its
  edge, and hovering it draws the plane the object's centre belongs on. `arena-resolve-layout` and
  `describe_scene` report its check where the spec uses one.
- A spec whose `external_yaml` lists several files, such as its scene and a file of settings several
  tasks share, as Arena now takes it. Arena merges them without overrides: a value is set in one
  file only, and lists of entries with an `id`, such as `objects`, join across files. An edit from
  the panel or the MCP tools goes to the file holding what it changes, each section of the panel
  names the files it is in, and `arena-view` reloads when any of them changes. A file listed twice
  is refused, as Arena refuses it.
- About 700 more SimReady props, from [SimReady Central](https://huggingface.co/datasets/nvidia/simready-assets)
  on Hugging Face: the ⟳ in the asset browser and `reindex_assets` list them beside Isaac Sim's,
  under *SimReady › Central*, and `search_assets` finds them. Each is pinned to the dataset's commit
  of the day it was listed. A prop SimReady Central knows to be more than the one rigid body Arena
  spawns is left out. The ⟳ now downloads about 830 MB of pictures where it took 170 MB, and keeps
  about 210 MB of them. Where SimReady Central cannot be listed, the ⟳ and `reindex_assets` still
  list Isaac Sim's props, keep the Central ones they had, and say so.
- A SimReady Central prop's details in the browser, and its `search_assets` hit, give the CC BY 4.0
  credit its license asks for.

### Changed

- arena-composer runs on IsaacLab-Arena's `main` at f8c3e789b2, on Isaac Lab 3.0, and no longer on
  dc77564: install it into an Arena venv at that commit. Assets draw as they did: the tiles of a
  UDIM texture, which Isaac Lab 3.0 leaves on the server, are fetched, so the GR1T2 and SimReady's
  eggplant keep their textures; and the copies of rewritten layers Isaac Lab 3.0 writes on every
  download, which piled up in the asset cache and the system's temporary folder, are made once a
  run and removed when it ends. A robot on a stand's are kept and shared between runs, a new pair
  when the server's robot or stand changes.
- A SimReady Central prop, a `usd_path` on huggingface.co, is checked by Arena's own loader and
  downloaded once, into the Hugging Face cache Arena builds it from, where it was downloaded into
  the composer's asset cache as well. A URL that loader refuses, such as one not pinned to a
  revision (`/resolve/main/`), is refused naming the object, where Arena stopped on an assert
  naming none; a `/blob/` or `hf://` URL, which Arena takes, is no longer refused as having 0
  rigid bodies.
- Layouts can differ from the ones dc77564 solved, from the same seed: Arena's overlap check turns
  each box with its object rather than enclosing it in a larger upright one, and its solver changed.
  `describe_scene`'s `bbox_min` and `bbox_max` stay the enclosing box, which the `on` and `next_to`
  checks use.
- An object whose params set `instance_name`, which Arena renamed `name`, is refused naming the
  object, and its card in the panel is marked, where Arena stopped on an assert naming none.
- A `next_to` with no `cross_position_ratio` may stand anywhere along its side, as Arena now reads
  it, and hovering one draws its gap where the object stands rather than at the side's middle.

### Removed

- `random_around_solution`, which Arena removed: a spec naming it no longer validates, and the panel
  no longer draws its shape.

## [0.5.0] - 2026-10-27

### Added

- arena-composer is on [PyPI](https://pypi.org/project/arena-composer/), and goes into Arena's venv
  with `uv pip install --python <Arena's venv>/bin/python arena-composer`, where it took downloading
  a release's wheel from GitHub.
- A click on an object in `arena-view`'s 3D view picks it, as a click on its node in the graph does:
  its card opens in the panel and its node is outlined in the graph. A click on a counter picks the
  reference to its top, the node things stand on, not the room around it. Hovering outlines what a
  click would pick, a double click brings the camera round to it, and a click on the backdrop drops
  the pick.
- A right click on an object in the 3D view opens a menu for it: the relations naming it, each drawn
  in the view while hovered and opening its card when clicked; `+ relation`, which adds one with the
  object as its subject, its kind and then its reference picked from submenus; and `remove`, for an
  object, an object set or an object reference.
- `check_spec`, and every edit, refuse a spec that Arena only refused minutes into a build, once
  Isaac Sim had started: a task param naming a node of another class than the task needs, such as an
  `OpenDoorTask` on a banana, a `PlaceUprightTask` on a bottle that is not `Placeable`, or an
  object reference without the joint param that makes it openable; a `TurnKnobTask` level the knob
  has not got; a `PickAndPlaceTask` into an articulated destination, such as a microwave; a
  `NoTask` beside other subtasks; a lift task whose object has no initial pose; and a tuple param
  short of numbers, or a range given as `[max, min]`. Each line names the entry to fix and, where
  there is one, what would do.
- They also refuse what Arena dropped without a word: a key no field reads, such as
  `openable_joint_name` beside a reference's `prim_path` rather than under its `params`, or
  `parms:`; and a name in `placer_params.enabled_checks` or `required_checks` that no check has,
  which turned that check off.
- `describe_scene` reports the world. Each asset has its box in the world, `bbox_min` and
  `bbox_max`, the one the checks use, and its `yaw_rad`. A `frame` block gives the up axis and the
  robot's forward and left. It gave only each asset's origin and size, so agents guessed a table's
  edges from an origin 0.2 m short of them, and the robot's left from a render.
  `arena-resolve-layout` gives the same boxes as `world_bbox_min` and `world_bbox_max`, beside the
  local ones.
- `describe_scene` and `arena-resolve-layout` list `warnings`: what passes every check and still
  cannot work in the sim. That is an object no relation places, which spawns at the origin; a
  relation on an anchor, which the solver ignores; the robot's origin inside an anchor's box, as on
  `table_oak_robolab`; and a background whose root is a rigid body nothing holds up, as
  `table_oak_robolab`'s is, so nothing on it settles. Each of these passed all eight samples.
- `list_kinds` says the class each task param that names an object needs, as `needs`: `Openable`
  for `OpenDoorTask`'s `openable_object`, `Turnable` for `TurnKnobTask`'s `turnable_object`,
  `EmbodimentBase`, the robot, for `LiftObjectTaskRL`'s `embodiment`, and `Asset`, any entry, for
  most. A list of ids under `other_params` says it too. It said only `node_ref`, so agents learnt
  the class from `check_spec`'s refusal.
- `arena-view`'s panel has a header that pages the view through the layouts a solve draws, one
  per env, five by default (`--samples N`), and says whether each passes the checks or which it
  fails. A page stays turned across edits, so the layout on screen moves only as far as an edit
  moves it. It drew one layout, and another took a restart with another `--seed`.
- The header's ⟳ solves again from a new random seed, and every solve after keeps it, as `--seed`
  would. The seed is shown beside it, to pass back as `--seed`.
- `arena-resolve-layout --samples N` lists every sample's layout under `layouts`, each with its
  verdict and failed checks, where it counted them.
- `arena-view`'s panel marks the card of an entry that is wrong with a ⚠, and hovering it says
  what, in `check_spec`'s words: in red what the build would refuse, such as a param a relation
  does not take, and in amber what the solve warns of, such as an object nothing places. A spec
  edited by hand is checked as an edit from the panel is. The panel heard of one only where the
  solve failed, in a toast naming no entry, and not at all where the solve passed, as it does for
  a task param naming a node of the wrong class.

### Changed

- The MCP server and the `author-arena-spec` skill have an agent render a scene more readily: when
  the user reports that something does not look as it should, when the scene description leaves it
  unsure, or to make sure an edit went as meant. It had rendered only for questions of shape or
  contact. A render is still optional, skipped when the description already answers.
- The spinner saying a solve is under way is in the panel's header, where the ⟳ is, rather than
  over the corner of the view.

- The line for a task kind that cannot be a task's only subtask, such as `GoalPoseTask`, no longer
  suggests making it one of several, which sent agents padding it with a `NoTask` that does not
  build either.
- A subtask added or switched to another kind in the panel names, in each param that takes a node,
  the first node of the class its kind needs, such as an Openable for `OpenDoorTask`, where it
  named the first node of any class, which did not build.

### Fixed

- Assets are drawn in the colours Isaac Sim draws them in, in the window, `arena-render` and
  `render_views`. Colours were read as sRGB where USD authors them linear, so every flat colour drew
  too dark. OmniPBR materials draw their texture alone rather than tinted by the colour beside it,
  which turned `dex_cube`'s yellow faces dark green and `grey_bin_robolab` dark red, and an
  untextured one starts from OmniPBR's dark grey where it drew white, as the milk jug did. A glow
  is drawn only where the material turns emission on: the office table's frame and some Lightwheel
  faucets drew salmon pink. A roughness past 1 is clamped, as Isaac Sim does, where agibot drew
  white all over.
- An asset whose USD says it is Y-up is drawn as Isaac Sim spawns it, as authored: the factory
  `peg` and `hole` lay on their side.
- Metal in Lightwheel's kitchens and other OmniPBR assets is drawn as metal, as Isaac Sim draws it:
  an ORM map's metallic and roughness count by the material's own influences, and only where it
  turns the map on. They were multiplied by its constants, usually 0 and 0.5, so stoves, sinks and
  fridges drew as grey plastic. The map's occlusion no longer darkens the colour, which drew every
  kitchen cabinet near-black, and a restyled kitchen's cabinets keep their colour, which its colour
  map, read as a normal map too, turned grey.
- The window, `arena-render` and `render_views` draw a scene about as bright as Isaac Sim draws it
  under Arena's dome light, where an object close-up came out 1.6 times brighter.
- Colour textures stored as 16-bit PNGs are drawn in the colour space their material names, where
  they drew washed out: robolab's fruit, and Lightwheel's microwaves, coffee machines and toasters.
  One that names none is read as Isaac Sim reads it, by its bit depth.
- UDIM textures, one image per tile of the UV map, are drawn: Fourier's GR1T2 and SimReady's
  eggplant, bok choy and plywood crate drew untextured.
- OmniPBR's separate metallic and roughness maps are read. A material that turns on a map it lacks
  is drawn as Isaac Sim draws it, as if the map were black: robolab's fruit are glossy.
- SimReady props' metal is drawn as metal. Their UsdPreviewSurface takes metallic and roughness from
  a map, which was multiplied by 0 and 0.5.
- A robot's metal, and the sides of things the light does not face, are drawn brighter, closer to
  Isaac Sim: the window, `arena-render` and `render_views` light a scene with a sky that metal
  reflects, in place of a flat fill that lit shaded sides at half their colour and metal dimly.
- `check_spec` says where a misspelt object or background param shows: it passes the check, and
  `describe_scene`, `arena-render` and the window stop on it seconds in, with
  `TypeError: object.__init__() takes exactly one argument`, which names neither the param nor the
  object. It said the build would find it, once Isaac Sim had started. The `author-arena-spec`
  skill's playbook says what to fix for that line.
- `arena-render`'s and `render_views`' `top`, `front` and `side` views see into a room. They leave
  out the background's pieces that stand between them and everything the spec places, and from
  above the cabinets hung over the objects too. A Replicator kitchen was drawn from all three as
  its grey outside, and a Lightwheel kitchen from the side as its outer wall.
- A background whose USD carries its own lights, such as a Replicator kitchen or the packing table,
  is lit like the others in the window, `arena-render` and `render_views`, where it was flat grey:
  those lights are not drawn, and the light that stands in for Arena's now stands in for them too.
- A check for a relation kind the spec does not use is listed in `placement.not_run`, as 0.3.0
  said it would be, where it read as passed: a spec with no `next_to` reported `next_to: true`.
- A task param typed with a project's own asset or affordance class is a node, as Arena reads it:
  the panel picks it from the spec's ids, and `list_kinds` lists it as a `node_ref`. Only Arena's
  own classes counted, so the panel had no control for it.

## [0.4.0] - 2026-10-20

### Added

- Hovering or pinning a `clutter_on` relation in the panel draws the region its subject is dropped
  from: the middle `spread` of its support's top, and `clearance_m` above that, the floor the
  subject's bottom has to clear.

### Changed

- A node's card in the editor panel wears the colour its node has in the spatial graph: a stripe
  down its left edge, a tint over the card, and its icon in white, as the graph draws it. Its
  summary, after the id, is no longer greyed out. Relations, the task and subtasks are not nodes
  and stay grey.
- arena-composer runs on IsaacLab-Arena's main branch from 2026-10-13 on (#1430; tested at
  dc77564), where Arena rewrote its history without Isaac Cap and moved the placement APIs, and no
  longer on the Arena 0.3.0 ran on. Both call themselves version 0.3.0, so the install cannot tell
  them apart. Arena's 0.3.1 release is not supported: it predates #1430.
- A spec's placement settings are its `placer_params`, as Arena now reads them: `enabled_checks`
  and `required_checks` decide what a solve checks, and `describe_scene` reports the rest in
  `placement.not_run`. A spec still on `placement_validators` is refused with Arena's line saying
  to move them.
- `--seed`, and `seed` on `describe_scene` and `render_views`, default to the spec's
  `placer_params.placement_seed`, and to 42 only where the spec has none. A seed given still wins,
  as Arena's `--placement_seed` does, and `placement.seed` says which one ran.
- `get_prim_tree` gives a relative `prim_path` under an object too, as under the background: Arena
  now expands it under the reference's parent.
- Arena's new kinds are listed and edited like the others: the `clutter_on` relation, the
  `ObjectInTask` task, and the `clutter_on_relation` check.

### Fixed

- The window, `arena-render` and `render_views` draw a robot at the joint positions it starts at,
  which Arena bounds and places it by, rather than at the pose its USD file is authored in; that
  includes an `initial_joint_pose` the spec gives a DROID or a Franka. The KUKA-Allegro stood 1.6 m
  tall where Arena had placed it folded forward, 0.84 m tall and reaching 0.57 m, so props kept
  clear of an arm the picture did not show. The GR1's forearms and the Franka's arm moved too.
- Isaac's Seattle lab table, the `table` background, is drawn where Arena solves it. Its USD
  stands its root 0.55 m along x, which the panel and `arena-render` drew and Arena's box leaves
  out, so props solved onto the table stood beside it. An asset's root now keeps only its rotation,
  as in Arena's box.
- An object reference to a prim with no default-purpose geometry, such as the Seattle table's
  `Collisions/Cube`, a proxy, is refused before the solve with a line naming the prim and the
  purpose its geometry has. Arena bounds only default-purpose geometry, and its solver stopped on
  `Non-finite solver output` for such a reference that a relation names, or on an interval assert
  for one it avoids as an obstacle.
- `get_prim_tree` no longer lists those prims, about half of a Lightwheel kitchen's, its colliders,
  which are guides.

### Removed

- Registering Isaac Cap's assets and tasks: Arena no longer has them, nor its gear insertion and
  syringe sort specs.

## [0.3.0] - 2026-10-07

### Added

- The editor panel shows the background, object sets, object references and the task — its
  description, its composition and a card per subtask — where it showed only the robot, the
  objects and the relations.
- The asset browser docks under the 3D view, as Isaac Sim's content browser does, and folds down
  to its header. A folder tree files Arena's assets by role and SimReady props by their folders on
  the bucket, each folder with how many assets match the search. The grid shows each asset's
  picture, name and how many the scene already holds, at a size the slider sets.
- A details panel beside the grid describes the asset picked: where it comes from, its registry
  name, physics type, folder, USD path (with a copy button), its tags (a click searches by one)
  and which of the scene's nodes use it.
- Backgrounds and robots are in the asset browser, and the details' button makes one the scene's.
- The details' add button stands the new object on the anchor or on any node picked beside it.
- A graph tab beside the asset browser draws the spec as Arena's review GUI does: a node per id,
  an edge per relation from its subject to what it names, and a chip for each relation that names
  no other node. A click on a node, chip or edge opens its card in the panel and scrolls to it, and
  hovering one shows it in the 3D view. Drag to pan, scroll to zoom, double-click to fit.
- arena-composer is licensed under MIT OR Apache-2.0, at your option, and the wheel says so.
- Every command registers the Isaac Cap assets and tasks Arena's own CLI registers, so its gear
  insertion and syringe sort specs open and describe, and `search_assets` and `list_kinds` find
  them. The `gear_insertion_v2` specs still name assets nothing registers.
- `--import MODULE` on `arena-view` and `arena-resolve-layout`, and `ARENA_COMPOSER_IMPORTS` for all
  three commands, import a project's own modules first, for the assets and kinds they register. A
  module that does not import, for whatever reason, is named, with where it was named.
  `arena-composer init --import MODULE` writes the variable into `bin/arena-mcp`, since an MCP
  client starts it with almost no environment.
- `check_spec`, an MCP tool that validates a spec as Arena will read it — in milliseconds, with no
  solve and no asset read — and reports what the edit tools would refuse, for after a hand edit.
- `list_kinds`, an MCP tool listing the relation and task kinds a spec can name: the params each
  takes, the ones no form edits — a tuple range, a list of ids — by type, and which Arena marks
  `agent_ready`.
- `describe_scene` and `arena-resolve-layout` report `placement.not_run`: the checks a solve did
  not run — the ones only the simulator decides, physics settling and IK reach, and the ones for
  relation kinds the spec does not use — so a dry pass reads as necessary, not sufficient.
- `samples` on `describe_scene`, and `--samples N` on `arena-resolve-layout`, solve that many
  layouts at once, as Arena draws one per reset, and report how many passed, which failed, how often
  each check failed and how many of the layouts differ. The first is still the one described. A
  scene where nothing has a relation reports every sample passed and every check in `not_run`.
- `get_prim_tree`, an MCP tool listing the prims in the background's or an object's USD that an
  object reference can name — a tabletop, a drawer — each with the `prim_path` to write, its
  physics type and, for a jointed body, its joint names. It filters by text and by type, since a
  kitchen has a thousand.
- `arena-composer init` links the `author-arena-spec` skill into `.agents/skills/` and
  `.claude/skills/`. It is the procedure an agent follows to write a spec with the MCP tools, from
  the scaffold to every sampled layout passing, with a playbook for the errors and failed checks it
  meets on the way. The link follows the install, so a new release updates it.
- `arena-composer new PATH` writes a task YAML at `PATH`, and the scene it includes, holding a
  pick-and-place that validates, solves and builds. The scene goes in the `scenes` beside a `tasks`
  directory, else beside the task.
- `arena-render SPEC...` draws specs with no window and no display: it solves each layout and
  writes a PNG per `--view` — `default`, the perspective the window opens on, and the orthographic
  `top`, `front` and `side` — as `<spec>-<view>.png` under `--out-dir`, printing each path. Several
  specs share one import of Arena. One that does not build is skipped with its reasons, the rest are
  drawn, and the run exits 1; a layout that fails placement is drawn all the same, with the checks
  it failed.

### Changed

- A refused edit and `check_spec` name the file to fix when the spec includes a scene — for a key
  neither file has, the one holding its kin, so a missing `task` is the task file's — and an asset
  name, relation or task kind, or id that nothing declares comes with the closest that do. A name
  nothing registered is close to says how to import the module that registers it, and an unquoted
  `on` says to quote it.
- Edits and `check_spec` refuse what Arena only finds when it builds the scene, after the sim has
  started: a required param a subtask, relation, embodiment, background, object or object reference
  lacks — `num_levels` on a turnable reference — and one a subtask, relation or embodiment does not
  take, with the one probably meant; most objects and backgrounds take any param, so a misspelt one
  there still reaches the build. An id in a list param, `pick_up_object_list` among them, that the
  spec does not declare; an object reference with no `prim_path`, or an affordance on one that is
  not an articulation; and an `env_cfg_override` Arena would refuse, a field under `sim` its physics
  backend lacks among it. A spec that already has one is still edited.
- So is an atomic task whose kind takes no description, which Arena passes every atomic task:
  `NoTask`, `LiftObjectTask`, `SortMultiObjectTask`, `GoalPoseTask` and two more build only as one
  of several subtasks, and stopped the sim with a `TypeError` as it started.
- So is a param Arena passes itself — a relation's reference, as `parent` for `on`, or an atomic
  task's `task_description` — which the build would get twice.
- `check_spec` and a refused edit list a duplicate id, a duplicate `cli_override_specs` arg and a
  `task.composition` that does not fit its subtask count beside the spec's other problems, each at
  the entry to fix, where Arena reports them only once every other problem is fixed, and stops at
  the first. A rename to an id in use is refused on a spec with other problems too, where it merged
  the two entries.
- An edit replaces each file it changes whole, where it wrote into it, so `arena-view`, Arena or
  an editor never reads half a file. A write that fails, a full disk, is a refusal.
- `describe_scene` and `render_views` report progress every ten seconds while a solve, a download
  or a render runs, where a long one looked frozen.
- The MCP tools that write nothing — `search_assets`, `describe_scene`, `render_views`, `check_spec`,
  `list_kinds`, `get_prim_tree` — declare themselves read-only, so a client may run them without
  asking.
- `arena-mcp` answers its handshake about two seconds sooner: Arena's solver is imported by the first
  tool that needs it, not at start.
- Every entry in the editor panel is a card, after Blender's modifier stack: it folds, its header
  names it, and its × removes it. A folded card sums up its entry beside the name, and an object's
  card shows its asset's picture.
- An id is renamed by typing into its card's header, where it took a double-click on the name.
- Renaming the robot's or the background's id renames the relations and task params naming it too,
  as renaming an object does.
- Switching the background's asset drops the params the new one does not take, as switching the
  robot does.
- Adding a second subtask to an `atomic` task makes it `sequential`, and removing back down to one
  makes it `atomic`, so the task stays valid at each step.
- A click on an asset in the browser picks it and shows its details, where it added it. A double
  click adds it, and a drag onto the layout still does.
- The 3D view is framed in what the panels leave, as a window that size would be: a taller asset
  browser zooms the layout out rather than covering it.
- The status line moved to the top-left corner, above the asset browser.
- Errors — a refused edit, a spec that will not build, a failed reindex — pop up in the bottom-right
  corner of the 3D view, where they were lines at the top of the panel. Each stays until its × is
  clicked, and its text can be selected or taken whole with its copy button.
- The panel no longer opens with the environment's name; the window's title carries it.
- `render_views` reports its two steps — resolving the spec, drawing the views — as MCP progress
  notifications, which reach a client that asked for progress on the call. They went out as log
  messages, which the protocol has deprecated: a current client receives none unless it opts in per
  request, and the SDK warned on every one.

### Removed

- The `bin/arena-mcp` that `arena-composer init` writes no longer accepts the Isaac Sim EULA for
  you by exporting `OMNI_KIT_ACCEPT_EULA`: none of the `arena-*` commands start Isaac Sim, so none
  need it. A launcher written before keeps the lines until it is deleted and `init` runs again.

### Fixed

- An edit on a spec that is already broken is refused only for the problems it introduces, and
  reports what was wrong before as `remaining_errors` — on the refusal, and on the edit that landed;
  `arena-view` prints it on stderr for an edit from the panel. Adding the first of two objects a
  task names no longer deadlocks on the second, from the panel or from `add_object`. An edit that
  makes a pair read again — a hand edit left a key in both files — lands, with all that is wrong as
  `remaining_errors`; and of two entries wrong the same way, the refusal names the one the edit
  touched.
- Renaming an id carries it into every slot Arena checks — an object reference's `parent_id`, a CLI
  override's target, a task param that lists ids — and into the prim path of a reference inside a
  renamed object, where the spec went on naming the old id and stopped loading.
- Removing an object, from its card, the MCP tool or `apply`, also removes the object references
  inside it and their relations, where it left them dangling and the edit was refused.
- Removing the last entry of a list that holds a comment no longer writes a file that does not
  parse.
- A small float an edit writes, `0.00001`, goes out as `1.0e-05`, which Arena reads as a number.
  It went out as `1e-05`, which Arena reads as a string.
- A spec listing a light or a ground plane as an object resolves, in `arena-view`,
  `arena-resolve-layout` and the MCP tools, where it was refused: the asset stays where it is
  configured, out of placement as in the sim, and is drawn as nothing. A relation naming one is
  refused with its index. A spec's own light lights the window as the light Arena injects does.
- A number typed into the editor panel was saved even when escaped from, and saved twice when
  entered.
- The status line drew its separators as boxes.
- `arena-view` no longer exits at startup when api.lightwheel.net cannot be reached, and starts
  about seven seconds sooner when it can; `arena-mcp`'s first `search_assets` gets the same. A spec
  that places one of Arena's Lightwheel assets still needs the network to build.
- 70 of the 100 Lightwheel kitchen backgrounds, `lightwheel_kitchen_l_shaped_coastal` among them,
  build: `arena-view`, `arena-resolve-layout --payload` and `arena-mcp`'s `render_views` failed on
  them with `Singular matrix`.
- Picking a SimReady prop in the asset browser no longer squeezes the grid of tiles down to a
  column: the details beside it widened to fit the prop's folder on one line, and now wrap it.
- A change to the spec on disk that Arena cannot build — a hand edit, or an agent's — shows why as
  a toast in `arena-view`, as a refused edit from the panel does, where the window used to keep the
  last layout without a word. The form follows the file where it still reads.
- An edit from the editor panel is solved once, where `arena-view` solved it again when it noticed
  the write on disk. Solves no longer overlap either, so one from an older version of the file can
  no longer land last and stay drawn.
- A change to the spec made while `arena-view` was still solving its first layout is solved once
  the window is up, where it used to go unnoticed until the next change.
- An edit from the editor panel on a spec that no longer parses — a `task: [` left by a hand edit —
  is refused with the reason as a toast, where it used to end the loop serving the panel: every
  edit and reindex after it in that `arena-view` session went unanswered.
- The MCP edit tools — `add_object`, `remove_object`, `set_embodiment` — answer a spec that does
  not parse with `{"ok": false, "errors": [...]}` naming the file and the line, where the client
  saw only `Error executing tool`. `arena-resolve-layout` and `arena-view`'s toast name the file
  in that error too.
- The MCP tools' other refusals reach the agent again — no spec at the path, a scene passed where
  the task was asked for, an unknown view, a spec that does not read, validate or build, a render
  that logged an error — where the client saw only `Error executing tool`: the `mcp` SDK withholds
  the message of any exception but its own `ToolError`. `describe_scene` answers a spec that does
  not build as a refused edit does, `{"ok": false, "errors": [...]}`; `render_views` fails with the
  same lines.
- Two MCP tool calls at once no longer write the solver's output into the protocol stream, or
  refuse a valid spec with `Unknown task kind` on a server's first calls: the server runs one tool
  at a time.
- `add_object` and `remove_object` answer a spec a hand edit left misshapen — `embodiment: null`,
  a `relations` that is not a list — with a refusal, where the agent got a bare
  `Error executing tool`.
- Lightwheel kitchens with the marble countertop, such as the ones
  `kitchen_bench_lightwheel_open_microwave` and `kitchen_bench_lightwheel_pick_and_place` use, draw
  their counters, and `arena-render` and `render_views` no longer fail on them: the texture is a
  16-bit greyscale image, which the renderer could not sample.
- Fourier's GR1 humanoid (`gr1`, `gr1_joint`, `gr1_pink`) is shaded smooth, as Isaac Sim shows it,
  where it drew in blocky light and dark patches: a mesh that authors no normals and is a
  subdivision surface, USD's default, gets smooth ones. Its textures are still not drawn.
- The window and the renders frame what is drawn, where a background's light, stray vertices or
  ground plane shrank the scene to a speck in a large dark frame: the replicator kitchens, galileo
  and packing_table among them. A spec that stands objects on packing_table or galileo as a whole
  still has Arena place them hundreds of metres away, and the frame takes them in.

## [0.2.0] - 2026-09-28

### Added

- Pick the robot in the editor panel, from the registered embodiments, and over MCP with
  `set_embodiment`. The robot's id stays, and the params the new one does not take are dropped.

### Fixed

- A spec naming something other than a robot as its embodiment is refused when edited, rather than
  failing when the scene is built.

## [0.1.0] - 2026-09-27

### Added

- The first release on its own: `arena-view`, `arena-resolve-layout`, `arena-mcp` and
  `arena-composer init`, as a manylinux wheel attached to the GitHub Release.

[Unreleased]: https://github.com/art-e-fact/arena-composer/compare/v0.9.0...HEAD
[0.9.0]: https://github.com/art-e-fact/arena-composer/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/art-e-fact/arena-composer/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/art-e-fact/arena-composer/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/art-e-fact/arena-composer/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/art-e-fact/arena-composer/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/art-e-fact/arena-composer/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/art-e-fact/arena-composer/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/art-e-fact/arena-composer/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/art-e-fact/arena-composer/releases/tag/v0.1.0
