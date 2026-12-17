"""Structured edits to a spec and its included scene.

Everything here goes through the real validator: what makes these edits worth a
tool rather than a text edit is that they are checked, so a test that stubs the
check tests the uninteresting half.
"""

from __future__ import annotations

import re
import sys
import threading
import time
from pathlib import Path

import pytest
import yaml

from arena_composer import spec_edit

# Real registered names, because Arena validates both against live registries.
TABLE = "maple_table_robolab"
TASK = """\
# a comment that has to survive
env_name: banana_in_bowl
external_yaml: ../scenes/scene.yaml
task:
  composition: atomic
  description: pick up the banana and place it in the bowl
  subtasks:
  - kind: PickAndPlaceTask
    params:
      pick_up_object: banana
      destination_location: bowl
      background_scene: maple_table_robolab
"""
SCENE = f"""\
embodiment:
  id: droid
  registry_name: droid_abs_joint_pos
  params: {{}}
background:
  id: {TABLE}
  registry_name: {TABLE}
  params: {{}}
objects:
- id: banana
  registry_name: banana_ycb_robolab
  params: {{}}
- id: bowl
  registry_name: bowl_ycb_robolab
  params: {{}}
- id: distractor
  registry_name: apple_02_objaverse_robolab
  params: {{}}
relations:
- kind: is_anchor
  subject: {TABLE}
  reference: null
  params: {{}}
- kind: 'on'
  subject: banana
  reference: {TABLE}
  params: {{}}
- kind: 'on'
  subject: distractor
  reference: {TABLE}
  params: {{}}
"""


@pytest.fixture
def spec(tmp_path: Path) -> Path:
    """A task spec and the scene it includes, laid out in sibling directories."""
    (tmp_path / "tasks").mkdir()
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes" / "scene.yaml").write_text(SCENE)
    path = tmp_path / "tasks" / "task.yaml"
    path.write_text(TASK)
    return path


def scene_of(spec: Path) -> Path:
    return spec.parent.parent / "scenes" / "scene.yaml"


def test_an_object_is_written_to_the_file_that_owns_objects(spec: Path):
    """`objects` lives in the scene, so that is the file an object goes in —
    not the spec the edit was addressed to."""
    result = spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE)
    assert result.ok, result.errors
    assert result.wrote == [str(scene_of(spec))]
    assert spec.read_text() == TASK, "the task spec was rewritten for a scene edit"

    scene = yaml.safe_load(scene_of(spec).read_text())
    assert [obj["id"] for obj in scene["objects"]] == ["banana", "bowl", "distractor", "apple"]


def test_an_added_on_relation_survives_a_pyyaml_reload(spec: Path):
    """Arena reads these files with PyYAML, i.e. YAML 1.1, where a bare `on` is
    the boolean true. The `on` relation kind has to come back a string."""
    assert spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE).ok

    relations = yaml.safe_load(scene_of(spec).read_text())["relations"]
    added = relations[-1]
    assert added["kind"] == "on", f"read back as {added['kind']!r}"
    assert (added["subject"], added["reference"]) == ("apple", TABLE)


def test_an_object_without_a_surface_is_added_unplaced(spec: Path):
    """No `on` means no relation: the object exists but takes no part in
    placement."""
    assert spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab").ok

    scene = yaml.safe_load(scene_of(spec).read_text())
    assert "apple" in [obj["id"] for obj in scene["objects"]]
    assert not [r for r in scene["relations"] if r["subject"] == "apple"]


def test_removing_an_object_takes_its_relations_with_it(spec: Path):
    """A relation naming a missing asset stops the spec loading at all, so the
    two have to go together."""
    result = spec_edit.remove_object(spec, "distractor")
    assert result.ok, result.errors

    scene = yaml.safe_load(scene_of(spec).read_text())
    assert [obj["id"] for obj in scene["objects"]] == ["banana", "bowl"]
    assert not [r for r in scene["relations"] if "distractor" in (r["subject"], r["reference"])]


def test_removing_an_object_a_task_needs_is_refused(spec: Path):
    """The task still names `banana`, and what to do about that is a decision
    about the task — so the edit stops rather than guessing."""
    before = (spec.read_text(), scene_of(spec).read_text())
    result = spec_edit.remove_object(spec, "banana")

    assert not result.ok
    assert any("banana" in error for error in result.errors), result.errors
    assert (spec.read_text(), scene_of(spec).read_text()) == before, "a refused edit wrote anyway"


def test_an_edit_on_a_broken_spec_is_refused_only_for_what_it_introduces(spec: Path):
    """The deadlock this exists for: a task naming two objects the scene lacks.
    Arena's cross-reference check asserts and stops at the first, so adding
    `apple` surfaces `basket` — which a before/after diff of Arena's lines
    reads as a new error, and the spec can never be repaired. Comparing the
    dangling slots this module finds instead, adding `apple` lands with
    `basket` as what remains, and adding `basket` finishes the job."""
    spec.write_text(TASK.replace("pick_up_object: banana", "pick_up_object: apple").replace("destination_location: bowl", "destination_location: basket"))
    assert not spec_edit.check(spec).ok

    result = spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE)
    assert result.ok, result.errors
    assert result.remaining_errors and all("basket" in line for line in result.remaining_errors), result.remaining_errors
    assert not any("apple" in line for line in result.remaining_errors), result.remaining_errors

    result = spec_edit.add_object(spec, "basket", "bowl_ycb_robolab", on=TABLE)
    assert result.ok and result.remaining_errors == [], result
    assert spec_edit.check(spec).ok


def test_what_an_edit_introduces_is_told_apart_from_what_was_wrong(spec: Path):
    """A refusal on a broken spec names only the new problem, and still reports
    the old one beside it, so the agent sees both without the one blocking
    the other."""
    spec.write_text(TASK.replace("pick_up_object: banana", "pick_up_object: apple"))
    before = scene_of(spec).read_text()

    result = spec_edit.add_object(spec, "can", "simready_usd_object", on=TABLE)
    assert not result.ok
    assert len(result.errors) == 1 and "usd_path" in result.errors[0], result.errors
    assert result.remaining_errors and "apple" in result.remaining_errors[0], result.remaining_errors
    assert scene_of(spec).read_text() == before, "a refused edit wrote anyway"


def test_a_second_entry_wrong_the_same_way_is_still_new(spec: Path):
    """Errors are compared as multisets with list indices normalised: a relation
    inserted above an already-dangling one must not make the old one read as
    new, and a new relation naming the same missing id must."""
    ghost = {"kind": "next_to", "subject": "banana", "reference": "ghost", "params": {"side": "positive_y"}}
    scene_of(spec).write_text(
        SCENE + "- kind: next_to\n  subject: banana\n  reference: ghost\n  params:\n    side: positive_y\n"
    )

    result = spec_edit.apply(spec, "insert", ["relations"], ghost)
    assert not result.ok
    assert result.errors == ["../scenes/scene.yaml: relations.4.reference: 'ghost' is not an id this spec declares"], result.errors

    result = spec_edit.apply(spec, "set", ["relations", 1, "params", "clearance_m"], 0.03)
    assert result.ok, result.errors
    assert result.remaining_errors == ["../scenes/scene.yaml: relations.3.reference: 'ghost' is not an id this spec declares"], result.remaining_errors

    result = spec_edit.apply(spec, "set", ["objects", 0, "params", "probe"], {"id": "x"})
    assert result.ok and len(result.remaining_errors) == 1, result


def test_a_good_spec_is_refused_for_anything_wrong_after(spec: Path):
    """Nothing to compare against: Arena's own lines come back as they are."""
    ghost = {"kind": "next_to", "subject": "banana", "reference": "ghost", "params": {"side": "positive_y"}}
    result = spec_edit.apply(spec, "insert", ["relations"], ghost)
    assert not result.ok and result.remaining_errors == []
    assert any("ghost" in line for line in result.errors), result.errors


def test_a_refusal_names_the_entry_the_edit_touched(spec: Path):
    """Two slots dangling on the same id read the same once their indices are
    normalised, and the refusal named the later one — the old entry, when the
    edit set the earlier. The edit's own path breaks the tie."""
    scene_of(spec).write_text(
        SCENE + "- kind: next_to\n  subject: banana\n  reference: ghost\n  params:\n    side: positive_y\n"
    )
    result = spec_edit.apply(spec, "set", ["relations", 1, "reference"], "ghost")
    assert result.errors == ["../scenes/scene.yaml: relations.1.reference: 'ghost' is not an id this spec declares"], result.errors
    assert result.remaining_errors == ["../scenes/scene.yaml: relations.3.reference: 'ghost' is not an id this spec declares"], result.remaining_errors


def test_a_fix_that_uncovers_what_arena_asserts_later_is_not_blamed_for_it(spec: Path):
    """Arena's duplicate-id assert runs only once every field is right, so
    fixing a misspelt asset name surfaced the duplicate as if the fix had
    introduced it, and `check` never showed it. Computed here, both show up
    front, and the fix lands with the duplicate as what remains."""
    second = "- id: banana\n  registry_name: apple_01_objaverse_robolab\n  params: {}\n"
    scene_of(spec).write_text(SCENE.replace("apple_02", "aple_02").replace("relations:", second + "relations:"))
    duplicate = "../scenes/scene.yaml: objects.3.id: 'banana' is already the id of objects.0"
    errors = spec_edit.check(spec).errors
    assert len(errors) == 2 and duplicate in errors, errors

    result = spec_edit.apply(spec, "set", ["objects", 2, "registry_name"], "apple_02_objaverse_robolab")
    assert result.ok and result.remaining_errors == [duplicate], result
    # Which `banana` the relations and the task mean is the author's call,
    # so a duplicate is renamed by hand.
    assert broken(spec, "- id: banana\n  registry_name: apple_01", "- id: plantain\n  registry_name: apple_01") == []


