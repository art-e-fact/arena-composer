# Assets

An asset is something a [spec](specs.md), the YAML that describes an
[IsaacLab-Arena](https://isaac-sim.github.io/IsaacLab-Arena/main/index.html) environment, puts in
its scene: a robot, a background such as a table or a kitchen, or an object. A spec can name the
assets that come with Arena, NVIDIA's SimReady props, and the assets your own project registers.
This page covers how to find an asset, where each kind comes from, and where its files are kept.

## Finding an asset

- **In the [visual editor](editor.md)**, the asset browser lists the robots, the backgrounds and
  the objects in folders, each with its picture where it has one
  ([Add an object](editor.md#add-an-object)).
- **[Your agent](agents.md)** searches the same list with its `search_assets` tool.

A search finds the assets whose name, tags or file name hold every word you type. The list leaves
out a few assets that a spec can still name, such as lights.

## Arena's assets

Arena comes with robots, backgrounds and objects, and a spec names each by its `registry_name`
([Arena's assets](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/concepts/scene/concept_assets_design.html)).
Which ones exist comes from the Arena you have installed. The browser shows them under
*Arena › Objects*, *Backgrounds* and *Robots*.

## SimReady props

[SimReady](https://developer.nvidia.com/omniverse/simready-assets) props are 3D assets that NVIDIA
has made ready for simulation. A spec can name about 2,200 of them as objects. They come from two
places:

- about 1,500 from the NVIDIA server that holds Isaac Sim's own assets;
- about 700 more from [SimReady Central](https://huggingface.co/datasets/nvidia/simready-assets),
  a dataset on Hugging Face, licensed
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The details of a Central prop give
  the credit to keep with whatever you share that uses it.

The props show in the browser and the search after they are listed once, which needs the network:

- **The ⟳ button in the asset browser's header** lists them and fetches their pictures. That takes
  a couple of minutes and about 830 MB of downloads, once.
- **Your agent's `reindex_assets` tool** lists them without the pictures, in about a minute.

In a spec, every prop has the same `registry_name`, and its `params` name the prop's file:

```yaml
objects:
- id: plywood_crate
  registry_name: simready_usd_object
  params:
    usd_path: https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.0/Isaac/SimReady/Industrial/Warehouse/Containers/Plywood_Crate_B01_01/sm_crate_plywood_b01_01.usd
```

The visual editor and your agent's `add_object` tool write this entry for you. The prop's files are
downloaded the first time a spec that names it is solved. Arena loads a prop as exactly one rigid
body, so a prop whose file holds none, or several, is refused when the spec is solved.

## Your project's assets and kinds

Assets, relation kinds and task kinds that your project registers with Arena in its own Python code
appear once the module that registers them is imported. Name the module in one of two ways:

- `--import MODULE`, when you run `arena-view`, `arena-render` or `arena-resolve-layout`;
- the environment variable `ARENA_COMPOSER_IMPORTS`, which the same commands read, with `:`
  between modules.

Your agent's server takes no options, so it reads only the variable. [Set up](agents.md#set-up)
covers how to set it for the server.

When a spec names something that nothing has registered, and no registered name is close to it, the
error in the visual editor and from your agent's `check_spec` tool says to import the module that
registers it ([Reading an error](errors.md#reading-an-error)).

## Where downloads are kept

| What | Where | What moves it |
| --- | --- | --- |
| The USD files and pictures of assets, and the list of SimReady props | `~/.cache/arena-composer/usd` | `--asset-cache DIR`, or the environment variable `ARENA_COMPOSER_ASSET_CACHE` |
| SimReady Central props | The Hugging Face cache | The environment variable `HF_HOME` |

An asset's files are downloaded when a solve first needs them, and read from the cache after that.
A SimReady Central prop that is already in the cache is read with no network. Nothing removes a
download from the cache, so it only grows.

## See also

- [The visual editor](editor.md#add-an-object): adding an asset to a scene from the browser.
- [Specs](specs.md#assets-and-ids): how a spec names an asset.
- For contributors: [how the SimReady props are listed](../docs/assets.md).
