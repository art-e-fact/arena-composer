"""Search over both asset sources, and the constructor check that keeps a
validated spec buildable. Against the live registry, like the edits: a search
that stubs it tests the uninteresting half."""

from __future__ import annotations

import socket
import sys
from pathlib import Path

import pytest

from arena_composer import catalog, simready


def test_a_remote_asset_is_found_with_the_params_to_add_it(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(simready, "index_path", lambda: tmp_path / "index.json")
    folder = f"{simready.PREFIX}Residential/Kitchen/Baskets/Plastic_Basket_A01"
    monkeypatch.setattr(
        simready,
        "list_keys",
        lambda: [f"{folder}/sm_misc_basket_plastic_a01_01.usd", f"{folder}/.thumbs/256x256/sm_misc_basket_plastic_a01_01.usd.png"],
    )
    spray_gun = simready.RemoteAsset(
        name="paint_supplies_spraygun_b01",
        category="Central/paint",
        key="paint_supplies_spraygun_b01/simready_usd/sm_paint_supplies_spraygun_b01_01.usd",
        revision="faaa6cea782d370b0b73408674507ad9f7835484",
    )
    listed = simready.Central(spray_gun.revision, [spray_gun], [])
    monkeypatch.setattr(simready, "central", lambda bucket, known: listed)
    simready.build()

    # A Central prop is found by its words run together, and says whose it is.
    (hit,) = [asset for asset in catalog.search("spray gun") if asset.params]
    assert hit.params == {"usd_path": spray_gun.usd_path}
    assert hit.credit == simready.CENTRAL_CREDIT and "central" in hit.tags

    # The folder name, the category and the layer's file name all count.
    for query in ("plastic basket", "kitchen basket", "sm_misc"):
        (hit,) = [asset for asset in catalog.search(query) if asset.params]
        assert hit.name == "Plastic_Basket_A01", query
    assert hit.registry_name == "simready_usd_object"
    assert hit.role == "object" and hit.object_type == "rigid"
    assert hit.params == {"usd_path": hit.usd_path}
    assert hit.usd_path.startswith(simready.ROOT)


def test_without_an_index_search_is_the_registry(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(simready, "index_path", lambda: tmp_path / "none.json")
    assert catalog.remote() == ()
    assert catalog.search("banana")[0].registry_name == "banana_ycb_robolab"


def test_listing_assets_stays_off_the_network(monkeypatch):
    # Lightwheel's assets resolve their USD by asking its server when read.
    def offline(*args, **kwargs):
        raise OSError("no network in this test")

    monkeypatch.setattr(socket, "getaddrinfo", offline)
    catalog.catalog.cache_clear()
    microwave = next(asset for asset in catalog.catalog() if asset.registry_name == "microwave")
    assert microwave.usd_path is None


def test_only_the_generic_simready_object_needs_a_param():
    from isaaclab_arena.assets.registries import AssetRegistry

    simready = AssetRegistry().get_asset_by_name("simready_usd_object")
    banana = AssetRegistry().get_asset_by_name("banana_ycb_robolab")
    # Arena fills `name` from the entry's id.
    assert catalog.missing_params(simready, {}, given=("name",)) == ["usd_path"]
    assert catalog.missing_params(simready, {"usd_path": "x.usd"}, given=("name",)) == []
    assert catalog.missing_params(banana, {}, given=("name",)) == []


def test_a_kind_lists_the_params_no_control_edits():
    """A tuple range or a list of ids gets no form field, but a text edit can
    still set it, so the kind says it is there and what shape it has."""
    by_name = {kind.name: kind for kind in (*catalog.relations(), *catalog.tasks())}
    assert by_name["GoalPoseTask"].other_params["target_x_range"] == {
        "type": "tuple[float, float] | None",
        "required": False,
        "default": None,
    }
    assert by_name["LiftObjectTaskRL"].other_params["target_z_delta"]["default"] == [0.2, 0.4]
    assert by_name["SortMultiObjectTask"].other_params["pick_up_object_list"] == {
        "type": "list[Asset]",
        "required": True,
        "default": None,
        "needs": "Asset",
    }
    assert "pick_up_object" not in by_name["PickAndPlaceTask"].other_params, "a field was listed twice"


def test_a_limit_either_side_of_which_may_be_open_is_a_range():
    """position_limits_box takes each axis as a [min, max] pair, None for an open side: a field
    of its own. A tuple whose sides cannot be None, such as `target_x_range`, is not one."""
    box = next(kind for kind in catalog.relations() if kind.name == "position_limits_box")
    fields = {field.name: field for field in box.fields}
    assert [fields[name].kind for name in ("x_limits", "y_limits", "z_limits")] == ["range"] * 3
    assert (fields["x_limits"].default, fields["x_limits"].optional) == ([None, None], False)
    assert not box.other_params


def test_a_task_param_naming_a_node_says_the_class_it_needs():
    """The task asserts the class as Arena builds it, once Isaac Sim has
    started. Told only `node_ref`, agents opened a banana as a door."""
    fields = {(kind.name, field.name): field for kind in catalog.tasks() for field in kind.fields}
    for kind, param, needs in [
        ("OpenDoorTask", "openable_object", "Openable"),
        ("PlaceUprightTask", "placeable_object", "Placeable"),
        ("TurnKnobTask", "turnable_object", "Turnable"),
        ("LiftObjectTaskRL", "embodiment", "EmbodimentBase"),
        ("PickAndPlaceTask", "destination_object", "Asset"),
    ]:
        assert (fields[kind, param].kind, fields[kind, param].needs) == ("node_ref", needs), (kind, param)
    assert fields["PickAndPlaceTask", "destination_object"].optional
    assert not any(field.needs for field in fields.values() if field.kind != "node_ref")
    # Arena passes a relation its params as they are written, so none names a node.
    assert not any(field.kind == "node_ref" for kind in catalog.relations() for field in kind.fields)


#: A plugin's module registering an asset, a banana under another name.
WIDGET = """\
from isaaclab_arena.assets.object_library import BananaYcbRobolab
from isaaclab_arena.assets.register import register_asset

print("registering")


@register_asset
class Widget(BananaYcbRobolab):
    registry_name = "composer_test_widget"
"""


def test_a_plugins_assets_are_found_and_its_prints_kept_off_stdout(install_plugins, capsys):
    install_plugins({"composer_test_widget": WIDGET})
    catalog.load_plugins()
    assert [asset.registry_name for asset in catalog.search("composer_test_widget")] == ["composer_test_widget"]
    assert capsys.readouterr() == ("", "registering\n")


def test_a_plugin_that_raises_is_one_refusal_naming_it_each_time(install_plugins):
    """Arena leaves itself unloaded after a plugin raises, and tries again on its next lookup, as
    `load_plugins` does."""
    install_plugins({"composer_test_broken": 'raise RuntimeError("no licence")\n'})
    for _ in range(2):
        with pytest.raises(ImportError) as refused:
            catalog.load_plugins()
        assert str(refused.value) == (
            "Arena plugin 'composer_test_broken = composer_test_broken' does not import: RuntimeError: no licence"
        )


def test_a_plugin_may_not_start_isaac_sim(install_plugins):
    """One that only probes for it loads: Isaac Lab's own probe catches `ModuleNotFoundError`. Arena
    loads plugins in name order, so the probe goes first."""
    install_plugins(
        {
            "composer_test_probe": "try:\n    import isaacsim\nexcept ModuleNotFoundError:\n    pass\n",
            "composer_test_start_kit": "import isaacsim.core.api\n",
        }
    )
    with pytest.raises(ImportError) as refused:
        catalog.load_plugins()
    assert str(refused.value).startswith(
        "Arena plugin 'composer_test_start_kit = composer_test_start_kit' does not import:"
        " ModuleNotFoundError: isaacsim: arena-composer runs without Isaac Sim"
    )
    assert "composer_test_probe" in sys.modules and "isaacsim" not in sys.modules