def test_check_lists_what_arena_asserts_only_once_every_field_is_right(spec: Path):
    """A duplicate CLI arg and a composition that does not fit its subtasks,
    beside the field error that hid the first and would have hidden the
    duplicate id behind the second — each at the entry to fix, and in place
    of Arena's own line where it did report one."""
    overrides = "cli_override_specs:\n- arg: robot\n  target_node_id: droid\n- arg: robot\n  target_node_id: bowl\n"
    spec.write_text(TASK.replace("composition: atomic", "composition: sequential").replace("external_yaml", overrides + "external_yaml"))
    errors = broken(spec, "apple_02", "aple_02")
    assert [line for line in errors if "aple_02" not in line] == [
        "task.yaml: cli_override_specs.1.arg: 'robot' is already the arg of cli_override_specs.0",
        "task.yaml: task.composition: 'sequential' holds at least two subtasks; this task has 1, so use atomic",
    ], errors


def test_a_rename_onto_an_id_in_use_is_refused_on_a_broken_spec_too(spec: Path):
    """Arena's duplicate-id assert is skipped while any field is wrong, and the
    rename carried every slot naming the old id over to the other entry: two
    objects merged into one, and renaming back could not part them."""
    broken(spec, "apple_02", "aple_02")
    before = scene_of(spec).read_text()
    result = spec_edit.apply(spec, "set", ["objects", 0, "id"], "bowl")
    assert not result.ok and "already used" in result.errors[0], result
    assert scene_of(spec).read_text() == before


def test_an_edit_that_makes_the_pair_read_lands_with_the_rest_remaining(spec: Path):
    """A value in both files is Arena's to refuse — relations have no id, so
    two lists of them do not join — so there was no before to compare with,
    and every edit was refused for what was wrong already — the fix for the
    other problem first too. The edit that makes the pair read lands, with
    all that is wrong as what remains; and `add_object` answers such a pair
    with a refusal, not a crash."""
    broken(spec, "pick_up_object: banana", "pick_up_object: plantain", file=spec)
    spec.write_text(spec.read_text() + "relations: []\n")
    assert "Conflicting env graph spec value at 'relations'" in spec_edit.check(spec).errors[0]
    refused = spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab").errors[0]
    assert "Conflicting env graph spec value at 'relations'" in refused

    result = spec_edit.apply(spec, "remove", ["relations"])
    assert result.ok and result.wrote == [str(spec)], result
    assert result.remaining_errors and "plantain" in result.remaining_errors[0], result


def test_an_unregistered_asset_is_refused(spec: Path):
    before = scene_of(spec).read_text()
    result = spec_edit.add_object(spec, "apple", "not_a_real_asset", on=TABLE)

    assert not result.ok
    assert any("not_a_real_asset" in error for error in result.errors), result.errors
    assert scene_of(spec).read_text() == before


def test_a_duplicate_id_is_refused(spec: Path):
    result = spec_edit.add_object(spec, "banana", "apple_01_objaverse_robolab", on=TABLE)
    assert not result.ok
    assert "banana" in result.errors[0]


def test_an_unknown_surface_is_refused_naming_what_there_is(spec: Path):
    result = spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on="sideboard")
    assert not result.ok
    # The ids it could have used are the useful half of the message.
    assert "bowl" in result.errors[0] and "sideboard" in result.errors[0]


def test_an_edit_leaves_the_rest_of_the_file_alone(spec: Path):
    """Comments, key order and quoting are why this uses a round-trip parser at
    all: an agent's edit has to leave a file a human still wants to read."""
    assert spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE).ok

    added = scene_of(spec).read_text()
    assert added.startswith(SCENE.split("objects:")[0]), "the untouched prefix changed"
    # `reference: null` is authored, and ruamel writes None as an empty value
    # unless told otherwise.
    assert added.count("reference: null") == 1
    assert spec.read_text().startswith("# a comment that has to survive")


def test_a_spec_without_an_include_edits_itself(tmp_path: Path):
    """One file holding everything is still a spec; the owner of `objects` is
    then the spec itself."""
    path = tmp_path / "solo.yaml"
    path.write_text(TASK.replace("external_yaml: ../scenes/scene.yaml\n", "") + SCENE)

    result = spec_edit.add_object(path, "apple", "apple_01_objaverse_robolab", on=TABLE)
    assert result.ok, result.errors
    assert result.wrote == [str(path)]
    assert "apple" in [obj["id"] for obj in yaml.safe_load(path.read_text())["objects"]]


def split(spec: Path) -> Path:
    """`spec` including a second file beside its scene, which holds the
    placer's settings and the last of the scene's objects, as Arena merges a
    list include: the objects joined in file order, after the scene's."""
    defaults = spec.parent.parent / "defaults.yaml"
    defaults.write_text("placer_params:\n  max_placement_attempts: 4\nobjects:\n- id: distractor\n"
                        "  registry_name: apple_02_objaverse_robolab\n  params: {}\n")
    scene_of(spec).write_text(SCENE.replace(
        "- id: distractor\n  registry_name: apple_02_objaverse_robolab\n  params: {}\n", ""))
    spec.write_text(TASK.replace("external_yaml: ../scenes/scene.yaml", "external_yaml:\n- ../scenes/scene.yaml\n- ../defaults.yaml"))
    assert spec_edit.check(spec).ok, spec_edit.check(spec).errors
    return defaults


def test_an_edit_lands_in_whichever_included_file_holds_it(spec: Path):
    """An index into objects joined across files names one entry, renumbered
    within the file holding it; a removal and a rename reach every file."""
    defaults = split(spec)
    from arena_composer.payload import _owners

    owners = _owners(str(spec))
    assert (owners["objects"], owners["placer_params"], owners["task"]) == ("scene.yaml + defaults.yaml", "defaults.yaml", "task")

    result = spec_edit.apply(spec, "set", ["objects", 2, "params", "scale"], [2.0, 2.0, 2.0])
    assert result.ok and result.wrote == [str(defaults)], result
    assert yaml.safe_load(defaults.read_text())["objects"][0]["params"] == {"scale": [2.0, 2.0, 2.0]}

    assert spec_edit.apply(spec, "set", ["placer_params", "max_placement_attempts"], 6).wrote == [str(defaults)]

    result = spec_edit.apply(spec, "set", ["objects", 2, "id"], "apple")
    assert result.ok and set(result.wrote) == {str(defaults), str(scene_of(spec))}, result
    assert "subject: apple" in scene_of(spec).read_text()

    result = spec_edit.remove_object(spec, "apple")
    assert result.ok and set(result.wrote) == {str(defaults), str(scene_of(spec))}, result
    assert yaml.safe_load(defaults.read_text())["objects"] == []
    assert "apple" not in scene_of(spec).read_text()


def lit(spec: Path, where: str) -> Path:
    """`spec` with a light beside its scene's objects: in a file of settings
    every task shares, included after the scene, as RoboLab's tasks have
    theirs, or in the task itself. Returns the file holding the light."""
    light = "objects:\n- id: light\n  registry_name: light\n  params:\n    intensity: 500.0\n"
    if where == "task":
        spec.write_text(TASK + light)
        return spec
    defaults = spec.parent.parent / "defaults.yaml"
    defaults.write_text("env_cfg_override:\n  sim:\n    physics:\n      max_position_iteration_count: 32\n" + light)
    spec.write_text(TASK.replace("external_yaml: ../scenes/scene.yaml", "external_yaml:\n- ../scenes/scene.yaml\n- ../defaults.yaml"))
    return defaults


@pytest.mark.parametrize("where", ["include", "task"])
def test_a_new_object_goes_to_its_scene_and_not_beside_a_light(spec: Path, where: str):
    """Every RoboLab task includes its scene, then a file of the settings they
    all share, which holds their lights: both hold `objects`. A new object
    went to the last of them, into every task, and its `on` to the scene. It
    goes to the scene with its `on`, from the panel's insert as from
    `add_object`; and from a task holding a light of its own too, since the
    `on` can go nowhere else."""
    held = lit(spec, where)
    assert spec_edit.check(spec).ok, spec_edit.check(spec).errors
    before = held.read_text()

    result = spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE)
    assert result.ok and result.wrote == [str(scene_of(spec))], result
    pear = {"id": "pear", "registry_name": "apple_02_objaverse_robolab", "params": {}}
    result = spec_edit.apply(spec, "insert", ["objects"], pear)
    assert result.ok and result.wrote == [str(scene_of(spec))], result
    assert held.read_text() == before
    merged = spec_edit.SpecFiles(spec).merged()
    assert [obj["id"] for obj in merged["objects"]] == ["banana", "bowl", "distractor", "apple", "pear", "light"]


def test_an_object_added_ahead_of_another_files_is_named_by_its_index(spec: Path):
    """The new object joins the list ahead of the light, not at its end: a
    refusal tells it from an older entry wrong the same way by that index."""
    lit(spec, "include")
    broken(spec, "apple_02", "aple_02")
    result = spec_edit.add_object(spec, "pear", "aple_02_objaverse_robolab", on=TABLE)
    assert not result.ok
    assert result.errors[0].startswith("../scenes/scene.yaml: objects.3.registry_name:"), result.errors
    assert result.remaining_errors[0].startswith("../scenes/scene.yaml: objects.2.registry_name:"), result


def test_a_line_names_the_included_file_holding_what_it_is_about(spec: Path):
    defaults = split(spec)
    assert broken(spec, "apple_02_objaverse_robolab", "apple_02_objaverse", file=defaults)[0].startswith(
        "../defaults.yaml: objects.2.registry_name: Unknown asset registry_name 'apple_02_objaverse'"
    )


def test_a_line_about_what_files_join_names_the_file_holding_it(spec: Path):
    """An object reference names its entry, in whichever file holds it, and a task's line its
    subtasks, which a task merged key by key can hold apart from the rest of it."""
    defaults = split(spec)
    scene_of(spec).write_text(scene_of(spec).read_text() + REFERENCES.split("- id: distractor_top")[0])
    defaults.write_text(defaults.read_text() + "object_references:\n- id" + REFERENCES.split("- id")[2])
    assert broken(spec, "parent_id: maple_table_robolab", "parent_id: nothing")[0].startswith(
        "../scenes/scene.yaml: Object reference 'table_top' references invalid parent 'nothing'"
    )
    broken(spec, "parent_id: nothing", "parent_id: maple_table_robolab")

    subtasks = TASK[TASK.index("  subtasks:") :]
    spec.write_text(TASK.replace(subtasks, "").replace(
        "external_yaml: ../scenes/scene.yaml", "external_yaml:\n- ../scenes/scene.yaml\n- ../defaults.yaml"))
    defaults.write_text(defaults.read_text() + "task:\n" + subtasks)
    assert spec_edit.check(spec).ok, spec_edit.check(spec).errors
    assert broken(spec, "pick_up_object: banana", "pick_up_object: banan", file=defaults)[0].startswith(
        "../defaults.yaml: Task 'PickAndPlaceTask' param 'pick_up_object' references unknown node 'banan'"
    )


def test_a_file_included_twice_is_refused_as_arena_refuses_it(spec: Path):
    """Arena merges each file the include lists, so one listed twice, however spelled, conflicts
    with itself."""
    from isaaclab_arena.environment_spec.arena_env_graph_spec import ArenaEnvGraphSpec

    twice = "external_yaml:\n- ../scenes/scene.yaml\n- ../tasks/../scenes/scene.yaml"
    spec.write_text(TASK.replace("external_yaml: ../scenes/scene.yaml", twice))
    with pytest.raises(ValueError, match="Conflicting"):
        ArenaEnvGraphSpec.from_yaml(spec)
    result = spec_edit.check(spec)
    assert not result.ok and "twice" in result.errors[0], result.errors


def test_an_object_naming_itself_as_arena_did_is_told_of_the_rename(spec: Path):
    """An object's `instance_name` is now `name`; a library background is passed its `name` by
    Arena, so neither spelling belongs in its params."""
    assert broken(spec, "registry_name: bowl_ycb_robolab\n  params: {}", "registry_name: bowl_ycb_robolab\n"
                  "  params: {instance_name: bowl}") == [
        "../scenes/scene.yaml: objects.1.params.instance_name: Arena renamed it to 'name'"
    ]
    scene_of(spec).write_text(SCENE)
    for key in ("name", "instance_name"):
        assert broken(spec, f"registry_name: {TABLE}\n  params: {{}}", f"registry_name: {TABLE}\n"
                      f"  params: {{{key}: top}}") == [
            f"../scenes/scene.yaml: background.params.{key}: Arena passes {TABLE} its 'name' itself; remove it"
        ]
        scene_of(spec).write_text(SCENE)


def test_check_judges_the_bytes_on_disk_and_writes_nothing(spec: Path):
    """The check an edit passes before it lands, on the files as they are: a
    bare `on` left by a hand edit is the boolean true under YAML 1.1, which
    the in-memory document would not show. Nothing is written either way."""
    assert spec_edit.check(spec) == spec_edit.Result(ok=True)

    scene_of(spec).write_text(SCENE.replace("kind: 'on'", "kind: on", 1))
    before = spec.read_text(), scene_of(spec).read_text()
    result = spec_edit.check(spec)
    assert not result.ok
    assert any("relations.1.kind" in error and "quote it" in error for error in result.errors), result.errors
    assert (spec.read_text(), scene_of(spec).read_text()) == before


def test_check_names_what_a_pair_is_short_of(spec: Path):
    """Three ways a hand edit leaves a spec: a task param naming nothing, a
    scene that does not parse, an include that is not there. Each comes back
    as a result naming the file or the id, never as an exception."""
    spec.write_text(TASK.replace("pick_up_object: banana", "pick_up_object: plantain"))
    assert any("plantain" in error for error in spec_edit.check(spec).errors)

    scene_of(spec).write_text("objects: [\n")
    result = spec_edit.check(spec)
    assert not result.ok and "scene.yaml" in result.errors[0], result.errors

    spec.write_text(TASK.replace("scene.yaml", "gone.yaml"))
    result = spec_edit.check(spec)
    assert not result.ok and "gone.yaml" in result.errors[0], result.errors


def test_a_scene_is_refused_with_a_regex_that_finds_its_task(spec: Path):
    with pytest.raises(ValueError) as refused:
        spec_edit.check_entry(scene_of(spec))
    pattern = str(refused.value).rsplit(maxsplit=1)[-1]

    assert re.search(pattern, spec.read_text())
    assert not re.search(pattern, spec.read_text().replace("scene.yaml", "other_scene.yaml"))
    # An item of a list of includes, block or flow.
    assert re.search(pattern, "external_yaml:\n- ../defaults.yaml\n- ../scenes/scene.yaml\n")
    assert re.search(pattern, "external_yaml: [defaults.yaml, scene.yaml]")
    assert not re.search(pattern, "external_yaml: [defaults.yaml, other_scene.yaml]")
    spec_edit.check_entry(spec)


LONG_DESCRIPTION = "pick up the banana and place it in the bowl, then pick up the apple and put it on the plate"


def test_a_long_description_is_not_refolded(spec: Path):
    """ruamel wraps at 80 columns unless told otherwise, and would refold every
    description longer than that — with a trailing space at the break — the
    first time an edit passed over the file."""
    spec.write_text(TASK.replace("pick up the banana and place it in the bowl", LONG_DESCRIPTION))
    before = spec.read_text()

    result = spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE)
    assert result.ok, result.errors
    assert result.wrote == [str(scene_of(spec))]
    assert spec.read_text() == before, "a scene edit refolded the task spec"


def test_an_edit_lands_in_the_file_that_owns_its_section(spec: Path):
    """`apply` addresses the merged spec, so the path says nothing about which
    file holds it — `env_name` is the task's, `relations` the scene's."""
    assert spec_edit.apply(spec, "set", ["env_name"], "renamed").wrote == [str(spec)]

    result = spec_edit.apply(spec, "set", ["relations", 1, "params", "clearance_m"], 0.03)
    assert result.wrote == [str(scene_of(spec))]

    scene = yaml.safe_load(scene_of(spec).read_text())
    assert scene["relations"][1]["params"] == {"clearance_m": 0.03}
    assert yaml.safe_load(spec.read_text())["env_name"] == "renamed"


def test_removing_an_entry_takes_its_relations_with_it(spec: Path):
    """A relation naming an asset that has gone stops the spec loading, so the
    cascade is what keeps a remove valid."""
    result = spec_edit.apply(spec, "remove", ["objects", 2])  # distractor
    assert result.ok, result.errors

    scene = yaml.safe_load(scene_of(spec).read_text())
    assert [obj["id"] for obj in scene["objects"]] == ["banana", "bowl"]
    assert all("distractor" not in (r["subject"], r.get("reference")) for r in scene["relations"])


def test_unsetting_a_parameter_drops_its_key(spec: Path):
    """Unset is the key gone, handing the parameter back to its default. The
    last key of a commented block goes too: ruamel alone writes the emptied
    mapping as a `{}` at column 0, which does not parse."""
    authored = f"reference: {TABLE}\n  params:\n    # hand-tuned\n    clearance_m: 0.03\n    edge_margin_m: 0.02\n"
    scene_of(spec).write_text(SCENE.replace(f"reference: {TABLE}\n  params: {{}}\n", authored, 1))

    for name in ("edge_margin_m", "clearance_m"):
        result = spec_edit.apply(spec, "remove", ["relations", 1, "params", name])
        assert result.ok, result.errors

    text = scene_of(spec).read_text()
    assert yaml.safe_load(text)["relations"][1]["params"] == {}
    assert "# hand-tuned" in text, "the author's comment was dropped"


def test_removing_a_parameter_cascades_nothing(spec: Path):
    """Only a whole entry owns an id. A parameter whose value is a mapping
    carrying one is not an object, and removing it drops no relation."""
    assert spec_edit.apply(spec, "set", ["objects", 0, "params", "probe"], {"id": TABLE}).ok
    before = yaml.safe_load(scene_of(spec).read_text())["relations"]

    assert spec_edit.apply(spec, "remove", ["objects", 0, "params", "probe"]).ok
    assert yaml.safe_load(scene_of(spec).read_text())["relations"] == before


def test_a_path_that_isnt_there_is_refused(spec: Path):
    """The editor can address a stale path — it draws the spec it was last
    sent. That has to come back as an error, not as an exception."""
    before = spec.read_text(), scene_of(spec).read_text()

    result = spec_edit.apply(spec, "set", ["relations", 99, "params", "x"], 1.0)
    assert not result.ok
    assert "relations.99" in result.errors[0]
    assert (spec.read_text(), scene_of(spec).read_text()) == before


@pytest.mark.parametrize("broken", ["task", "scene"])
def test_an_edit_on_a_spec_that_does_not_read_is_refused(spec: Path, broken: str):
    """A `task: [` left by a hand edit is the normal case mid-session, and has to
    come back as a refusal naming the file and the line, the way a spec that
    does not validate does. An exception ends the loop serving the editor
    panel, and every edit after it goes unanswered."""
    path, key = (spec, "task") if broken == "task" else (scene_of(spec), "objects")
    path.write_text(path.read_text().replace(f"{key}:\n", f"{key}: [\n", 1))
    before = spec.read_text(), scene_of(spec).read_text()

    spec_edit.check_entry(spec)  # not known to be a scene: the edit says what is wrong
    for edit in (
        lambda: spec_edit.apply(spec, "set", ["env_name"], "x"),
        lambda: spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE),
        lambda: spec_edit.remove_object(spec, "banana"),
    ):
        result = edit()
        assert not result.ok
        assert "ParserError" in result.errors[0] and path.name in result.errors[0], result.errors
    assert (spec.read_text(), scene_of(spec).read_text()) == before, "a refused edit wrote anyway"


def test_a_whole_entry_is_written_in_a_settled_key_order(spec: Path):
    """Changing a relation's kind replaces the entry, because the old kind's
    parameters mean nothing to the new one and whether there is a `reference`
    at all is the kind's to say. The entry arrives over MessagePack, where a
    mapping carries no order, so the written keys get a fixed one rather than
    a fresh one on every edit."""
    entry = {"params": {"side": "positive_y"}, "subject": "banana", "kind": "next_to", "reference": TABLE}
    assert spec_edit.apply(spec, "set", ["relations", 1], entry).ok

    # PyYAML builds a dict in document order, so this is the written order.
    written = yaml.safe_load(scene_of(spec).read_text())["relations"][1]
    assert written == entry
    assert list(written) == ["kind", "subject", "reference", "params"]


def test_renaming_an_object_carries_the_relations_naming_it(spec: Path):
    """Renaming leaves the relations pointing at a name nothing has, which
    stops the spec loading — so the rename has to reach them too."""
    result = spec_edit.apply(spec, "set", ["objects", 2, "id"], "extra")  # distractor
    assert result.ok, result.errors

    scene = yaml.safe_load(scene_of(spec).read_text())
    assert [obj["id"] for obj in scene["objects"]] == ["banana", "bowl", "extra"]
    assert [r["subject"] for r in scene["relations"] if r["subject"] == "extra"] == ["extra"]
    assert not [r for r in scene["relations"] if "distractor" in (r["subject"], r.get("reference"))]


def test_renaming_an_object_carries_the_task_params_naming_it(spec: Path):
    """Arena requires every string-valued task param to name a node, so a param
    reading as the old id is a reference to it — and the task is in the other
    file, which the rename still has to reach."""
    result = spec_edit.apply(spec, "set", ["objects", 0, "id"], "plantain")  # banana
    assert result.ok, result.errors

    params = yaml.safe_load(spec.read_text())["task"]["subtasks"][0]["params"]
    assert params["pick_up_object"] == "plantain"
    assert params["destination_location"] == "bowl", "an unrelated param was rewritten"


def test_renaming_the_background_carries_the_relation_and_task_param_naming_it(spec: Path):
    """The background's id is not in an `_ID_SECTIONS` list — it sits on the
    singleton `background` mapping — but it is still a name the `is_anchor`
    relation and a task param hold, so a rename still has to reach them."""
    result = spec_edit.apply(spec, "set", ["background", "id"], "new_table")  # maple_table_robolab
    assert result.ok, result.errors

    scene = yaml.safe_load(scene_of(spec).read_text())
    assert scene["background"]["id"] == "new_table"
    assert [r["subject"] for r in scene["relations"] if r["kind"] == "is_anchor"] == ["new_table"]

    params = yaml.safe_load(spec.read_text())["task"]["subtasks"][0]["params"]
    assert params["background_scene"] == "new_table"


REFERENCES = """\
object_references:
# anchors the tabletop prim, not the whole table
- id: table_top
  parent_id: maple_table_robolab
  prim_path: '{ENV_REGEX_NS}/maple_table_robolab/table'
  object_type: rigid
  params: {}
- id: distractor_top
  parent_id: distractor
  prim_path: '{ENV_REGEX_NS}/distractor/top'
  object_type: rigid
  params: {}
"""
TOP_RELATION = """\
- kind: next_to
  subject: bowl
  reference: distractor_top
  params: {}
"""
REFERENCED_SCENE = SCENE.replace("relations:\n", REFERENCES + "relations:\n") + TOP_RELATION
OVERRIDE = "cli_override_specs:\n- arg: background\n  target_node_id: maple_table_robolab\ntask:\n"


def test_renaming_carries_every_slot_arena_checks(spec: Path):
    """Arena validates a reference's `parent_id` and a CLI override's target
    against the ids, and refuses the spec when either names one that has gone
    — so a rename has to reach both, in whichever file holds them. The prim
    path of a reference inside the background spells the registry name, which
    a rename of the id leaves alone."""
    spec.write_text(TASK.replace("task:\n", OVERRIDE, 1))
    scene_of(spec).write_text(REFERENCED_SCENE)

    result = spec_edit.apply(spec, "set", ["background", "id"], "bench")
    assert result.ok, result.errors

    scene = yaml.safe_load(scene_of(spec).read_text())
    assert scene["object_references"][0]["parent_id"] == "bench"
    assert scene["object_references"][0]["prim_path"] == "{ENV_REGEX_NS}/maple_table_robolab/table"
    assert yaml.safe_load(spec.read_text())["cli_override_specs"][0]["target_node_id"] == "bench"
    left = (spec.read_text() + scene_of(spec).read_text()).replace(f"registry_name: {TABLE}", "").replace("prim_path: '{ENV_REGEX_NS}/maple_table_robolab/table'", "")
    assert TABLE not in left, "the old id survived somewhere"


def test_renaming_an_object_rewrites_the_prim_path_of_a_reference_inside_it(spec: Path):
    """Arena spawns an asset under its id, so a reference inside an object
    names the object's id in its prim path too; left as it was, the spec
    validates and fails to build."""
    scene_of(spec).write_text(REFERENCED_SCENE)
    result = spec_edit.apply(spec, "set", ["objects", 2, "id"], "decoy")  # distractor
    assert result.ok, result.errors

    reference = yaml.safe_load(scene_of(spec).read_text())["object_references"][1]
    assert (reference["parent_id"], reference["prim_path"]) == ("decoy", "{ENV_REGEX_NS}/decoy/top")


SORT_TASK = TASK.replace(
    """  - kind: PickAndPlaceTask
    params:
      pick_up_object: banana
      destination_location: bowl
""",
    """  - kind: SortMultiObjectTask
    params:
      pick_up_object_list: [banana, distractor]
      destination_location_list: [bowl, bowl]
""",
)


def test_renaming_reaches_inside_a_list_task_param(spec: Path):
    """Arena checks only string params when it validates, but looks every
    listed id up when it builds — so an id in a list is a reference like any
    other, and the rename has to find it."""
    spec.write_text(SORT_TASK)
    result = spec_edit.apply(spec, "set", ["objects", 0, "id"], "plantain")  # banana
    assert result.ok, result.errors

    params = yaml.safe_load(spec.read_text())["task"]["subtasks"][0]["params"]
    assert params["pick_up_object_list"] == ["plantain", "distractor"]
    assert params["destination_location_list"] == ["bowl", "bowl"]


def test_removing_an_object_takes_the_references_inside_it(spec: Path):
    """A reference is a prim of its parent's USD and Arena allows it no other
    parent, so with the object gone there is one thing to do with it — and
    with the relations that named it."""
    scene_of(spec).write_text(REFERENCED_SCENE)
    result = spec_edit.remove_object(spec, "distractor")
    assert result.ok, result.errors
    assert any("distractor_top" in line for line in result.changed), result.changed

    scene = yaml.safe_load(scene_of(spec).read_text())
    assert [reference["id"] for reference in scene["object_references"]] == ["table_top"]
    assert all("distractor" not in (r["subject"], r.get("reference")) for r in scene["relations"])
    assert all("distractor_top" not in (r["subject"], r.get("reference")) for r in scene["relations"])


def test_removing_an_object_takes_the_references_nested_inside_it(spec: Path):
    """A reference's parent may be an earlier reference, as a drawer's is its cabinet, so the
    cascade follows the chain down; a parent declared before is no dangling id either."""
    knob = "- id: distractor_knob\n  parent_id: distractor_top\n  prim_path: knob\n  object_type: rigid\n"
    scene_of(spec).write_text(
        SCENE.replace("relations:\n", REFERENCES + knob + "relations:\n")
        + TOP_RELATION.replace("distractor_top", "distractor_knob")
    )
    added = spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE)
    assert added.ok and not [line for line in added.remaining_errors if "parent_id" in line], added

    result = spec_edit.remove_object(spec, "distractor")
    assert result.ok, result.errors
    scene = yaml.safe_load(scene_of(spec).read_text())
    assert [reference["id"] for reference in scene["object_references"]] == ["table_top"]
    assert all("distractor_knob" not in (r["subject"], r.get("reference")) for r in scene["relations"])


def test_removing_the_last_entry_of_a_commented_list_still_parses(spec: Path):
    """ruamel writes a list emptied of a commented entry as a `[]` at column 0,
    which does not parse — the list version of the emptied-mapping trap. Both
    ways of emptying one: the card's remove, and a cascade."""
    only_top = REFERENCES.split("- id: distractor_top")[0]
    scene_of(spec).write_text(SCENE.replace("relations:\n", only_top + "relations:\n"))
    result = spec_edit.apply(spec, "remove", ["object_references", 0])
    assert result.ok, result.errors
    assert yaml.safe_load(scene_of(spec).read_text())["object_references"] == []

    scene_of(spec).write_text(SCENE.replace("relations:\n", only_top.replace(TABLE, "distractor", 1).replace("maple_table_robolab/table", "distractor/table") + "relations:\n"))
    result = spec_edit.remove_object(spec, "distractor")
    assert result.ok, result.errors
    assert yaml.safe_load(scene_of(spec).read_text())["object_references"] == []


def test_a_cascade_tolerates_sections_a_hand_edit_left_null(spec: Path):
    """`relations: null` and `object_references: null` are the shape a hand
    edit leaves; the cascade walks them without raising, and the edit is
    answered as a result either way."""
    scene_of(spec).write_text(SCENE.split("relations:")[0] + "object_references: null\nrelations: null\n")
    result = spec_edit.remove_object(spec, "distractor")
    assert isinstance(result, spec_edit.Result)
    assert spec_edit.apply(spec, "set", ["objects", 0, "id"], "plantain").ok is not None


@pytest.mark.parametrize(
    "scene",
    [
        SCENE.replace("embodiment:\n  id: droid\n  registry_name: droid_abs_joint_pos\n  params: {}\n", "embodiment: null\n"),
        SCENE.split("relations:")[0] + "relations: 'on'\n",
    ],
)
def test_an_add_or_remove_on_a_misshapen_spec_is_answered(spec: Path, scene: str):
    """The MCP edit tools see what a hand edit left. A crash reaches the agent
    as a bare `Error executing tool`; a result says what is wrong."""
    assert scene != SCENE
    scene_of(spec).write_text(scene)
    assert isinstance(spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on="banana"), spec_edit.Result)
    assert isinstance(spec_edit.remove_object(spec, "plantain"), spec_edit.Result)


def test_a_blank_reference_names_nothing_as_arena_reads_it(spec: Path):
    """Arena reads `reference: ''` as no reference, so it is not a dangling id
    to report, or to refuse an edit for."""
    broken(spec, "  reference: null", "  reference: ''")
    broken(spec, "pick_up_object: banana", "pick_up_object: plantain", file=spec)
    result = spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE)
    assert result.ok and [line for line in result.remaining_errors if "''" in line] == [], result


def test_a_rename_lands_when_arenas_list_helper_fails(spec: Path, monkeypatch):
    """A rename reaches Arena's helper outside the checks' fail-open wrapper,
    so it has to fail open itself."""
    import isaaclab_arena.environment_spec.arena_env_graph_task_conversion_utils as conversion

    def moved(cls):
        raise RuntimeError("moved")

    monkeypatch.setattr(conversion, "find_node_ref_params_in_signature", moved)
    assert spec_edit.apply(spec, "set", ["objects", 0, "id"], "plantain").ok


def test_a_param_called_id_does_not_trigger_a_rename(spec: Path):
    """Only the embodiment's and background's own `id` renames — a param that
    happens to be called `id` a step further down must not. The background's,
    since its constructor takes any param and the embodiment's does not."""
    result = spec_edit.apply(spec, "set", ["background", "params", "id"], TABLE)
    assert result.ok, result.errors
    assert not any("renamed" in line for line in result.changed), result.changed


SECOND_SUBTASK = {
    "kind": "PickAndPlaceTask",
    "params": {"pick_up_object": "distractor", "destination_location": "bowl", "background_scene": TABLE},
}


def test_adding_a_second_subtask_switches_an_atomic_task_to_sequential(spec: Path):
    """`CompositeTaskSpec` requires 'atomic' to hold exactly one subtask, so a
    second one added while it is still atomic would fail validation on its
    own — the edit switches the composition in the same step instead."""
    result = spec_edit.apply(spec, "insert", ["task", "subtasks"], SECOND_SUBTASK)
    assert result.ok, result.errors
    assert any("sequential" in line for line in result.changed), result.changed

    task = yaml.safe_load(spec.read_text())["task"]
    assert task["composition"] == "sequential"
    assert len(task["subtasks"]) == 2


def test_removing_a_subtask_back_to_one_switches_to_atomic(spec: Path):
    """The reverse: dropping back down to a single subtask while still
    'sequential' would fail validation too."""
    assert spec_edit.apply(spec, "insert", ["task", "subtasks"], SECOND_SUBTASK).ok

    result = spec_edit.apply(spec, "remove", ["task", "subtasks", 1])
    assert result.ok, result.errors
    assert any("atomic" in line for line in result.changed), result.changed

    task = yaml.safe_load(spec.read_text())["task"]
    assert task["composition"] == "atomic"
    assert len(task["subtasks"]) == 1


SIMREADY_CAN = (
    "https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.0/Isaac/SimReady"
    "/Residential/Kitchen/Food/Canned_Goods/Can_M01/sm_food_beverage_can_m01_01.usd"
)


def test_an_object_short_of_what_its_asset_needs_is_refused(spec: Path):
    """Arena checks that the name exists, not what the asset takes: a SimReady
    prop without its URL is a valid spec that fails to build."""
    before = scene_of(spec).read_text()
    result = spec_edit.add_object(spec, "can", "simready_usd_object", on=TABLE)
    assert not result.ok
    assert "usd_path" in result.errors[0], result.errors
    assert scene_of(spec).read_text() == before


def test_params_are_written_with_the_object(spec: Path):
    result = spec_edit.add_object(spec, "can", "simready_usd_object", on=TABLE, params={"usd_path": SIMREADY_CAN})
    assert result.ok, result.errors
    objects = yaml.safe_load(scene_of(spec).read_text())["objects"]
    assert {"id": "can", "registry_name": "simready_usd_object", "params": {"usd_path": SIMREADY_CAN}} in objects


def with_embodiment_params(spec: Path, params: str) -> None:
    """Give the scene's DROID the `params` block `params`, indented under it."""
    block = "".join(f"    {line}\n" for line in params.splitlines())
    authored = SCENE.replace("droid_abs_joint_pos\n  params: {}\n", f"droid_abs_joint_pos\n  params:\n{block}", 1)
    scene_of(spec).write_text(authored)


def switch_embodiment(spec: Path, registry_name: str) -> spec_edit.Result:
    return spec_edit.apply(spec, "set", ["embodiment", "registry_name"], registry_name)


def test_switching_the_embodiment_drops_the_params_the_new_one_does_not_take(spec: Path):
    """A DROID's stand is its own constructor's; handed to a Franka it fails the
    build. The id stays, since everything else names the robot by it."""
    with_embodiment_params(spec, "enable_cameras: true\nstand_height_m: 1.2")

    result = switch_embodiment(spec, "franka_ik")
    assert result.ok, result.errors
    assert any("stand_height_m" in line for line in result.changed), result.changed

    embodiment = yaml.safe_load(scene_of(spec).read_text())["embodiment"]
    assert embodiment == {"id": "droid", "registry_name": "franka_ik", "params": {"enable_cameras": True}}


def test_switching_between_droid_variants_keeps_the_stand(spec: Path):
    """The variants differ in how the robot is commanded, not in what it stands
    on, so a param both take survives."""
    with_embodiment_params(spec, "stand_height_m: 1.2")

    assert switch_embodiment(spec, "droid_differential_ik").ok
    assert yaml.safe_load(scene_of(spec).read_text())["embodiment"]["params"] == {"stand_height_m": 1.2}


def test_an_embodiment_emptied_of_commented_params_still_parses(spec: Path):
    """ruamel writes a mapping emptied of a commented key at column 0, which
    does not parse — the same trap unsetting a relation's last param has."""
    with_embodiment_params(spec, "# hand-tuned\nstand_height_m: 1.2")

    assert switch_embodiment(spec, "franka_ik").ok
    assert yaml.safe_load(scene_of(spec).read_text())["embodiment"]["params"] == {}


@pytest.mark.parametrize("registry_name", ["banana_ycb_robolab", TABLE, "not_a_real_robot"])
def test_only_a_robot_is_accepted_as_the_embodiment(spec: Path, registry_name: str):
    """Arena checks that a name is registered, not that it is a robot: a banana
    validates as the embodiment and fails when the scene is built."""
    before = spec.read_text(), scene_of(spec).read_text()

    result = switch_embodiment(spec, registry_name)
    assert not result.ok
    assert any(registry_name in error for error in result.errors), result.errors
    assert (spec.read_text(), scene_of(spec).read_text()) == before


def broken(spec: Path, old: str, new: str, file: Path | None = None) -> list[str]:
    """What `check` says of `spec` once `old` in `file`, the scene by default, reads `new`."""
    file = file or scene_of(spec)
    file.write_text(file.read_text().replace(old, new, 1))
    return spec_edit.check(spec).errors


#: What Arena says after a name none of its registries knows.
PLUGIN_HINT = (
    "Check the spelling. For a component from an external package, install that package with an"
    " isaaclab_arena.plugins entry point for its registration module."
)


def test_a_name_nothing_registers_comes_with_the_closest_that_are(spec: Path):
    """And with the file to fix: the scene, spelled as the include spells it."""
    assert broken(spec, "registry_name: banana_ycb_robolab", "registry_name: bananna_ycb_robolab") == [
        "../scenes/scene.yaml: objects.0.registry_name: Unknown asset registry_name 'bananna_ycb_robolab'."
        f" {PLUGIN_HINT} Did you mean 'banana_ycb_robolab'?"
    ]


def test_a_name_nothing_registered_is_close_to_is_left_to_arenas_hint(spec: Path):
    """Arena's line already says where such a name comes from: a package's plugin."""
    assert broken(spec, "registry_name: banana_ycb_robolab", "registry_name: my_private_widget") == [
        f"../scenes/scene.yaml: objects.0.registry_name: Unknown asset registry_name 'my_private_widget'. {PLUGIN_HINT}"
    ]


def test_a_spec_may_name_what_a_plugin_registers(spec: Path, install_plugins):
    install_plugins(
        {
            "composer_test_widget": "from isaaclab_arena.assets.object_library import BananaYcbRobolab\n"
            "from isaaclab_arena.assets.register import register_asset\n"
            "register_asset(type('Widget', (BananaYcbRobolab,), {'registry_name': 'composer_test_widget'}))\n"
        }
    )
    assert broken(spec, "registry_name: banana_ycb_robolab", "registry_name: composer_test_widget") == []


def test_a_kind_and_an_id_come_with_the_closest_too(spec: Path):
    assert broken(spec, "- kind: 'on'\n  subject: distractor", "- kind: nxt_to\n  subject: distractor") == [
        f"../scenes/scene.yaml: relations.2: Unknown relation kind 'nxt_to'. {PLUGIN_HINT} Did you mean 'next_to'?"
    ]
    scene_of(spec).write_text(SCENE)
    # Arena's line is a sentence, so the hint follows as one; the task file owns `task`.
    assert broken(spec, "pick_up_object: banana", "pick_up_object: banan", file=spec) == [
        "task.yaml: Task 'PickAndPlaceTask' param 'pick_up_object' references unknown node 'banan'."
        " Add it to 'objects' or 'object_references'. Did you mean 'banana'?"
    ]


def test_a_bare_on_is_said_to_need_quoting(spec: Path):
    """Arena explains it under `kind`, without the prefix pydantic puts on a `ValueError`; any other
    string field gets the composer's note."""
    assert broken(spec, "- kind: 'on'\n  subject: distractor", "- kind: on\n  subject: distractor") == [
        "../scenes/scene.yaml: relations.2.kind: YAML reads an unquoted 'on' as True; quote it: kind: 'on'"
    ]
    assert broken(spec, "- kind: on\n  subject: distractor", "- kind: 'on'\n  subject: no") == [
        "../scenes/scene.yaml: relations.2.subject: Input should be a valid string;"
        " Arena reads YAML 1.1, where a bare on, off, yes or no is a boolean, so quote it"
    ]


def test_a_small_float_is_written_as_a_float_yaml_1_1_reads(spec: Path):
    """ruamel's `1e-05` is a string to PyYAML, whose floats need a dot."""
    result = spec_edit.apply(spec, "set", ["relations", 1, "params", "clearance_m"], 1e-05)
    assert result.ok, result.errors
    assert "clearance_m: 1.0e-05\n" in scene_of(spec).read_text()
    assert yaml.safe_load(scene_of(spec).read_text())["relations"][1]["params"]["clearance_m"] == 1e-05


def test_a_file_is_replaced_whole_keeping_its_mode(spec: Path):
    """Renamed over, never written into, so a reader finds the old file or the
    new one; and it stays as readable as it was."""
    scene = scene_of(spec)
    scene.chmod(0o640)
    before = scene.stat().st_ino
    assert spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE).ok
    assert scene.stat().st_ino != before
    assert scene.stat().st_mode & 0o777 == 0o640
    assert [path.name for path in scene.parent.iterdir()] == ["scene.yaml"], "a temporary file was left behind"


def test_a_write_that_fails_is_a_refusal_and_leaves_the_file(spec: Path, monkeypatch):
    def full(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(spec_edit.os, "replace", full)
    result = spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE)
    assert not result.ok and result.errors == ["OSError: [Errno 28] No space left on device"], result
    assert scene_of(spec).read_text() == SCENE
    assert [path.name for path in scene_of(spec).parent.iterdir()] == ["scene.yaml"]


def test_a_subtask_param_its_kind_does_not_take_is_named_with_the_one_meant(spec: Path):
    """Arena validates a subtask's kind, not that its params bind: this spec
    validates, and fails the build with a TypeError."""
    errors = broken(spec, "pick_up_object: banana", "pick_up_objekt: banana", file=spec)
    assert errors == [
        "task.yaml: task.subtasks.0.params: PickAndPlaceTask needs pick_up_object",
        "task.yaml: task.subtasks.0.params.pick_up_objekt: PickAndPlaceTask takes no 'pick_up_objekt';"
        " did you mean 'pick_up_object'?",
    ]


def test_a_relation_param_is_checked_against_its_kind(spec: Path):
    errors = broken(spec, "  subject: banana\n  reference: maple_table_robolab\n  params: {}",
                    "  subject: banana\n  reference: maple_table_robolab\n  params: {clearence_m: 0.01}")
    assert errors == [
        "../scenes/scene.yaml: relations.1.params.clearence_m: on takes no 'clearence_m'; did you mean 'clearance_m'?"
    ]


def test_a_param_arena_passes_itself_is_refused(spec: Path):
    """Arena passes a relation its reference and an atomic task its
    description whatever the params hold, so one there too is a TypeError at
    build. An object's `name` it only defaults, so that one is fine."""
    broken(spec, "registry_name: bowl_ycb_robolab\n  params: {}",
           "registry_name: bowl_ycb_robolab\n  params: {name: my_bowl}")
    broken(spec, "  subject: banana\n  reference: maple_table_robolab\n  params: {}",
           "  subject: banana\n  reference: maple_table_robolab\n  params: {parent: bowl}")
    errors = broken(spec, "      background_scene:", "      task_description: grab it\n      background_scene:", file=spec)
    assert errors == [
        # Arena takes any string task param for an id; the line after says why it is not one.
        "task.yaml: Task 'PickAndPlaceTask' param 'task_description' references unknown node 'grab it'."
        " Add it to 'objects' or 'object_references'.",
        "../scenes/scene.yaml: relations.1.params.parent: Arena passes on its 'parent' itself; remove it",
        "task.yaml: task.subtasks.0.params.task_description: Arena passes PickAndPlaceTask its 'task_description'"
        " itself; remove it",
    ]


def test_the_ids_in_a_list_param_are_checked_where_arena_skips_them(spec: Path):
    sort = TASK.replace(
        "  - kind: PickAndPlaceTask\n    params:\n      pick_up_object: banana\n      destination_location: bowl\n",
        "  - kind: SortMultiObjectTask\n    params:\n      pick_up_object_list: [banana, ghost]\n"
        "      destination_location_list: [bowl]\n",
    )
    spec.write_text(sort)
    assert spec_edit.check(spec).errors == [
        # Arena's builder passes an atomic task its description, which SortMultiObjectTask does not take.
        "task.yaml: task.subtasks.0.kind: SortMultiObjectTask takes no task_description, which Arena passes the one"
        " subtask of an atomic task, so it cannot be a spec's only subtask: it builds only beside other subtasks of"
        " a sequential or parallel task, and NoTask cannot be one of them",
        "task.yaml: task.subtasks.0.params.pick_up_object_list.1: 'ghost' is not an id this spec declares",
        "task.yaml: task.subtasks.0.params: SortMultiObjectTask pairs each pick_up_object_list entry with a"
        " destination_location_list one, and has 2 and 1",
    ]


def test_an_object_reference_is_checked_as_arena_builds_it(spec: Path):
    scene_of(spec).write_text(
        SCENE + "object_references:\n- id: drawer\n  parent_id: maple_table_robolab\n  object_type: base\n"
        "  params: {openable_joint_name: drawer_joint}\n"
    )
    assert spec_edit.check(spec).errors == [
        "../scenes/scene.yaml: object_references.0.prim_path:"
        " a reference is built from the prim it names, and names none",
        "../scenes/scene.yaml: object_references.0.object_type: openable_joint_name makes it an articulation;"
        " set it to articulation",
    ]


def test_a_reference_is_checked_against_the_class_its_affordance_makes_it(spec: Path):
    """A turnable reference short of its levels, or any reference given what
    Arena passes itself, is a `TypeError` once the sim has started."""
    scene_of(spec).write_text(
        SCENE + "object_references:\n"
        f"- id: knob\n  parent_id: {TABLE}\n  prim_path: /knob\n  object_type: articulation\n"
        "  params: {turnable_joint_name: knob_joint}\n"
        f"- id: top\n  parent_id: {TABLE}\n  prim_path: /top\n  object_type: rigid\n"
        "  params: {object_type: rigid}\n"
    )
    assert spec_edit.check(spec).errors == [
        "../scenes/scene.yaml: object_references.0.params: a reference with turnable_joint_name needs"
        " min_level_angle_deg, max_level_angle_deg, num_levels",
        "../scenes/scene.yaml: object_references.1.params.object_type:"
        " Arena passes a reference its 'object_type' itself; remove it",
    ]


def test_a_key_neither_file_has_goes_with_its_kin(spec: Path):
    """A missing `task` is the task file's to fix, not the scene's because the
    scene holds the lists; and a first `cli_override_specs` lands beside the
    task, where the template keeps it."""
    spec.write_text(TASK.split("task:")[0])
    assert spec_edit.check(spec).errors[0].startswith("task.yaml: task:")

    spec.write_text(TASK)
    result = spec_edit.apply(spec, "insert", ["cli_override_specs"], {"arg": "background", "target_node_id": TABLE})
    assert result.ok and result.wrote == [str(spec)], result


def test_an_embodiment_param_it_does_not_take_is_named(spec: Path):
    errors = broken(spec, "registry_name: droid_abs_joint_pos\n  params: {}",
                    "registry_name: droid_abs_joint_pos\n  params: {stand_heigth_m: 0.8}")
    assert errors == [
        "../scenes/scene.yaml: embodiment.params.stand_heigth_m: droid_abs_joint_pos takes no 'stand_heigth_m';"
        " did you mean 'stand_height_m'?"
    ]


def test_a_stale_param_left_by_hand_does_not_block_other_edits(spec: Path):
    """What makes these checks safe to add: a spec that already fails one is
    still edited, the failure carried as `remaining_errors`."""
    broken(spec, "  subject: banana\n  reference: maple_table_robolab\n  params: {}",
           "  subject: banana\n  reference: maple_table_robolab\n  params: {clearence_m: 0.01}")
    result = spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE)
    assert result.ok, result.errors
    assert len(result.remaining_errors) == 1 and "clearence_m" in result.remaining_errors[0], result.remaining_errors


def overridden(spec: Path, override: str) -> list[str]:
    spec.write_text(TASK + f"env_cfg_override: {override}\n")
    return spec_edit.check(spec).errors


def test_an_override_arena_would_refuse_after_the_sim_starts_is_refused_now(spec: Path):
    """Arena applies `env_cfg_override` to the env config the sim builds, so a
    misspelled field otherwise surfaces minutes into a run."""
    assert overridden(spec, "{sim: {dt: 0.01}}") == []
    assert overridden(spec, "{sim: {dtt: 0.01}}") == ["task.yaml: env_cfg_override: Unknown config field 'env.sim.dtt'"]
    assert overridden(spec, "{decimation: '${steps}'}") == [
        "task.yaml: env_cfg_override: OmegaConf interpolation is not allowed at 'env.decimation'"
    ]


def test_an_override_naming_a_module_not_yet_loaded_is_not_imported_to_check_it(spec: Path):
    """Resolving a `_target_` imports its module, and one may load Kit, whose
    EULA prompt waits on a terminal. Left unchecked rather than risked."""
    module = "isaaclab.envs.mdp.never_loaded_here"
    assert overridden(spec, f"{{sim: {{physics: {{_target_: {module}.SomeCfg}}}}}}") == []
    assert module not in sys.modules


PICK = (
    "  - kind: PickAndPlaceTask\n"
    f"    params: {{pick_up_object: banana, destination_location: bowl, background_scene: {TABLE}}}\n"
)
LIFT = (
    "  - kind: LiftObjectTaskRL\n"
    f"    params: {{lift_object: banana, background_scene: {TABLE}, embodiment: droid}}\n"
)


def subtasks(spec: Path, entries: str, composition: str = "atomic", objects: str = "", extra: str = "") -> list[str]:
    """What `check` says of `spec` once its task holds `entries`, the YAML of
    its subtasks, and its scene holds `objects` more and `extra` besides."""
    head = TASK.split("  subtasks:\n")[0].replace("composition: atomic", f"composition: {composition}")
    spec.write_text(f"{head}  subtasks:\n{entries}")
    scene_of(spec).write_text(SCENE.replace("relations:\n", f"{objects}relations:\n") + extra)
    return spec_edit.check(spec).errors


def test_a_task_param_naming_a_node_of_the_wrong_class_is_refused(spec: Path):
    """Arena checks only that the id is declared; the task's constructor
    asserts the class its param is annotated with, once the sim has started."""
    ketchup = "- id: ketchup\n  registry_name: ketchup_bottle_hope_robolab\n  params: {}\n"
    (line,) = subtasks(spec, "  - kind: PlaceUprightTask\n    params: {placeable_object: ketchup}\n", objects=ketchup)
    # The registered Placeables it names after that differ between Arena's commits.
    assert line.startswith(
        "task.yaml: task.subtasks.0.params.placeable_object: PlaceUprightTask needs a Placeable here, and 'ketchup'"
        " is a ketchup_bottle_hope_robolab, which is not one; a Placeable is "
    ), line
    assert "'mug'" in line, line

    # A reference is an affordance by its one joint param.
    drawer = (
        f"object_references:\n- id: drawer\n  parent_id: {TABLE}\n  prim_path: /drawer\n  object_type: articulation\n"
        "  params: {}\n"
    )
    opens = "  - kind: OpenDoorTask\n    params: {openable_object: drawer}\n"
    assert subtasks(spec, opens, extra=drawer) == [
        "task.yaml: task.subtasks.0.params.openable_object: OpenDoorTask needs an Openable here, and 'drawer' is a"
        " plain object reference, which is not one; give it params.openable_joint_name"
    ]
    assert subtasks(spec, opens, extra=drawer.replace("{}", "{openable_joint_name: drawer_joint}")) == []
    # And an edit making the mistake is refused, both files as they were.
    before = (spec.read_text(), scene_of(spec).read_text())
    result = spec_edit.apply(spec, "set", ["task", "subtasks", 0, "params", "openable_object"], "banana")
    assert not result.ok and result.errors[0].startswith(
        "task.yaml: task.subtasks.0.params.openable_object: OpenDoorTask needs an Openable here, and 'banana' is a"
        " banana_ycb_robolab, which is not one; did you mean 'drawer'?"
    ), result.errors
    assert (spec.read_text(), scene_of(spec).read_text()) == before

    lift = LIFT.replace("embodiment: droid", "embodiment: bowl")
    assert subtasks(spec, PICK + lift, "sequential")[0] == (
        "task.yaml: task.subtasks.1.params.embodiment: LiftObjectTaskRL needs an EmbodimentBase here, and 'bowl' is a"
        " bowl_ycb_robolab, which is not one; did you mean 'droid'?"
    )


def test_a_knob_level_the_knob_lacks_is_refused(spec: Path):
    """Arena asserts the level a knob resets to, and never reaches a target
    past its last: a stand mixer has seven."""
    mixer = "- id: mixer\n  registry_name: stand_mixer\n  params: {}\n"
    turn = "  - kind: TurnKnobTask\n    params: {turnable_object: mixer, target_level: 10, reset_level: 7}\n"
    assert subtasks(spec, turn, objects=mixer) == [
        "task.yaml: task.subtasks.0.params.target_level: 'mixer' turns through levels -1 to 6, so 10 is never reached",
        "task.yaml: task.subtasks.0.params.reset_level: 'mixer' turns through levels -1 to 6, so 7 is refused at the"
        " first reset",
    ]


def test_a_destination_with_no_rigid_body_to_sense_contact_against_is_refused(spec: Path):
    """PickAndPlaceTask filters its contact sensor against the destination's
    rigid body as it is built, and an articulated microwave names none."""
    microwave = "- id: microwave\n  registry_name: microwave\n  params: {}\n"
    into = PICK.replace("destination_location: bowl", "destination_location: microwave")
    assert subtasks(spec, into, objects=microwave) == [
        "task.yaml: task.subtasks.0.params.destination_location: PickAndPlaceTask filters its contact sensor against"
        " 'microwave', an articulation, where it needs a rigid body or a base; name an object reference to the part"
        " to use, such as a tray, instead"
    ]
    # Arena's own microwave test places onto a reference to its tray, filtered by its prim path.
    tray = (
        "object_references:\n- id: tray\n  parent_id: microwave\n  prim_path: Disc\n  object_type: base\n"
        "  params: {}\n"
    )
    onto = PICK.replace("destination_location: bowl", "destination_location: tray")
    assert subtasks(spec, onto, objects=microwave, extra=tray) == []


def test_a_notask_beside_other_subtasks_is_refused_and_alone_is_not(spec: Path):
    """A composite sums its subtasks' timeouts, and Arena passes it none of its
    own; NoTask has none. Alone it takes the description TaskBase does."""
    assert subtasks(spec, PICK + "  - kind: NoTask\n    params: {}\n", "parallel") == [
        "task.yaml: task.subtasks.1.kind: NoTask has no timeout and no success, so a parallel task holding it does"
        " not build: Arena sums its subtasks' timeouts into the episode's. Remove it; NoTask builds only alone, as"
        " an atomic task"
    ]
    assert subtasks(spec, "  - kind: NoTask\n    params: {}\n") == []


def test_a_key_arena_drops_without_a_word_is_refused(spec: Path):
    """pydantic ignores a key its model has no field for, so the build goes
    on without it: a param beside `params` rather than in it, a misspelt
    `params`, a misspelt section."""
    drawer = (
        f"object_references:\n- id: drawer\n  parent_id: {TABLE}\n  prim_path: /drawer\n  object_type: articulation\n"
        "  openable_joint_name: drawer_joint\n  params: {}\n"
    )
    mug = "- id: mug\n  registry_name: mug\n  parms: {scale: [2, 2, 2]}\n"
    assert subtasks(spec, PICK, objects=mug, extra=drawer) == [
        "../scenes/scene.yaml: objects.3.parms: Arena ignores this key; did you mean 'params'?",
        "../scenes/scene.yaml: object_references.0.openable_joint_name: Arena ignores this key; did you mean"
        " params.openable_joint_name?",
    ]
    spec.write_text(TASK + "placer_param: {placement_seed: 3}\n")
    scene_of(spec).write_text(SCENE)
    assert spec_edit.check(spec).errors == [
        "task.yaml: placer_param: Arena ignores this key; did you mean 'placer_params'?"
    ]


def test_a_placement_check_nothing_registers_is_refused(spec: Path):
    """Arena runs the enabled checks it has and leaves out the rest without a
    word, so a misspelt `no_overlap` turns it off."""
    spec.write_text(
        TASK + "placer_params: {enabled_checks: [on_relation, no_overlapp], required_checks: [on_relation]}\n"
    )
    assert spec_edit.check(spec).errors == [
        "task.yaml: placer_params.enabled_checks.1: no placement check is called 'no_overlapp', and Arena leaves it"
        " out without a word; did you mean 'no_overlap'?"
    ]


def test_a_tuple_param_holds_its_numbers_and_a_range_its_order(spec: Path):
    """Arena passes them through, and a step unpacks them: three numbers for
    two fail, and a range the wrong way round holds nothing."""
    goal = (
        "  - kind: GoalPoseTask\n"
        "    params: {object: banana, target_x_range: [0.1, 0.2, 0.3], target_z_range: [0.5, 0.1]}\n"
    )
    assert subtasks(spec, PICK + goal, "sequential") == [
        "task.yaml: task.subtasks.1.params.target_x_range: GoalPoseTask takes a list of 2 numbers here, [min, max]",
        "task.yaml: task.subtasks.1.params.target_z_range: GoalPoseTask reads it as [min, max], and 0.5 is above 0.1,"
        " so nothing is ever in it",
    ]


def test_a_limit_is_a_min_and_a_max_either_side_of_which_may_be_open(spec: Path):
    """position_limits_box takes each axis as [min, max], null for an open side. The panel sets the
    pair whole, and it is written on one line, as Arena's specs write it. Arena asserts its length
    and order naming the axis but not the relation, so they are checked here."""
    limits = {"kind": "position_limits_box", "subject": "banana", "params": {"x_limits": [0.5, None]}}
    assert spec_edit.apply(spec, "insert", ["relations"], limits).ok
    assert "x_limits: [0.5, null]" in scene_of(spec).read_text()

    at = ["relations", 3, "params", "y_limits"]
    assert spec_edit.apply(spec, "set", at, [-0.1, 0.1]).ok
    assert "y_limits: [-0.1, 0.1]" in scene_of(spec).read_text()
    assert spec_edit.apply(spec, "set", at, [0.4, 0.1]).errors == [
        "../scenes/scene.yaml: relations.3.params.y_limits: position_limits_box reads it as [min, max], and 0.4"
        " is not below 0.1, so nothing is ever in it"
    ]
    assert spec_edit.apply(spec, "set", at, [0.4]).errors == [
        "../scenes/scene.yaml: relations.3.params.y_limits: position_limits_box takes [min, max] here, each a"
        " number or null for an open side"
    ]
    # The bounds it took before Arena paired them name the pair to write.
    assert spec_edit.apply(spec, "set", ["relations", 3, "params", "z_max"], 1.0).errors == [
        "../scenes/scene.yaml: relations.3.params.z_max: position_limits_box takes no 'z_max'; write z_limits:"
        " [min, max], null for an open side"
    ]


def test_a_lift_is_given_the_initial_pose_it_reads_before_placement(spec: Path):
    """A lift task sets its goal off its object's initial pose as it is
    built, before any solve; Arena gives one only to the anchor."""
    assert subtasks(spec, PICK + LIFT, "sequential") == [
        "task.yaml: task.subtasks.1.params.lift_object: LiftObjectTaskRL reads the initial pose of 'banana' as it is"
        " built, before placement solves one, and the spec gives it none; set objects.0.params.initial_pose, as"
        " {position_xyz: [x, y, z]}"
    ]
    posed = "registry_name: banana_ycb_robolab\n  params: {initial_pose: {position_xyz: [0.5, 0.0, 0.1]}}"
    scene_of(spec).write_text(SCENE.replace("registry_name: banana_ycb_robolab\n  params: {}", posed))
    assert spec_edit.check(spec).errors == []


def test_a_whole_subtask_written_points_its_placeholders_at_nodes_of_their_class(spec: Path):
    """The panel fills a new subtask's node params with the first id, which
    for an `OpenDoorTask` is the robot; the edit points it at an Openable,
    rather than be refused for the panel's placeholder."""
    oven = "- id: oven\n  registry_name: microwave\n  params: {}\n"
    scene_of(spec).write_text(SCENE.replace("relations:\n", f"{oven}relations:\n"))
    opens = {"kind": "OpenDoorTask", "params": {"openable_object": "droid"}}
    result = spec_edit.apply(spec, "insert", ["task", "subtasks"], opens)
    assert result.ok and result.changed == [
        "added an entry to task.subtasks",
        "set task.subtasks.1.params.openable_object to 'oven': OpenDoorTask needs an Openable there, and 'droid' is"
        " not one",
        "set task.composition to 'sequential': 'atomic' holds exactly one subtask",
    ], result
    assert yaml.safe_load(spec.read_text())["task"]["subtasks"][1]["params"] == {"openable_object": "oven"}

    # A kind changed in the panel replaces the whole entry, placeholder and all.
    result = spec_edit.apply(spec, "set", ["task", "subtasks", 0], opens)
    assert result.ok and result.changed[1].startswith("set task.subtasks.0.params.openable_object to 'oven'"), result


@pytest.fixture
def crate(monkeypatch: pytest.MonkeyPatch) -> str:
    """The scene entry of `test_crate`, registered as `register_asset_factory` registers an asset: a
    function, which says what it builds only in the object type and tags it declares. It goes in a
    copy of the registry that only this test sees, beside `test_robot`, a robot by its tags."""
    from isaaclab_arena.assets.object_type import ObjectType
    from isaaclab_arena.assets.register import register_asset_factory
    from isaaclab_arena.assets.registries import AssetRegistry

    registry = AssetRegistry()
    registry.get_all_keys()  # loads Arena's own assets, before the copy
    monkeypatch.setattr(registry, "_components", dict(registry._components))

    @register_asset_factory(registry_name="test_crate", object_type=ObjectType.ARTICULATION)
    def crate(lid_angle, name="test_crate", initial_pose=None):
        raise AssertionError("checking a spec builds nothing")

    @register_asset_factory(registry_name="test_robot", object_type=ObjectType.ARTICULATION, tags=("embodiment",))
    def robot(enable_cameras=False):
        raise AssertionError("checking a spec builds nothing")

    return "- id: crate\n  registry_name: test_crate\n  params: {lid_angle: 0.0}\n"


def test_an_asset_factory_is_checked_by_its_params_and_what_it_declares(
    spec: Path, crate: str, capsys: pytest.CaptureFixture[str]
):
    """Arena calls a factory with an entry's params, as it calls a class, so they bind to the
    function's own. Its object type and tags say what it builds, where a class's bases do."""
    typo = crate.replace("lid_angle", "lid_angel")
    assert subtasks(spec, PICK, objects=typo) == [
        "../scenes/scene.yaml: objects.3.params: test_crate needs lid_angle",
        "../scenes/scene.yaml: objects.3.params.lid_angel: test_crate takes no 'lid_angel'; did you mean"
        " 'lid_angle'?",
    ]
    into = PICK.replace("destination_location: bowl", "destination_location: crate")
    assert subtasks(spec, into, objects=crate) == [
        "task.yaml: task.subtasks.0.params.destination_location: PickAndPlaceTask filters its contact sensor against"
        " 'crate', an articulation, where it needs a rigid body or a base; name an object reference to the part"
        " to use, such as a tray, instead"
    ]
    result = switch_embodiment(spec, "test_crate")
    assert "../scenes/scene.yaml: embodiment.registry_name: test_crate is not an embodiment" in result.errors, result
    result = switch_embodiment(spec, "test_robot")
    assert result.ok and yaml.safe_load(scene_of(spec).read_text())["embodiment"]["registry_name"] == "test_robot"
    errors = broken(spec, f"registry_name: {TABLE}", "registry_name: test_crate")
    assert "../scenes/scene.yaml: background.params: test_crate needs lid_angle" in errors, errors
    assert "skipped" not in capsys.readouterr().err


def test_what_an_asset_factory_builds_is_left_to_the_build(
    spec: Path, crate: str, capsys: pytest.CaptureFixture[str]
):
    """Only calling a factory shows what it builds, and a check calls nothing: it passes a task
    param that asks for a class, and is never offered for one. Nor is its pose read off params."""
    assert subtasks(spec, "  - kind: OpenDoorTask\n    params: {openable_object: crate}\n", objects=crate) == []
    assert subtasks(spec, PICK + LIFT.replace("lift_object: banana", "lift_object: crate"), "sequential", crate) == []
    ketchup = "- id: ketchup\n  registry_name: ketchup_bottle_hope_robolab\n  params: {}\n"
    upright = "  - kind: PlaceUprightTask\n    params: {placeable_object: ketchup}\n"
    (line,) = subtasks(spec, upright, objects=crate + ketchup)
    assert "'ketchup' is a ketchup_bottle_hope_robolab, which is not one; a Placeable is " in line, line
    assert "'mug'" in line and "crate" not in line, line

    # A whole subtask written naming it keeps it, beside an Openable it would be pointed at.
    oven = "- id: oven\n  registry_name: microwave\n  params: {}\n"
    spec.write_text(TASK)
    scene_of(spec).write_text(SCENE.replace("relations:\n", f"{crate}{oven}relations:\n"))
    opens = {"kind": "OpenDoorTask", "params": {"openable_object": "crate"}}
    result = spec_edit.apply(spec, "insert", ["task", "subtasks"], opens)
    assert result.ok and not [change for change in result.changed if "openable_object" in change], result
    assert "skipped" not in capsys.readouterr().err


def test_two_writers_at_once_both_land(spec: Path, monkeypatch: pytest.MonkeyPatch):
    """An edit reads the pair, validates, then writes it: a second edit that
    reads in between writes over the first. One process may hold two writers,
    a browser panel's and an MCP client's, so they take turns."""
    writing, replace = threading.Event(), spec_edit._replace

    def slow_replace(path: Path, text: str) -> None:
        writing.set()
        time.sleep(0.3)  # the first edit has read and not yet written
        replace(path, text)

    monkeypatch.setattr(spec_edit, "_replace", slow_replace)
    results = {}
    first = threading.Thread(
        target=lambda: results.update(apple=spec_edit.add_object(spec, "apple", "apple_01_objaverse_robolab", on=TABLE))
    )
    first.start()
    assert writing.wait(60)
    results["pear"] = spec_edit.add_object(spec, "pear", "apple_02_objaverse_robolab", on=TABLE)
    first.join(60)

    assert all(result.ok for result in results.values()), results
    ids = [obj["id"] for obj in yaml.safe_load(scene_of(spec).read_text())["objects"]]
    assert ids[-2:] == ["apple", "pear"]
