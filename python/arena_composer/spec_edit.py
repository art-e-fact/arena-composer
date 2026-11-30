"""Structured edits to an ArenaEnvGraphSpec YAML, validated before they land.

The agent editing these files already has Read and Edit, and for reading a spec
those are better than anything here — the YAML is short and exact. What it does
not have is the two things this module adds:

* **Where an edit belongs.** A task spec includes a scene through
  ``external_yaml`` — one file, or a list of them — and Arena merges them
  without overrides: a value lives in exactly one file, mappings merge key by
  key, and lists of entries with an ``id`` join in file order. An edit goes to
  the file that holds the value it names, see :meth:`SpecFiles.locate`, and a
  new entry of a list several files hold to the one holding its kin, see
  :meth:`SpecFiles.owner`.
* **What an edit drags with it.** Removing an object also has to remove the
  relations that name it and the object references inside it, and renaming one
  — an object's, the embodiment's, or the background's — has to carry every
  slot that holds its id (see :func:`_id_slots`), or the spec stops loading
  with a dangling reference. Switching the embodiment's or the background's
  ``registry_name`` has to shed the params the new one does not take, or the
  spec stops building.

Every edit is checked against the merged spec before either file is written, so
a rejected edit leaves the pair on disk exactly as it was. A spec that is already
broken is refused only for what the edit introduces — see :func:`_introduced` —
or an agent with two problems to fix could fix neither.
"""

from __future__ import annotations

import copy
import difflib
import functools
import inspect
import io
import os
import re
import shutil
import sys
import tempfile
import threading
import types
import typing
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple

import yaml
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedSeq
from ruamel.yaml.representer import RoundTripRepresenter

#: Key through which a task spec includes its scene.
INCLUDE = "external_yaml"

#: The top-level keys that make up the scene; every other key is the task's or
#: the run's. See :meth:`SpecFiles.owner`.
_SCENE_KEYS = frozenset({"embodiment", "background", "objects", "object_sets", "object_references", "relations"})

#: The placement seed every command and tool solves with when neither it nor
#: the spec's `placer_params.placement_seed` names one.
DEFAULT_SEED = 42


class SpecError(Exception):
    """A spec that validates but names an asset the sim could not use. One
    line per asset, since a scene wrong in one place is often wrong in two.

    Raised by :mod:`arena_composer.resolve_layout`, and defined here with
    ``DEFAULT_SEED`` so the MCP server and ``arena-view`` can name both at
    import without paying for Arena's solver before their first solve.
    """

    def __init__(self, errors: list[str]) -> None:
        super().__init__("\n".join(errors))
        self.errors = errors


def reasons(error: Exception) -> list[str]:
    """What stopped a resolve, as lines to act on: `SpecError`'s own, one per
    object, and for anything else Arena raises on a spec that does not read,
    validate or build — not YAML, a name the registry does not know, a
    placement that fails — its type and message, as `arena-view`'s toast
    gives them."""
    return error.errors if isinstance(error, SpecError) else [f"{type(error).__name__}: {error}"]


#: Strings that have to go out quoted.
#:
#: Arena loads these files with PyYAML, which reads YAML 1.1, where a bare
#: ``on`` is the boolean true. ruamel writes YAML 1.2, where it is the string
#: it looks like. Write the ``on`` relation kind unquoted and it comes back a
#: bool, and the spec stops loading.
YAML_11_BOOLEANS = frozenset("y yes n no true false on off".split())


def _represent_str(representer: Any, value: str) -> Any:
    """Quote a string YAML 1.1 would otherwise read as a boolean."""
    style = "'" if value.lower() in YAML_11_BOOLEANS else None
    return representer.represent_scalar("tag:yaml.org,2002:str", value, style=style)


def _represent_float(representer: Any, value: float) -> Any:
    """Write an exponent with a dot before it, ``1.0e-05``, which PyYAML reads
    as the float it is. ruamel writes ``1e-05``, valid YAML 1.2 but a string to
    YAML 1.1: a task param refused as an unknown node, a relation param wrong
    without a word. Only for a float an edit adds; one read from the file keeps
    the spelling it has."""
    node = RoundTripRepresenter.represent_float(representer, value)
    mantissa, exponent, power = node.value.partition("e")
    if exponent and "." not in mantissa:
        node.value = f"{mantissa}.0e{power}"
    return node


def _represent_none(representer: Any, _value: None) -> Any:
    """Write None as ``null``, which is both what Arena's own writer emits and
    what these specs are authored with. ruamel's default is an empty value,
    which would rewrite every ``reference: null`` line an edit passes over."""
    return representer.represent_scalar("tag:yaml.org,2002:null", "null")


@dataclass
class Result:
    """What an edit did, or why it did nothing.

    Returned rather than raised: a spec an agent got wrong is the normal case
    and the message is the useful half, so it travels as data it can act on.
    """

    ok: bool
    #: Files actually rewritten.
    wrote: list[str] = field(default_factory=list)
    #: One line per change, in the order they were made.
    changed: list[str] = field(default_factory=list)
    #: What refused the edit: the problems it would introduce.
    errors: list[str] = field(default_factory=list)
    #: What was wrong with the spec before the edit and still is, whether the
    #: edit landed or not. `ok` says only whether the edit landed.
    remaining_errors: list[str] = field(default_factory=list)

    @classmethod
    def failed(cls, *errors: str) -> Result:
        return cls(ok=False, errors=list(errors))


def check(path: Path) -> Result:
    """Validate the spec at `path` as Arena will read it, writing nothing.

    The check every edit passes before it lands, on the text as it is on
    disk — so a hand edit is judged by the bytes Arena's YAML 1.1 reader will
    see, a bare ``on`` included — and the same :class:`Result`: `ok` with
    nothing in `errors` for a spec that validates.
    """
    files = _files(path)
    if isinstance(files, Result):
        return files
    errors = files.validate({file: file.read_text(encoding="utf-8") for file in files.documents})
    return Result(ok=not errors, errors=errors)


def check_entry(path: Path) -> None:
    """Fail with a way to find its task when `path` is a scene: a file with
    neither a ``task`` nor an include of its own.

    A scene validates only merged with a task that includes it, and several
    tasks can include one scene, so which to load is the caller's to name. The
    message ends with a regex for the include line, to search the specs with.

    A file that does not read as YAML is not known to be a scene, and is left
    to whoever reads it next — an edit, or Arena's loader — which refuses it
    naming the file and the line.
    """
    try:
        document = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return
    if isinstance(document, dict) and "task" not in document and INCLUDE not in document:
        # The include's own line, or an item of a list of them, block or flow.
        pattern = rf"""({INCLUDE}:|(^|\s)-|[\[,])\s*['"]?(\S*/)?{re.escape(Path(path).name)}"""
        raise ValueError(
            f"{path} has no `task`, so it is a scene: pass the task YAML that includes it through `{INCLUDE}`."
            f" To find one, search the specs for the regex {pattern}"
        )


class SpecFiles:
    """A spec and the scenes it includes, held as round-trip YAML documents.

    Loaded together because that is the unit validation applies to: a change to
    the scene can only be judged against the task that includes it.
    """

    def __init__(self, path: Path) -> None:
        self.yaml = YAML()
        self.yaml.preserve_quotes = True
        # ruamel wraps at 80 columns by default, which would refold every task
        # description longer than that — leaving a trailing space at the break —
        # the first time any edit passes over the file. An edit rewrites only
        # what it was asked to.
        self.yaml.width = 4096
        # Class-wide: ruamel keeps representers on the class, so every round-trip
        # YAML in this process writes these three types this way.
        self.yaml.representer.add_representer(str, _represent_str)
        self.yaml.representer.add_representer(float, _represent_float)
        self.yaml.representer.add_representer(type(None), _represent_none)
        self.path = Path(path).resolve()
        self.documents: dict[Path, Any] = {self.path: self._read(self.path)}

        include = self.documents[self.path].get(INCLUDE)
        spellings = [include] if isinstance(include, str) else include
        if include is not None and not (
            isinstance(spellings, list) and spellings and all(isinstance(spelling, str) for spelling in spellings)
        ):
            raise ValueError(f"'{INCLUDE}' must be a file path or a non-empty list of them, got {include!r}")
        #: Each included file, as the include spells it, in the order Arena merges them.
        self.spellings: dict[Path, str] = {}
        for spelling in spellings or []:
            included = (self.path.parent / spelling).resolve()
            if included in self.spellings:
                raise ValueError(
                    f"'{INCLUDE}' lists {included} twice, as {self.spellings[included]!r} and {spelling!r}:"
                    " Arena merges it twice, and every value in it conflicts with itself"
                )
            self.spellings[included] = spelling
            self.documents[included] = self._read(included)

    @property
    def merge_order(self) -> list[Path]:
        """The files in the order Arena merges them: the includes, then the spec."""
        return [*self.spellings, self.path]

    def _read(self, path: Path) -> Any:
        with path.open(encoding="utf-8") as handle:
            document = self.yaml.load(handle)
        if not isinstance(document, dict):
            raise ValueError(f"{path}: env graph spec must be a mapping")
        return document

    def owner(self, key: str) -> Path:
        """The file that holds `key`, or the one an edit should add it to.

        A key goes with its kin: the scene's keys together, the task's with the
        run's settings. One in more than one file — a list of entries Arena
        joins across them — is the last of them that holds its kin too, else
        the last in merge order. RoboLab's tasks include their scene and a file
        of settings every task shares, both holding `objects`: a new object
        goes to the scene, beside the `on` that places it, and not into every
        task. So does one added to a task holding objects of its own and
        nothing else of the scene, since its `on` can go only to the scene's
        `relations`: Arena joins no list without ids. A key nobody has goes to
        a file holding its kin — so a missing ``task`` is the task file's to
        fix, and a first ``cli_override_specs`` lands beside the task, where the
        template keeps it. Arena's gear specs, before 0.3.1, put the scene in
        the entry file and `env_cfg_override` in the include, and this follows
        that layout too.
        """

        def kin(document: Any) -> bool:
            scene = key in _SCENE_KEYS
            return any((other in _SCENE_KEYS) == scene for other in document if other not in (key, INCLUDE))

        holders = [path for path in self.merge_order if key in self.documents[path]]
        if holders:
            return next((path for path in reversed(holders) if kin(self.documents[path])), holders[-1])
        return next((path for path, document in self.documents.items() if kin(document)), self.path)

    def locate(self, steps: list[Any]) -> tuple[Path, list[Any]]:
        """The file an edit at `steps`, a path into the merged spec, lands in,
        and the path within that file.

        Walked as Arena merges: a key goes to the files holding it, and an
        index into a list of entries joined across files to the one entry it
        names, renumbered within its file. Where the walk runs out — a key or
        an entry no file has yet — the edit lands in the last file holding
        what it got to, and a top-level key no file has where :meth:`owner`
        puts it.
        """
        if not any(steps[0] in document for document in self.documents.values()):
            return self.owner(str(steps[0])), list(steps)
        holders = [(path, self.documents[path]) for path in self.merge_order]
        local: list[Any] = []
        for step in steps:
            if isinstance(step, int) and not isinstance(step, bool):
                deeper, index = [], step
                for path, node in holders:
                    if isinstance(node, list):
                        if 0 <= index < len(node):
                            deeper = [(path, node[index])]
                            break
                        index -= len(node)
                step = index
            else:
                deeper = [(path, node[step]) for path, node in holders if isinstance(node, dict) and step in node]
            if not deeper:
                break
            holders = deeper
            local.append(step)
        return holders[-1][0], local + list(steps[len(local) :])

    def value(self, steps: list[Any]) -> Any:
        """What the merged spec holds at `steps`, or None where nothing is."""
        path, local = self.locate(steps)
        try:
            return _walk(self.documents[path], local)
        except (KeyError, IndexError, TypeError):
            return None

    def entries(self, key: str) -> list[dict[str, Any]]:
        """The entries of the list under `key`, joined across the files as Arena joins them."""
        return [entry for path in self.merge_order for entry in _entries(self.documents[path], key)]

    def section(self, key: str) -> list[Any]:
        """The list stored under `key`, created in its owning file if absent.
        A `TypeError` when a hand edit left something else there, which the
        edits answer as a refusal."""
        document = self.documents[self.owner(key)]
        if not document.get(key):
            document[key] = []
        if not isinstance(document[key], list):
            raise TypeError(f"{key} is not a list, so nothing can be added to it")
        return document[key]

    def merged(self, documents: dict[Path, Any] | None = None) -> dict[str, Any]:
        """`documents` as Arena would merge them, ready to validate."""
        # Arena's own merge, so the include's rules stay defined in one place.
        from isaaclab_arena.environment_spec.arena_env_graph_yaml_loader import _merge_env_graph_dicts

        documents = self.documents if documents is None else documents
        for path in self.spellings:
            if isinstance(documents[path], dict) and INCLUDE in documents[path]:
                raise ValueError(f"Nested '{INCLUDE}' is not allowed; only the entry spec may declare one: {path}")
        entry = {key: value for key, value in documents[self.path].items() if key != INCLUDE}
        return _merge_env_graph_dicts([(str(path), documents[path]) for path in self.spellings] + [(str(self.path), entry)])

    def validate(self, texts: dict[Path, str]) -> list[str]:
        """Problems with the spec `texts` would produce, empty when it is good.

        Checked by reading `texts` back with PyYAML rather than by validating
        the documents in memory, because PyYAML is what Arena will read the
        file with and the two do not always agree — see ``YAML_11_BOOLEANS``.
        A spec that only validates before it is written is not validated.
        """
        merged = self._read_back(texts)
        return merged if isinstance(merged, list) else self.explain(self._problems(merged), merged)

    def _read_back(self, texts: dict[Path, str]) -> dict[str, Any] | list[str]:
        """`texts` merged as Arena reads them, or the one line saying why they
        do not read."""
        try:
            return self.merged({path: yaml.safe_load(text) for path, text in texts.items()})
        except Exception as error:
            return [f"{type(error).__name__}: {error}"]

    def _problems(self, merged: dict[str, Any]) -> list[str]:
        """What Arena's validator refuses in `merged`, then what it leaves to
        the build and this module checks for it — off the merged dict, so a
        spec the validator refuses is checked for those too, and an edit on
        it is judged on both (see :func:`_introduced`)."""
        from isaaclab_arena.environment_spec.arena_env_graph_spec import ArenaEnvGraphSpec
        from pydantic import ValidationError

        errors = []
        try:
            ArenaEnvGraphSpec.from_dict(merged)
        except ValidationError as error:
            # Not `str(error)`: that quotes the whole merged spec back as the
            # offending input, burying the one sentence worth reading.
            errors = [_message(entry) for entry in error.errors()]
        except Exception as error:
            # Arena asserts outside pydantic too, e.g. on a duplicate key
            # across the include.
            errors = [f"{type(error).__name__}: {error}"]
        # Arena's after-validators run only once every field is right, and stop
        # at the first failure: `_assert_problems` finds what they would, on
        # any spec, each at the entry to fix, and stands in for their lines.
        errors = [line for line in errors if not any(mark in line for mark in _ASSERTS)]
        return errors + _assert_problems(merged) + _build_problems(merged)

    def write(self, changed: list[str], touched: tuple[str, ...] = ()) -> Result:
        """Validate the text an edit produced, then write the files it changes.

        A spec that was good before is refused for anything wrong after. One
        that was already broken is refused only for what the edit introduces,
        and what was wrong before travels as `remaining_errors` — on the
        refusal, and on the edit that landed. `touched` names the paths the
        edit wrote, ``objects.3``, for :func:`_introduced` to tell its problems
        from older ones that read the same.
        """
        texts = {path: self._dump(document) for path, document in self.documents.items()}
        after_spec = self._read_back(texts)
        if isinstance(after_spec, list):
            return Result.failed(*after_spec)
        introduced, remaining = self._problems(after_spec), []
        if introduced:
            before_spec = self._read_back({path: path.read_text(encoding="utf-8") for path in self.documents})
            if isinstance(before_spec, list):
                # The pair on disk does not read — a hand edit left a key in
                # both files — so there is nothing to compare with: an edit
                # that makes it read lands, and all that is wrong remains.
                introduced, remaining = [], introduced
            elif before := self._problems(before_spec):
                introduced, remaining = _introduced(before_spec, after_spec, before, introduced, touched)
        remaining = self.explain(remaining, after_spec)
        if introduced:
            return Result(ok=False, errors=self.explain(introduced, after_spec), remaining_errors=remaining)

        wrote = []
        for path, text in texts.items():
            if text != path.read_text(encoding="utf-8"):
                try:
                    _replace(path, text)
                except OSError as error:
                    # The pair is replaced a file at a time, so one may
                    # already be: `wrote` says which.
                    return Result(ok=False, wrote=wrote, errors=[f"{type(error).__name__}: {error}"])
                wrote.append(str(path))
        return Result(ok=True, wrote=wrote, changed=changed, remaining_errors=remaining)

    def explain(self, lines: list[str], spec: Any) -> list[str]:
        """`lines`, the problems with the merged `spec`, as an agent can act on
        them: each starts with the file to fix, where the spec is two, spelled
        as the include spells it; and a name, kind or id nothing declares
        comes with the closest that are — or, for a name nothing registered
        is close to, with how to import what registers it.
        """
        explained = []
        for line in lines:
            if hint := _hint(line, spec):
                # Arena's own lines are sentences; the hint follows as one.
                line = f"{line} {hint[0].upper()}{hint[1:]}" if line.endswith(".") else f"{line}; {hint}"
            explained.append(self._file_of(line) + line)
        return explained

    def _file_of(self, line: str) -> str:
        """The prefix naming the file that owns what `line` is about, or none."""
        if not self.spellings:
            return ""
        from isaaclab_arena.environment_spec.arena_env_graph_spec import ArenaEnvGraphSpec

        steps = next((list(steps) for pattern, steps in _SECTIONS if (match := pattern.match(line))), None)
        if steps == ["object_references"]:
            # Joined across the files: the entry the line names is the one to fix.
            ids = [entry.get("id") for entry in self.entries("object_references")]
            steps += [ids.index(match[1])] if match[1] in ids else []
        if steps is None and (match := re.match(r"\w+(\.\w+)*(?=[.:])", line)):
            steps = [int(step) if step.isdigit() else step for step in match[0].split(".")]
        # A key Arena has no field for is named only where a file holds it.
        if not steps or (
            steps[0] not in ArenaEnvGraphSpec.model_fields and not any(steps[0] in doc for doc in self.documents.values())
        ):
            return ""
        owner = self.locate(steps)[0]
        return f"{self.path.name if owner == self.path else self.spellings[owner]}: "

    def _dump(self, document: Any) -> str:
        buffer = io.StringIO()
        self.yaml.dump(document, buffer)
        return buffer.getvalue()

    def asset_ids(self) -> list[str]:
        """Every id an edit can refer to, in the order the spec declares them.
        Off the documents as they are, not merged: a pair a hand edit left
        with a value in two files still has ids, and the write says what is
        wrong with the pair."""
        ids = [self.value(["embodiment", "id"]), self.value(["background", "id"])]
        ids += [entry.get("id") for key in _ID_SECTIONS for entry in self.entries(key)]
        return [node_id for node_id in ids if node_id]


def _replace(path: Path, text: str) -> None:
    """Write `text` over `path` whole: into a file beside it, then renamed over
    it, so a reader — `arena-view`'s watcher, Arena, an editor — finds the old
    file or the new one, never half of either."""
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        shutil.copymode(path, temporary)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


#: Arena's lines that name no path, and the path into the spec each is about.
_SECTIONS = (
    (re.compile(r"Relation\["), ("relations",)),
    (re.compile(r"Object reference '([^']*)'"), ("object_references",)),
    (re.compile(r"Task '"), ("task", "subtasks")),
    (re.compile(r"CLI override '"), ("cli_override_specs",)),
)

#: A name or id an error line says nothing declares, and where to look for the
#: ones that are: a registry, or the spec's own ids.
_UNKNOWN = (
    (re.compile(r"Unknown asset registry_name '([^']*)'"), "asset"),
    (re.compile(r"Unknown relation kind '([^']*)'"), "relation"),
    (re.compile(r"Unknown task kind '([^']*)'"), "task"),
    (re.compile(r"invalid parent '([^']*)'"), "object_references"),
    (re.compile(r"non-swappable asset '([^']*)'"), "cli_override_specs"),
    (re.compile(r"unknown (?:subject|reference|node) '([^']*)'"), "ids"),
    # `_dangling`'s, whose path says which ids the slot takes.
    (re.compile(r"(\w+)\.[\w.]+: '([^']*)' is not "), "slot"),
)

_IMPORT_HINT = (
    "nothing registered is close. A module of the project that registers it has to be imported"
    " first: `--import MODULE`, or ARENA_COMPOSER_IMPORTS in bin/arena-mcp"
)


def _hint(line: str, spec: Any) -> str:
    """What to add to `line` about the name or id it says nothing declares."""
    try:
        for pattern, kind in _UNKNOWN:
            if match := pattern.search(line):
                break
        else:
            return ""
        if kind == "slot":
            section, value = match[1], match[2]
        else:
            section, value = kind, match[1]
        registered = kind in ("asset", "relation", "task")
        if registered:
            from arena_composer import catalog

            names = {
                "asset": lambda: [asset.registry_name for asset in catalog.catalog()],
                "relation": lambda: [relation.name for relation in catalog.relations()],
                "task": lambda: [task.name for task in catalog.tasks()],
            }[kind]()
        else:
            ids, allowed = _id_pools(spec)
            names = allowed.get(section, (ids, ""))[0]
        # The best and any nearly as good: a shared `_ycb_robolab` makes a
        # distant name score well enough to bury the one meant.
        scored = sorted(
            ((difflib.SequenceMatcher(None, value, name).ratio(), name) for name in names if isinstance(name, str)),
            reverse=True,
        )
        close = [name for ratio, name in scored[:3] if ratio >= max(0.6, scored[0][0] - 0.1)]
    except Exception:
        # A hint is a nicety; the line it would have gone on is the answer.
        return ""
    if close:
        return f"did you mean {_either([repr(name) for name in close])}?"
    return _IMPORT_HINT if registered else ""


def _either(options: list[str]) -> str:
    """`options` as a sentence offers them: ``'a', 'b' or 'c'``."""
    return options[0] if len(options) == 1 else f"{', '.join(options[:-1])} or {options[-1]}"


#: What Arena's after-validators say — `ArenaEnvGraphSpec.validate`'s and
#: `CompositeTaskSpec`'s — and `_assert_problems` says in their place. A
#: wording Arena changes falls through, and is reported twice at worst.
_ASSERTS = (
    "Duplicate graph asset ids found",
    "Duplicate cli_override arg",
    "requires exactly one atomic task",
    "requires at least two atomic tasks",
)


def _assert_problems(spec: Any) -> list[str]:
    """What Arena asserts of the spec as a whole — a duplicate id, a duplicate
    CLI arg, a composition that does not fit its subtask count — off the
    merged dict, for the reason :func:`_dangling` is: pydantic runs those
    asserts only once every field is right, and they stop at the first, so
    fixing a field error surfaced one as if the fix had introduced it. Here
    they show on any spec, at the entry to fix, and the compare sees them on
    both sides.
    """
    errors: list[str] = []
    nodes = [(role, spec.get(role)) for role in ("embodiment", "background")] if isinstance(spec, dict) else []
    nodes += [(f"{section}.{index}", entry) for section in _ID_SECTIONS for index, entry in _indexed(spec, section)]
    overrides = [(f"cli_override_specs.{index}", entry) for index, entry in _indexed(spec, "cli_override_specs")]
    for slots, key in ((nodes, "id"), (overrides, "arg")):
        first: dict[str, str] = {}
        for where, entry in slots:
            value = entry.get(key) if isinstance(entry, dict) else None
            if isinstance(value, str) and value in first:
                errors.append(f"{where}.{key}: {value!r} is already the {key} of {first[value]}")
            elif isinstance(value, str):
                first[value] = where
    task = spec.get("task") if isinstance(spec, dict) else None
    composition = task.get("composition") if isinstance(task, dict) else None
    subtasks = task.get("subtasks") if isinstance(task, dict) else None
    if isinstance(subtasks, list) and composition == "atomic" and len(subtasks) != 1:
        errors.append(
            f"task.composition: 'atomic' holds exactly one subtask; this task has {len(subtasks)},"
            " so use sequential or parallel"
        )
    elif isinstance(subtasks, list) and composition in ("sequential", "parallel") and len(subtasks) < 2:
        errors.append(
            f"task.composition: {composition!r} holds at least two subtasks; this task has {len(subtasks)},"
            " so use atomic"
        )
    return errors


def _build_problems(spec: Any) -> list[str]:
    """What fails only when the scene is built, in the merged spec `spec`.

    Arena's validator checks that each name is registered and that each id a
    slot holds is declared, and leaves the rest to the build: whether the
    params bind to the constructor they are passed to, whether an asset is
    the kind its slot holds — a banana validates as the embodiment, and as
    the door a task opens — whether an object reference can be built at all,
    and the ids in a list param, which it skips. What it drops without a word
    — a key no field reads, a placement check nothing registers — the build
    goes ahead without. A name Arena does not know is left to its validator,
    which refuses it by name.

    Each group fails open: one that cannot run, on an Arena that moved its
    internals, says so on stderr and refuses nothing.
    """
    errors = []
    groups = (
        _asset_problems,
        _reference_problems,
        _relation_problems,
        _subtask_problems,
        _value_problems,
        _override_problems,
        _ignored_problems,
        _placer_problems,
    )
    for group in groups:
        try:
            errors += group(spec)
        except Exception as error:
            print(f"arena-composer: {group.__name__} skipped: {type(error).__name__}: {error}", file=sys.stderr)
    return errors


def _asset_problems(spec: Any) -> list[str]:
    """The embodiment's, the background's and each object's params against the
    constructor they are passed to, and the embodiment an embodiment."""
    from isaaclab_arena.assets.background_library import LibraryBackground
    from isaaclab_arena.assets.registries import AssetRegistry
    from isaaclab_arena.embodiments.embodiment_base import EmbodimentBase

    registry = AssetRegistry()
    slots = [(role, spec.get(role) if isinstance(spec, dict) else None) for role in ("embodiment", "background")]
    slots += [(f"objects.{index}", entry) for index, entry in _indexed(spec, "objects")]
    errors = []
    for where, entry in slots:
        name = entry.get("registry_name") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not registry.is_registered(name):
            continue
        cls, params = registry.get_asset_by_name(name), entry.get("params")
        params = params if isinstance(params, dict) else {}
        # Arena fills an object's `name` from its id by `setdefault`, so one the params give is no
        # clash; a library background passes its own whatever the params hold. Nobody else is given one.
        passes_name = where == "background" and _is(cls, LibraryBackground)
        given = ("name",) if passes_name or (where.startswith("objects.") and "name" not in params) else ()
        errors += _binding(f"{where}.params", name, cls, params, given)
        if "instance_name" in params and where != "embodiment":
            # The old spelling of `name`.
            fix = f"Arena passes {name} its 'name' itself; remove it" if passes_name else "Arena renamed it to 'name'"
            errors.append(f"{where}.params.instance_name: {fix}")
        # A factory says it builds a robot only in its tags, which Arena's catalogue reads too.
        robot = issubclass(cls, EmbodimentBase) if isinstance(cls, type) else "embodiment" in getattr(cls, "tags", ())
        if where == "embodiment" and not robot:
            errors.append(f"embodiment.registry_name: {name} is not an embodiment")
    return errors


def _reference_problems(spec: Any) -> list[str]:
    """What Arena asserts as it builds each object reference, and its params
    against the class it builds: a plain reference, or the affordance its one
    joint param makes it."""
    from isaaclab_arena.assets.object_reference import ObjectReference
    from isaaclab_arena.assets.object_type import ObjectType

    # Private API: the params that make a reference an affordance, each its own class.
    from isaaclab_arena.environment_spec.arena_env_graph_conversion_utils import _AFFORDANCE_REFERENCE_CLASSES

    errors = []
    for index, reference in _indexed(spec, "object_references"):
        where, params = f"object_references.{index}", reference.get("params")
        params = params if isinstance(params, dict) else {}
        if not reference.get("prim_path"):
            errors.append(f"{where}.prim_path: a reference is built from the prim it names, and names none")
        joints = [name for name in _AFFORDANCE_REFERENCE_CLASSES if name in params]
        if len(joints) > 1:
            errors.append(f"{where}.params: a reference exposes one affordance, not {' and '.join(joints)}")
            continue
        if joints and reference.get("object_type") != ObjectType.ARTICULATION.value:
            errors.append(f"{where}.object_type: {joints[0]} makes it an articulation; set it to articulation")
        # Arena passes a reference its id as `name`, its `prim_path`, its parent
        # and its `object_type` — the affordance classes fix the last themselves.
        cls = _AFFORDANCE_REFERENCE_CLASSES[joints[0]] if joints else ObjectReference
        label = f"a reference with {joints[0]}" if joints else "a reference"
        errors += _binding(f"{where}.params", label, cls, params, ("name", "prim_path", "parent_asset", "object_type"))
    return errors


def _relation_problems(spec: Any) -> list[str]:
    """Each relation's params against its kind's constructor."""
    from isaaclab_arena.assets.registries import ObjectRelationLibraryRegistry

    registry = ObjectRelationLibraryRegistry()
    errors = []
    for index, relation in _indexed(spec, "relations"):
        kind, params = relation.get("kind"), relation.get("params")
        if not isinstance(kind, str) or not registry.is_registered(kind):
            continue
        cls, params = registry.get_object_relation_by_name(kind), params if isinstance(params, dict) else {}
        # A binary relation's first argument is the reference, which Arena passes.
        given = () if cls.is_unary() else tuple(name for name in inspect.signature(cls.__init__).parameters)[1:2]
        errors += _binding(f"relations.{index}.params", kind, cls, params, given)
        errors += _range_problems(f"relations.{index}.params", kind, params)
    return errors


def _range_problems(where: str, kind: str, params: dict[str, Any]) -> list[str]:
    """The `range` params of relation `kind` against what `params` holds: a
    `[min, max]`, each side a number or null, the min below the max. Arena's
    constructor asserts both, naming the axis but not the relation."""
    from arena_composer import catalog

    fields = next((found.fields for found in catalog.relations() if found.name == kind), ())
    errors = []
    for name in (each.name for each in fields if each.kind == "range" and each.name in params):
        value = params[name]
        if not isinstance(value, list) or len(value) != 2 or not all(side is None or _number(side) for side in value):
            errors.append(f"{where}.{name}: {kind} takes [min, max] here, each a number or null for an open side")
        elif None not in value and value[0] >= value[1]:
            errors.append(
                f"{where}.{name}: {kind} reads it as [min, max], and {value[0]} is not below {value[1]}, so nothing"
                " is ever in it"
            )
    return errors


def _subtask_problems(spec: Any) -> list[str]:
    """Each subtask's params against its kind's constructor, the ids its list
    params hold, which Arena's validator skips and its builder looks up, and
    its kind against the task's composition."""
    from isaaclab_arena.assets.registries import TaskRegistry
    from isaaclab_arena.tasks.no_task import NoTask

    from arena_composer import catalog

    registry = TaskRegistry()
    task = spec.get("task") if isinstance(spec, dict) else None
    composition = task.get("composition") if isinstance(task, dict) else None
    # Arena passes the task's description to an atomic task only.
    given = ("task_description",) if composition == "atomic" else ()
    ids, _ = _id_pools(spec)
    errors = []
    for index, subtask in _indexed(task, "subtasks"):
        kind, params = subtask.get("kind"), subtask.get("params")
        if not isinstance(kind, str) or not registry.is_registered(kind):
            continue
        params, where = params if isinstance(params, dict) else {}, f"task.subtasks.{index}.params"
        cls = registry.get_task_by_name(kind)
        errors += _binding(where, kind, cls, params, given)
        if given and catalog.unexpected_params(cls, dict.fromkeys(given)):
            # Not "make it one of several": that sent agents padding it with a
            # NoTask, which does not build either.
            errors.append(
                f"task.subtasks.{index}.kind: {kind} takes no task_description, which Arena passes the one subtask"
                " of an atomic task, so it cannot be a spec's only subtask: it builds only beside other subtasks"
                " of a sequential or parallel task, and NoTask cannot be one of them"
            )
        # ponytail: NoTask is the one kind Arena registers whose termination has
        # no timeout and no success; another like it needs naming here.
        if composition in ("sequential", "parallel") and issubclass(cls, NoTask):
            errors.append(
                f"task.subtasks.{index}.kind: {kind} has no timeout and no success, so a {composition} task holding"
                " it does not build: Arena sums its subtasks' timeouts into the episode's. Remove it; NoTask builds"
                " only alone, as an atomic task"
            )
        for name in _node_lists(kind) or ():
            value = params.get(name)
            if value is not None and not isinstance(value, list):
                errors.append(f"{where}.{name}: {kind} takes a list of ids here")
                continue
            for item, member in enumerate(value or []):
                if member not in ids:
                    errors.append(f"{where}.{name}.{item}: {member!r} is not an id this spec declares")
        # ponytail: SortMultiObjectTask's own assert, the one list rule Arena's
        # tasks share with nobody. Read the asserts off the task if more appear.
        picked, placed = params.get("pick_up_object_list"), params.get("destination_location_list")
        lists = isinstance(picked, list) and isinstance(placed, list)
        if kind == "SortMultiObjectTask" and lists and len(picked) != len(placed):
            errors.append(
                f"{where}: {kind} pairs each pick_up_object_list entry with a destination_location_list one,"
                f" and has {len(picked)} and {len(placed)}"
            )
    return errors


def _tuple_problems(where: str, kind: str, hints: dict[str, Any], params: dict[str, Any]) -> list[str]:
    """The params `hints` annotates as a run of numbers — a range, a position,
    a quaternion — against what `params` holds: that many, and a range's min
    not above its max. Arena passes them through, and a step unpacks them."""
    errors = []
    for name, value in params.items():
        runs = [typing.get_args(branch) for branch in _branches(hints.get(name)) if typing.get_origin(branch) is tuple]
        numbers = runs[0] if runs and runs[0] and all(member in (float, int) for member in runs[0]) else ()
        if not numbers or value is None or isinstance(value, str):
            continue  # a string is an id to Arena, which says so
        ranged = name.endswith("_range") and len(numbers) == 2
        if not isinstance(value, list) or len(value) != len(numbers) or not all(_number(item) for item in value):
            shape = ", [min, max]" if ranged else ""
            errors.append(f"{where}.{name}: {kind} takes a list of {len(numbers)} numbers here{shape}")
        elif ranged and value[0] > value[1]:
            errors.append(
                f"{where}.{name}: {kind} reads it as [min, max], and {value[0]} is above {value[1]}, so nothing is"
                " ever in it"
            )
    return errors


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


#: The tasks that put a contact sensor on one node, filtered against another,
#: as they are built: the params naming the two, paired item by item in lists.
#: ponytail: the three constructors that call `get_contact_sensor_cfg`, read
#: off Arena; a fourth needs a line here.
_CONTACTS = {
    "PickAndPlaceTask": ("pick_up_object", "destination_location"),
    "SortMultiObjectTask": ("pick_up_object_list", "destination_location_list"),
    "ObjectInTask": ("object", "target"),
}

#: An object type as a line says what a node is.
_A_TYPE = {"articulation": "an articulation", "base": "a base", "deformable": "deformable"}


def _value_problems(spec: Any) -> list[str]:
    """What each subtask's constructor asserts of the values its params hold,
    which Arena's validator checks only for naming a declared node: the class
    a node param is annotated with — an Openable, a Placeable — a level the
    knob has, a rigid body to sense contact on and to filter it against, the
    initial pose a lift reads before placement solves one, and the numbers
    in a tuple param."""
    from isaaclab_arena.affordances.turnable import Turnable
    from isaaclab_arena.assets.object_reference import ObjectReference
    from isaaclab_arena.assets.registries import TaskRegistry
    from isaaclab_arena.environment_spec.arena_env_graph_task_conversion_utils import (
        find_node_ref_params_in_signature,
    )

    try:  # Arena main: the RL lift alone reads it (#1750); its LiftObjectTask reads a rest pose as it runs (#1724)
        from isaaclab_arena.tasks.reinforcement_learning.lift_object_task import LiftObjectTaskRL as PoseReadingLift
    except ImportError:  # Arena release/0.4.0: LiftObjectTaskRL is a LiftObjectTask, and both read it
        from isaaclab_arena.tasks.lift_object_task import LiftObjectTask as PoseReadingLift

    from arena_composer import catalog

    registry, nodes = TaskRegistry(), _nodes(spec)
    # Arena gives an anchor the identity pose before it builds the task.
    anchors = {
        subject
        for relation in _entries(spec, "relations")
        if relation.get("kind") == "is_anchor" and isinstance(subject := relation.get("subject"), str)
    }

    def node(node_id: Any) -> _Node | None:
        return nodes.get(node_id) if isinstance(node_id, str) else None

    errors = []
    for index, subtask in _indexed(spec.get("task") if isinstance(spec, dict) else None, "subtasks"):
        kind, params = subtask.get("kind"), subtask.get("params")
        if not isinstance(kind, str) or not registry.is_registered(kind) or not isinstance(params, dict):
            continue
        cls, where = registry.get_task_by_name(kind), f"task.subtasks.{index}.params"
        # Arena resolves the same hints to build the task, so a kind they fail for does not build.
        hints = typing.get_type_hints(cls.__init__)
        errors += _tuple_problems(where, kind, hints, params)
        for name in find_node_ref_params_in_signature(cls):
            needed = catalog.node_classes(hints[name])
            for node_id in _listed(params.get(name)):
                # What a factory builds shows once it is called, which the build does and a check does not.
                if not (built := node(node_id)) or not isinstance(built.cls, type):
                    continue
                if needed and not issubclass(built.cls, needed):
                    errors.append(_class_problem(f"{where}.{name}", kind, needed, node_id, built, nodes))
                elif issubclass(built.cls, Turnable):
                    errors += _level_problems(where, params, node_id, built)
        if kind in _CONTACTS:
            sensor, against = _CONTACTS[kind]
            for on_id, off_id in zip(_listed(params.get(sensor)), _listed(params.get(against))):
                if (on := node(on_id)) and on.object_type in ("articulation", "base"):
                    errors.append(
                        f"{where}.{sensor}: {kind} puts a contact sensor on {on_id!r},"
                        f" {_A_TYPE[on.object_type]}, where it needs a rigid body"
                    )
                off = node(off_id)
                # A reference is filtered against by its prim path, whatever it is.
                articulated = off and off.object_type == "articulation" and not _is(off.cls, ObjectReference)
                if off and (articulated or off.object_type == "deformable"):
                    # An articulation's links are rigid bodies, and a reference to one names its prim.
                    fix = "; name an object reference to the part to use, such as a tray, instead"
                    errors.append(
                        f"{where}.{against}: {kind} filters its contact sensor against {off_id!r},"
                        f" {_A_TYPE[off.object_type]}, where it needs a rigid body or a base"
                        + (fix if articulated else "")
                    )
        lifted = params.get("lift_object") if issubclass(cls, PoseReadingLift) else None
        if (built := node(lifted)) and built.where.startswith(("objects.", "object_sets.")) and lifted not in anchors:
            # A factory may pose what it builds itself, which shows once it is called.
            if built.params.get("initial_pose") is None and isinstance(built.cls, type):
                errors.append(
                    f"{where}.lift_object: {kind} reads the initial pose of {lifted!r} as it is built, before"
                    f" placement solves one, and the spec gives it none; set {built.where}.params.initial_pose,"
                    " as {position_xyz: [x, y, z]}"
                )
    return errors


def _listed(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [value]


def _is(cls: Any, bases: type | tuple[type, ...]) -> bool:
    """`issubclass`, and False for an asset factory: a function, whose product shows only once it is
    called."""
    return isinstance(cls, type) and issubclass(cls, bases)


class _Node(NamedTuple):
    """What Arena builds for an id, as far as a check needs it."""

    #: Its class, or the asset factory, a function, that builds it.
    cls: Any
    #: Its object type, where its class says it without the USD being read.
    object_type: str | None
    #: What it is, as a line says it: `a banana_ycb_robolab`.
    label: str
    #: Its entry: `objects.2`.
    where: str
    params: dict[str, Any]


def _nodes(spec: Any) -> dict[str, _Node]:
    """Each id `spec` declares, as Arena builds it: the class behind a
    `registry_name`, an object set, or the reference its one affordance param
    makes. An entry Arena cannot build — an unregistered name, two
    affordances — is left out, for the checks that name it to report."""
    from isaaclab_arena.assets.deformable_object import DeformableObject
    from isaaclab_arena.assets.object_reference import ObjectReference
    from isaaclab_arena.assets.object_set import RigidObjectSet
    from isaaclab_arena.assets.registries import AssetRegistry

    # Private API: the params that make a reference an affordance, each its own class.
    from isaaclab_arena.environment_spec.arena_env_graph_conversion_utils import _AFFORDANCE_REFERENCE_CLASSES

    registry, nodes = AssetRegistry(), {}
    slots = [(role, spec.get(role)) for role in ("embodiment", "background")] if isinstance(spec, dict) else []
    slots += [(f"objects.{index}", entry) for index, entry in _indexed(spec, "objects")]
    for where, entry in slots:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            continue
        name = entry.get("registry_name")
        if isinstance(name, str) and registry.is_registered(name):
            cls = registry.get_asset_by_name(name)
            # A background's type, and a prop's that names its USD, are set as it is built.
            declared = getattr(inspect.getattr_static(cls, "object_type", None), "value", None)
            kind = "deformable" if _is(cls, DeformableObject) else declared
            nodes[entry["id"]] = _Node(cls, kind, f"a {name}", where, _params(entry))
    for index, entry in _indexed(spec, "object_sets"):
        if isinstance(entry.get("id"), str):
            nodes[entry["id"]] = _Node(RigidObjectSet, "rigid", "an object set", f"object_sets.{index}", _params(entry))
    for index, entry in _indexed(spec, "object_references"):
        params = _params(entry)
        joints = [name for name in _AFFORDANCE_REFERENCE_CLASSES if name in params]
        if not isinstance(entry.get("id"), str) or len(joints) > 1:
            continue
        where = f"object_references.{index}"
        if joints:
            label = f"an object reference with {joints[0]}"
            nodes[entry["id"]] = _Node(_AFFORDANCE_REFERENCE_CLASSES[joints[0]], "articulation", label, where, params)
        else:
            object_type = entry.get("object_type")
            nodes[entry["id"]] = _Node(ObjectReference, object_type, "a plain object reference", where, params)
    return nodes


def _params(entry: dict[str, Any]) -> dict[str, Any]:
    params = entry.get("params")
    return params if isinstance(params, dict) else {}


def _branches(annotation: Any) -> tuple[Any, ...]:
    """The members of a union but None, or `annotation` alone."""
    if typing.get_origin(annotation) in (typing.Union, types.UnionType):
        return tuple(member for member in typing.get_args(annotation) if member is not type(None))
    return (annotation,)


def _class_problem(
    where: str, kind: str, needed: tuple[type, ...], node_id: str, node: _Node, nodes: dict[str, _Node]
) -> str:
    """The line for a task param naming a node of the wrong class, with what
    would do: an id of the spec of the class, the affordance param a
    reference lacks, or the registered assets of the class."""
    from isaaclab_arena.assets.object_reference import ObjectReference
    from isaaclab_arena.assets.registries import AssetRegistry
    from isaaclab_arena.environment_spec.arena_env_graph_conversion_utils import _AFFORDANCE_REFERENCE_CLASSES

    wanted = _a_class(needed)
    line = f"{where}: {kind} needs {wanted} here, and {node_id!r} is {node.label}, which is not one"
    joint = next((name for name, cls in _AFFORDANCE_REFERENCE_CLASSES.items() if issubclass(cls, needed)), None)
    give = f"give it params.{joint}" if joint and issubclass(node.cls, ObjectReference) else ""
    if fits := [repr(other) for other, built in nodes.items() if _is(built.cls, needed)]:
        return f"{line}; did you mean {_either(fits)}" + (f", or to {give}?" if give else "?")
    if give:
        return f"{line}; {give}"
    registry = AssetRegistry()
    registered = [name for name in registry.get_all_keys() if _is(registry.get_asset_by_name(name), needed)]
    options = [repr(name) for name in sorted(registered)[:3]]
    options += [f"an object reference with params.{joint}"] if joint else []
    return f"{line}; {wanted} is {_either(options)}" if options else line


def _a_class(needed: tuple[type, ...]) -> str:
    """`needed` as a line asks for it: ``an Openable``."""
    names = " or ".join(cls.__name__ for cls in needed)
    return f"{'an' if names[0] in 'AEIOU' else 'a'} {names}"


def _level_problems(where: str, params: dict[str, Any], node_id: str, node: _Node) -> list[str]:
    """A knob level a task gives against the levels the knob it names has:
    one past them is never reached, and a reset to one asserts."""
    levels = node.params.get("num_levels", inspect.getattr_static(node.cls, "num_levels", None))
    if not isinstance(levels, int):
        return []
    errors = []
    for name, outcome in (("target_level", "never reached"), ("reset_level", "refused at the first reset")):
        level = params.get(name)
        if _number(level) and not -1 <= level < levels:
            errors.append(
                f"{where}.{name}: {node_id!r} turns through levels -1 to {levels - 1}, so {level} is {outcome}"
            )
    return errors


def _override_problems(spec: Any) -> list[str]:
    """`env_cfg_override` as Arena applies it once the sim has started: its
    syntax over the whole mapping, and under `sim` each field name against
    the simulation config of the spec's physics backend.

    The other top-level keys get the syntax check only, since the env config
    they land in is built with Kit. Values are not type-checked: Arena's
    ``from_dict`` would refuse the gear task's own working override. The
    backend is the spec's `default_physics_backend`; a run's ``--presets``
    can pick the other, and this cannot know that.
    """
    override = spec.get("env_cfg_override") if isinstance(spec, dict) else None
    if not isinstance(override, dict):
        return []  # absent, or not a mapping, which the validator refuses
    # Private API: the two checks apply_env_cfg_override runs first.
    from isaaclab_arena.hydra.config_override import _materialize_targets, _validate_override_syntax

    try:
        _validate_override_syntax(copy.deepcopy(override), path="env")
    except AssertionError as error:
        return [f"env_cfg_override: {error}"]
    sim = override.get("sim")
    if not isinstance(sim, dict) or not all(_imported(target) for target in _targets(sim)):
        # A `_target_` is imported to be resolved, and a module not yet loaded
        # may load Kit, whose EULA prompt waits on a terminal.
        return []
    from isaaclab.sim import SimulationCfg
    from isaaclab_newton.physics import NewtonCfg
    from isaaclab_physx.physics import PhysxCfg

    physics = NewtonCfg() if spec.get("default_physics_backend") == "newton" else PhysxCfg()
    try:
        _materialize_targets(SimulationCfg(physics=physics), copy.deepcopy(sim), path="env.sim", strict=True)
    except (AssertionError, ValueError) as error:
        return [f"env_cfg_override: {error}"]
    return []


#: Keys Arena's validator refuses by name rather than drops.
_REFUSED_KEYS = frozenset({"placement_validators"})


def _ignored_problems(spec: Any) -> list[str]:
    """The keys Arena's validator drops without a word, so the build goes on
    without them: `openable_joint_name` beside a reference's `prim_path`
    rather than in its `params`, `parms:` on an object. pydantic ignores a key
    its model has no field for, and Arena's models say nothing else."""
    from isaaclab_arena.environment_spec.arena_env_graph_spec import ArenaEnvGraphSpec

    return list(_ignored(spec, ArenaEnvGraphSpec, ""))


def _ignored(value: Any, model: type, where: str) -> Iterator[str]:
    """The keys of `value` that `model` would drop, and those of the entries
    under its fields that are models in turn, each at its path."""
    from pydantic import BaseModel

    # A model that forbids extra keys refuses them itself, by name.
    if not isinstance(value, dict) or model.model_config.get("extra", "ignore") != "ignore":
        return
    fields = model.model_fields
    for key in value:
        if key in fields or key in _REFUSED_KEYS:
            continue
        close = difflib.get_close_matches(str(key), list(fields), n=1)
        hint = f"did you mean {close[0]!r}?" if close else f"did you mean params.{key}?" if "params" in fields else ""
        yield f"{where}{key}: Arena ignores this key" + (f"; {hint}" if hint else "")
    for name, info in fields.items():
        inner = _branches(info.annotation)[0]
        listed = typing.get_origin(inner) is list
        inner = next(iter(typing.get_args(inner)), None) if listed else inner
        if not (isinstance(inner, type) and issubclass(inner, BaseModel)):
            continue
        if not listed:
            yield from _ignored(value.get(name), inner, f"{where}{name}.")
        elif isinstance(entries := value.get(name), list):
            for index, entry in enumerate(entries):
                yield from _ignored(entry, inner, f"{where}{name}.{index}.")


def _placer_problems(spec: Any) -> list[str]:
    """The check names `placer_params` gives against the checks there are:
    Arena leaves out a name nothing registers without a word, so a misspelt
    `no_overlap` turns the check off."""
    placer = spec.get("placer_params") if isinstance(spec, dict) else None
    if not isinstance(placer, dict):
        return []
    from isaaclab_arena.relations.validation.pre_physics import get_build_time_checks
    from isaaclab_arena.relations.validation.types import PlacementCheck

    known = sorted({str(check) for check in (*PlacementCheck, *get_build_time_checks())})
    errors = []
    for key in ("enabled_checks", "required_checks"):
        names = placer.get(key)
        for index, name in enumerate(names if isinstance(names, list) else []):
            if isinstance(name, str) and name not in known:
                close = difflib.get_close_matches(name, known, n=1)
                hint = f"did you mean {close[0]!r}?" if close else f"the checks are {', '.join(known)}"
                errors.append(
                    f"placer_params.{key}.{index}: no placement check is called {name!r}, and Arena leaves it out"
                    f" without a word; {hint}"
                )
    return errors


def _targets(value: Any) -> Iterator[Any]:
    """Every Hydra `_target_` under `value`."""
    if isinstance(value, dict):
        if "_target_" in value:
            yield value["_target_"]
        for item in value.values():
            yield from _targets(item)
    elif isinstance(value, list):
        for item in value:
            yield from _targets(item)


def _imported(target: Any) -> bool:
    return isinstance(target, str) and target.rpartition(".")[0] in sys.modules


def _binding(where: str, label: str, cls: type, params: dict[str, Any], given: tuple[str, ...]) -> list[str]:
    """What passing `params` to `cls`, with Arena's `given`, would refuse: a
    required parameter nobody supplies, a key the constructor does not take,
    and a key Arena passes itself."""
    from arena_composer import catalog

    errors = []
    if missing := catalog.missing_params(cls, params, given):
        errors.append(f"{where}: {label} needs {', '.join(missing)}")
    taken = [param.name for param in catalog.parameters(cls) if param.name not in given]
    unexpected = catalog.unexpected_params(cls, params)
    for name in unexpected:
        # An axis's two bounds, which Arena now takes as one pair: difflib
        # finds `x_limits` for `x_min` but not for `x_max`.
        stem, _, end = str(name).rpartition("_")
        if end in ("min", "max") and (pair := f"{stem}_limits") in taken:
            errors.append(f"{where}.{name}: {label} takes no {name!r}; write {pair}: [min, max], null for an open side")
            continue
        close = difflib.get_close_matches(str(name), taken, n=1)
        errors.append(f"{where}.{name}: {label} takes no {name!r}" + (f"; did you mean {close[0]!r}?" if close else ""))
    # Arena passes these whatever the params hold, so the build gets one twice.
    for name in given:
        if name in params and name not in unexpected:
            errors.append(f"{where}.{name}: Arena passes {label} its {name!r} itself; remove it")
    return errors


def _node_lists(kind: Any) -> set[str] | None:
    """The params of task `kind` that list node ids, or None when it is not
    registered, and any list of strings may.

    None too when Arena's helper fails: renames and the before/after compare
    reach it outside `_build_problems`, and fail open as its checks do.
    """
    try:
        from isaaclab_arena.assets.registries import TaskRegistry
        from isaaclab_arena.environment_spec.arena_env_graph_task_conversion_utils import (
            find_node_ref_params_in_signature,
        )

        registry = TaskRegistry()
        if not isinstance(kind, str) or not registry.is_registered(kind):
            return None
        found = find_node_ref_params_in_signature(registry.get_task_by_name(kind))
    except Exception as error:
        print(f"arena-composer: _node_lists skipped: {type(error).__name__}: {error}", file=sys.stderr)
        return None
    return {name for name, listed in found.items() if listed}


#: Held by an edit from its read to its write. Without it, an edit that reads
#: while another is validating writes over that one, and both are told they
#: landed: one process can hold two writers, as a browser editor's panel beside
#: its MCP tools. One lock, not one per file: two tasks can include one scene.
# ponytail: in-process only; `arena-view` beside `arena-mcp` still races, which
# a lock file beside the spec would close.
_WRITING = threading.RLock()


def _one_writer(edit: Any) -> Any:
    """`edit` holding :data:`_WRITING`."""

    @functools.wraps(edit)
    def locked(*args: Any, **kwargs: Any) -> Any:
        with _WRITING:
            return edit(*args, **kwargs)

    return locked


def _files(path: Path) -> SpecFiles | Result:
    """`path` and its scene, or the refusal to make of a pair that does not read.

    A refusal rather than an exception, for the reason :class:`Result` is one:
    a file broken by hand mid-session — not YAML, not a mapping, an include
    that is not there — is the normal case, the message names the file and
    the line, and the loop serving the editor panel has to outlive it.
    """
    try:
        return SpecFiles(path)
    except Exception as error:
        return Result.failed(f"{type(error).__name__}: {error}")


def _message(entry: dict[str, Any]) -> str:
    """One pydantic error as a line an agent can act on."""
    # Arena's validators are bare `assert`s or `ValueError`s, which pydantic
    # reports under these prefixes; the sentence after one is the one the author wrote.
    message = re.sub(r"^(Assertion failed|Value error), ", "", entry["msg"])
    # Arena explains a bare `on` under `kind` itself; any other string field takes this.
    if entry.get("type") == "string_type" and isinstance(entry.get("input"), bool):
        message += (
            "; Arena reads YAML 1.1, where a bare on, off, yes or no is a boolean, so quote it"
        )
    location = ".".join(str(part) for part in entry["loc"])
    return f"{location}: {message}" if location else message


@_one_writer
def add_object(
    path: Path,
    node_id: str,
    registry_name: str,
    on: str | None = None,
    params: dict[str, Any] | None = None,
) -> Result:
    """Add an object to `path`'s scene, optionally resting on another asset.

    Without `on` the object takes no part in placement and lands at the origin,
    which for most scenes means inside the floor. It stays optional because an
    anchored scene may want the object placed by a relation added separately.

    `params` is what the asset needs beyond its name — a SimReady prop's
    `usd_path`, as the catalogue reports it. `registry_name` is checked by
    Arena, not here: its own field validator rejects a name the asset registry
    does not know. What the asset then needs is checked in
    :meth:`SpecFiles.validate`, before the file is written.
    """
    files = _files(path)
    if isinstance(files, Result):
        return files
    known = files.asset_ids()
    if node_id in known:
        return Result.failed(f"id {node_id!r} is already used in this spec")
    if on is not None and on not in known:
        return Result.failed(f"no asset {on!r} to put {node_id!r} on; this spec has {known}")

    try:
        objects = files.section("objects")
        objects.append({"id": node_id, "registry_name": registry_name, "params": dict(params or {})})
        changed, touched = [f"added object {node_id!r} ({registry_name})"], [f"objects.{_appended(files, 'objects')}"]
        if on is not None:
            relations = files.section("relations")
            relations.append({"kind": "on", "subject": node_id, "reference": on, "params": {}})
            changed.append(f"added relation {node_id!r} on {on!r}")
            touched.append(f"relations.{_appended(files, 'relations')}")
    except TypeError as error:
        return Result.failed(str(error))
    return files.write(changed, tuple(touched))


#: Sections whose entries own an id a relation may name. Removing from one of
#: these has to take the relations naming it too.
_ID_SECTIONS = ("objects", "object_sets", "object_references")


@_one_writer
def apply(path: Path, op: str, steps: list[Any], value: Any = None) -> Result:
    """Apply one edit addressed at a path into the merged spec.

    This is the editor's whole write surface. `steps` walks the spec the way it
    reads — ``["relations", 2, "params", "side"]`` — and `op` is one of:

    * ``set`` — replace the leaf `steps` names. Setting an entry's ``id`` — an
      object's, or the embodiment's or background's own — renames it in the
      relations and task params that name it too, and setting the embodiment's
      or background's ``registry_name`` drops the params the new one does not
      take.
    * ``insert`` — append `value` to the list `steps` names. Appending a second
      subtask to an ``atomic`` task switches its composition to ``sequential``,
      since ``atomic`` holds only one.
    * ``remove`` — drop what `steps` names: an entry, with the relations
      naming it and the object references inside it, or a parameter, which
      hands it back to the kind's default. Dropping a task down to one subtask
      switches its composition back to ``atomic``.

    Writing a whole subtask, by ``set`` or ``insert``, points a node param
    naming a node of another class than its kind needs — the menu's
    placeholder — at the first id of that class, see :func:`_fit_node_params`.

    One leaf at a time rather than whole sections, so a key the editor's form
    never shows is not dropped by a write that passes over it. Which file the
    edit lands in, and whether the result validates, are :class:`SpecFiles`'
    problem — a rejected edit leaves both files as they were.
    """
    if not steps:
        return Result.failed("an edit needs a path")

    files = _files(path)
    if isinstance(files, Result):
        return files
    key = str(steps[0])
    holder, local = files.locate(steps)
    document = files.documents[holder]

    value = _ordered(value)

    try:
        if op == "insert":
            # A single step names a top-level list, which may not exist yet,
            # and may be joined across files: the entry goes on the end of
            # the list in the file `SpecFiles.owner` picks.
            target = files.section(key) if len(steps) == 1 else _walk(document, local)
            target.append(value)
            index = _appended(files, key) if len(steps) == 1 else len(target) - 1
            changed = [f"added an entry to {_label(steps)}"]
            if steps == ["task", "subtasks"]:
                changed += _fit_node_params(files, f"task.subtasks.{index}", target[-1])
            if steps == ["task", "subtasks"] and (bumped := _keep_composition_valid(files)):
                changed.append(bumped)
            return files.write(changed, (f"{_label(steps)}.{index}",))

        parent, last = _walk(document, local[:-1]), local[-1]
        if op == "set":
            previous = parent.get(last) if isinstance(parent, dict) else None
            # An id is a name other entries hold, so renaming it has to carry
            # them — the same reason removing it has to drop them. An object's
            # id sits under a list entry (`objects.2.id`); the embodiment's and
            # background's sit directly on the singleton mapping, so they are
            # matched by their exact two-step path rather than by `last`, or a
            # param happening to be called `id` would trigger this too.
            renames_id = (last == "id" and key in _ID_SECTIONS) or steps in (
                ["embodiment", "id"],
                ["background", "id"],
            )
            # Said plainly here, as `add_object` says it: validation would
            # report the duplicate at the other entry.
            if renames_id and previous != value and value in files.asset_ids():
                return Result.failed(f"id {value!r} is already used in this spec")
            parent[last] = value
            changed = [f"set {_label(steps)} to {value!r}"]
            if renames_id and previous and previous != value:
                if renamed := _rename_node(files, previous, value):
                    changed.append(f"renamed {previous!r} in {renamed} place(s)")
            if steps in (["embodiment", "registry_name"], ["background", "registry_name"]) and (
                dropped := _drop_params_not_taken(parent, value)
            ):
                changed.append(f"dropped {key}.params {', '.join(dropped)}, which {value} does not take")
            # A whole subtask: the panel's, of a kind picked from its menu.
            if steps[:2] == ["task", "subtasks"] and len(steps) == 3:
                changed += _fit_node_params(files, _label(steps), parent[last])
            return files.write(changed, (_label(steps),))
        if op == "remove":
            changed = [f"removed {_label(steps)}"]
            # Capture the id before the entry goes, so the cascade can find the
            # relations that named it. Only a whole entry — `objects.2` — owns
            # one; a parameter whose value is a mapping with an `id` does not.
            names_entry = key in _ID_SECTIONS and len(steps) == 2 and isinstance(parent[last], dict)
            node_id = parent[last].get("id") if names_entry else None
            del parent[last]
            # ruamel writes a mapping emptied of a commented key at column 0,
            # which does not parse. A fresh one writes as `{}`; a list has its
            # own trap, see `_emptied`.
            if not parent and len(local) > 1:
                grandparent = _walk(document, local[:-2])
                if isinstance(parent, dict):
                    grandparent[local[-2]] = {}
                else:
                    _emptied(grandparent, local[-2])
            if node_id:
                changed += _drop_dependents(files, node_id)
            if steps[:2] == ["task", "subtasks"] and len(steps) == 3 and (bumped := _keep_composition_valid(files)):
                changed.append(bumped)
            return files.write(changed)
    except (KeyError, IndexError, TypeError, AttributeError) as error:
        return Result.failed(f"{_label(steps)}: {type(error).__name__}: {error}")

    return Result.failed(f"unknown edit {op!r}, expected set, insert or remove")


#: The order an entry's keys read best in, ahead of anything unlisted.
_KEY_ORDER = (
    "id",
    "registry_name",
    "kind",
    "subject",
    "reference",
    "parent_id",
    "prim_path",
    "object_type",
    "members",
    "random_choice",
    "composition",
    "description",
    "subtasks",
    "params",
)


def _ordered(value: Any) -> Any:
    """A value as a spec reads best: a mapping in a fixed key order, and a run
    of numbers on one line, ``[0.5, null]``, as Arena's own specs write one.

    An edit arrives over MessagePack, where a mapping has whatever order the
    sender's map iterated in. These files are read by people, so a written
    entry gets a fixed key order instead of a fresh one each time.
    """
    if isinstance(value, list) and value and all(item is None or _number(item) for item in value):
        numbers = CommentedSeq(value)
        numbers.fa.set_flow_style()
        return numbers
    if not isinstance(value, dict):
        return value
    rank = {key: index for index, key in enumerate(_KEY_ORDER)}
    return {
        key: _ordered(inner)
        for key, inner in sorted(value.items(), key=lambda item: (rank.get(item[0], len(rank)), item[0]))
    }


def _walk(document: Any, steps: list[Any]) -> Any:
    """The value `steps` names, starting from `document`."""
    for step in steps:
        document = document[step]
    return document


def _label(steps: list[Any]) -> str:
    """A path as it reads in the spec, for a change line or an error."""
    return ".".join(str(step) for step in steps)


def _indexed(mapping: Any, key: str) -> list[tuple[int, dict[str, Any]]]:
    """The mapping entries of the list under `key` with their indices, or
    none: these paths run on specs a hand edit may have left in any shape."""
    found = mapping.get(key) if isinstance(mapping, dict) else None
    return [(index, entry) for index, entry in enumerate(found if isinstance(found, list) else []) if isinstance(entry, dict)]


def _entries(mapping: Any, key: str) -> list[dict[str, Any]]:
    return [entry for _, entry in _indexed(mapping, key)]


def _id_slots(spec: Any) -> Iterator[tuple[Any, Any, str]]:
    """Every slot in `spec` — one document, or the merged pair — holding a node
    id, as ``(container, key, path)``: the first two to read or write through,
    the path as the spec reads, ``relations.2.reference``.

    The complete list, checked against Arena's validator and its builder: a
    relation's ``subject`` and ``reference``; an object reference's
    ``parent_id``; a CLI override's ``target_node_id``; and a task param that
    is a string, or the strings in one its kind types as a list of assets,
    since Arena requires each to name a node — a list of directions is not
    one, and an object set's ``members`` are registry names, not ids.
    """
    for index, relation in _indexed(spec, "relations"):
        for slot in ("subject", "reference"):
            value = relation.get(slot)
            # Arena reads a blank reference as none, as a unary relation has.
            if isinstance(value, str) and (slot == "subject" or value.strip()):
                yield relation, slot, f"relations.{index}.{slot}"
    for index, reference in _indexed(spec, "object_references"):
        if isinstance(reference.get("parent_id"), str):
            yield reference, "parent_id", f"object_references.{index}.parent_id"
    for index, override in _indexed(spec, "cli_override_specs"):
        if isinstance(override.get("target_node_id"), str):
            yield override, "target_node_id", f"cli_override_specs.{index}.target_node_id"
    for index, subtask in _indexed(spec.get("task") if isinstance(spec, dict) else None, "subtasks"):
        params = subtask.get("params")
        if not isinstance(params, dict):
            continue
        # A kind nobody registered: any list of strings may hold ids.
        listed = _node_lists(subtask.get("kind"))
        for name, value in params.items():
            if isinstance(value, str):
                yield params, name, f"task.subtasks.{index}.params.{name}"
            elif isinstance(value, list) and (listed is None or name in listed):
                for item, member in enumerate(value):
                    if isinstance(member, str):
                        yield value, item, f"task.subtasks.{index}.params.{name}.{item}"


#: A list index in an error line or a slot path — `objects.2.params`,
#: `Relation[3]` — which an edit that inserts or removes an entry shifts.
_INDEX = re.compile(r"(?<=\.)\d+(?=[.:]|$)|\[\d+\]")


def _normalised(line: str) -> str:
    return _INDEX.sub("*", line)


def _dangling(spec: Any) -> list[tuple[tuple[str, str], str]]:
    """Each slot of `spec` naming an id it does not declare — or one Arena
    does not allow there: a reference's parent is the background, an object
    or an earlier reference, an override's target is the background, an
    object or the embodiment — as ``((normalised path, id), line)``.

    Computed here rather than read off Arena's validator, whose
    cross-reference checks are asserts in one validator: it reports the first
    dangling id and stops, so fixing one surfaces the next as if the fix had
    introduced it.
    """
    ids, allowed = _id_pools(spec)
    references = _indexed(spec, "object_references")
    found = []
    for container, key, where in _id_slots(spec):
        section = where.split(".")[0]
        declared, expected = allowed.get(section, (ids, "an id this spec declares"))
        if section == "object_references":
            # Arena takes the references in order, each a parent for those after it.
            index = int(where.split(".")[1])
            declared = declared | {entry.get("id") for at, entry in references if at < index}
        if (value := container[key]) not in declared:
            found.append(((_normalised(where), value), f"{where}: {value!r} is not {expected}"))
    return found


def _id_pools(spec: Any) -> tuple[set[str], dict[str, tuple[set[str], str]]]:
    """Every id `spec` declares, and the ones the slots under a section are
    narrowed to, with how to say so: a reference's parent is the background,
    an object or an earlier reference (`_dangling` adds those), an override's
    target the background, an object or the embodiment."""
    singles = {
        role: spec[role].get("id")
        for role in ("embodiment", "background")
        if isinstance(spec, dict) and isinstance(spec.get(role), dict) and isinstance(spec[role].get("id"), str)
    }
    ids = {
        section: {entry["id"] for entry in _entries(spec, section) if isinstance(entry.get("id"), str)}
        for section in _ID_SECTIONS
    }
    allowed = {
        "object_references": (
            {singles.get("background")} | ids["objects"],
            "the background, an object or an earlier object reference",
        ),
        "cli_override_specs": (set(singles.values()) | ids["objects"], "the embodiment, the background or an object"),
    }
    return set(singles.values()).union(*ids.values()), allowed


#: What Arena's cross-reference asserts say — see `ArenaEnvGraphSpec.validate`.
#: Their lines are replaced by `_dangling`'s, which name every slot; a wording
#: Arena changes falls through to the text comparison, which can only refuse.
_CROSS_REFERENCE = ("references unknown", "references invalid parent", "targets unknown or non-swappable")


def _introduced(
    before_spec: Any, after_spec: Any, before: list[str], after: list[str], touched: tuple[str, ...] = ()
) -> tuple[list[str], list[str]]:
    """Split `after`, the problems with the edited spec, into the ones the edit
    introduced and the ones `before` already had, as ``(introduced, remaining)``.

    Dangling ids are compared as the slots this module finds, since Arena
    names only the first; everything else as lines, with list indices
    normalised so an entry inserted or removed above does not make every line
    below it read as new, and as a multiset, so a second entry wrong in the
    same way as a first is still new. Of two wrong the same way, the one at a
    path the edit `touched` is the new one; failing that, the later of two
    dangling slots and the earlier of two lines.
    """

    def touched_by(line: str) -> bool:
        return any(line.startswith((f"{path}.", f"{path}:")) for path in touched)

    was = Counter(key for key, _ in _dangling(before_spec))
    seen: Counter = Counter()
    introduced, remaining = [], []
    # The first `was` slots of a kind are the old ones; the edit's own sort last.
    for key, line in sorted(_dangling(after_spec), key=lambda found: touched_by(found[1])):
        seen[key] += 1
        (introduced if seen[key] > was[key] else remaining).append(line)

    def rest(problems: list[str], spec: Any) -> list[str]:
        # `_build_problems` names a list param's dangling ids as `_dangling` does.
        dangling = {line for _, line in _dangling(spec)}
        return [
            line for line in problems if line not in dangling and not any(mark in line for mark in _CROSS_REFERENCE)
        ]

    after_rest, before_rest = rest(after, after_spec), rest(before, before_spec)
    new = Counter(_normalised(line) for line in after_rest) - Counter(_normalised(line) for line in before_rest)
    # The edit's own lines take the new count first.
    for line in sorted(after_rest, key=lambda line: not touched_by(line)):
        if new[_normalised(line)] > 0:
            new[_normalised(line)] -= 1
            introduced.append(line)
        else:
            remaining.append(line)
    return introduced, remaining


def _appended(files: SpecFiles, key: str) -> int:
    """Where the entry just appended to the list under `key` sits in it, joined
    across the files: the last of its owner's, which a later file's may follow."""
    order = files.merge_order
    held = [files.documents[path].get(key) for path in order[: order.index(files.owner(key)) + 1]]
    return sum(len(entries) for entries in held if isinstance(entries, list)) - 1


def _remove(files: SpecFiles, key: str, entries: list[Any]) -> None:
    """Take `entries` out of the list under `key`, in whichever file holds
    each, leaving a fresh ``[]`` where that empties one."""
    for document in files.documents.values():
        held = [entry for entry in _entries(document, key) if any(entry is gone for gone in entries)]
        for entry in held:
            document[key].remove(entry)
        if held and not document[key]:
            _emptied(document, key)


def _emptied(mapping: Any, key: Any) -> None:
    """Leave a fresh ``[]`` under `key`, without the comment its entries had.

    ruamel keeps a comment written above a list's first entry on the key in
    the parent, and writes it between the key and the emptied list — where
    the `[]` lands at column 0, or indented with the next key's block sequence
    pulled onto its line, and neither parses. The comment was about entries
    that are gone.
    """
    mapping[key] = []
    if hasattr(mapping, "ca"):
        mapping.ca.items.pop(key, None)


def _drop_dependents(files: SpecFiles, node_id: str) -> list[str]:
    """Remove what cannot outlive the entry `node_id` names, one line per kind
    of thing dropped.

    The relations naming it, since a relation pointing at an asset that has
    gone stops the spec loading at all. And the object references inside it,
    with their relations in turn: a reference is a prim inside its parent's
    USD, whose parent is the background, an object or another reference (a
    cabinet's drawer), so with the parent gone there is nothing for it to be
    — one outcome, hence a cascade down the chain and not a refusal.
    """
    gone, changed = [node_id], []
    references, inside = files.entries("object_references"), []
    while more := [r for r in references if r.get("parent_id") in gone and all(r is not seen for seen in inside)]:
        inside += more
        gone += [reference["id"] for reference in more if isinstance(reference.get("id"), str)]
    if inside:
        _remove(files, "object_references", inside)
        changed.append(f"removed object reference(s) {gone[1:]} inside {node_id!r}")
    relations = files.entries("relations")
    if naming := [r for r in relations if r.get("subject") in gone or r.get("reference") in gone]:
        _remove(files, "relations", naming)
        changed.append(f"removed {len(naming)} relation(s) naming {' or '.join(repr(name) for name in gone)}")
    return changed


def _rename_node(files: SpecFiles, previous: str, node_id: str) -> int:
    """Point everything naming `previous` at `node_id` instead: every slot
    :func:`_id_slots` finds in either file, and the prim path of an object
    reference inside a renamed *object*, or inside one of its references,
    where it is written whole, as ``{ENV_REGEX_NS}/<object id>/...`` — an
    asset is spawned under its id. A relative one Arena expands under the
    parent's prim path, and a whole one inside the background spells the
    background's registry name, which a rename of its id leaves alone.

    A name left behind is a reference to an asset that no longer exists, which
    stops the spec loading — the same failure removing an asset without its
    relations causes. Task params go with a rename and not with a remove,
    which leaves them alone deliberately: the node a rename renames still
    exists.
    """
    renamed = 0
    for document in files.documents.values():
        for container, key, _ in _id_slots(document):
            if container[key] == previous:
                container[key] = node_id
                renamed += 1
    object_ids = {entry.get("id") for entry in files.entries("objects")}
    prefix = f"{{ENV_REGEX_NS}}/{previous}/"
    for reference in files.entries("object_references"):
        prim_path = reference.get("prim_path")
        if node_id in object_ids and str(prim_path).startswith(prefix):
            reference["prim_path"] = f"{{ENV_REGEX_NS}}/{node_id}/{prim_path.removeprefix(prefix)}"
            renamed += 1
    return renamed


def _keep_composition_valid(files: SpecFiles) -> str | None:
    """Fit `task.composition` to its current subtask count, and say so — or
    ``None`` if it already fits.

    ``CompositeTaskSpec`` requires exactly one subtask for ``atomic`` and at
    least two for ``sequential``/``parallel``. Edits are validated one at a
    time, so without this a task could never grow past one subtask: inserting
    a second is refused while still ``atomic``, and switching composition
    first is refused while there is only one. Bumping the count and the
    composition together in the same edit keeps every step on its own valid.
    """
    subtasks = files.value(["task", "subtasks"]) or []
    composition = files.value(["task", "composition"])
    if composition == "atomic" and len(subtasks) >= 2:
        fitted, line = "sequential", "set task.composition to 'sequential': 'atomic' holds exactly one subtask"
    elif composition != "atomic" and len(subtasks) == 1:
        fitted, line = "atomic", "set task.composition to 'atomic': one subtask cannot be sequential or parallel"
    else:
        return None
    holder, local = files.locate(["task", "composition"])
    _walk(files.documents[holder], local[:-1])[local[-1]] = fitted
    return line


def _fit_node_params(files: SpecFiles, where: str, subtask: Any) -> list[str]:
    """Point each node param of `subtask`, the whole entry an edit wrote at
    `where`, that names a node of another class than its kind asks for at the
    first id of that class, one line per param moved.

    The panel writes a new subtask with the first id in each node param, a
    placeholder that keeps the spec loading; an `OpenDoorTask` would open the
    robot, which its constructor refuses. With no id of the class, the param
    stays, and the refusal says what would do.
    """
    params = subtask.get("params") if isinstance(subtask, dict) else None
    if not isinstance(params, dict):
        return []
    try:
        from isaaclab_arena.assets.registries import TaskRegistry
        from isaaclab_arena.environment_spec.arena_env_graph_task_conversion_utils import (
            find_node_ref_params_in_signature,
        )

        from arena_composer import catalog

        kind, registry = subtask.get("kind"), TaskRegistry()
        if not isinstance(kind, str) or not registry.is_registered(kind):
            return []
        cls, nodes = registry.get_task_by_name(kind), _nodes(files.merged())
        hints = typing.get_type_hints(cls.__init__)
        changed = []
        for name, listed in find_node_ref_params_in_signature(cls).items():
            needed, value = catalog.node_classes(hints[name]), params.get(name)
            fits = [node_id for node_id, node in nodes.items() if needed and _is(node.cls, needed)]
            if listed or not fits or not isinstance(value, str) or value not in nodes or value in fits:
                continue
            if not isinstance(nodes[value].cls, type):
                continue  # what a factory builds shows once it is called, so its id stays
            params[name] = fits[0]
            changed.append(
                f"set {where}.params.{name} to {fits[0]!r}: {kind} needs {_a_class(needed)} there, and {value!r} is"
                " not one"
            )
        return changed
    except Exception as error:
        # A nicety on top of the edit, which the checks judge either way.
        print(f"arena-composer: _fit_node_params skipped: {type(error).__name__}: {error}", file=sys.stderr)
        return []


def _drop_params_not_taken(entry: Any, registry_name: Any) -> list[str]:
    """Remove the params in `entry` that `registry_name`'s constructor does not
    take, and name them.

    An entry's params belong to its constructor, and one passed to a
    constructor that does not take it fails the build. What the new one also
    takes stays: ``enable_cameras`` on any switch, a stand's height between two
    DROID variants. A param is matched by name, not meaning, so an
    ``initial_joint_pose`` carries over to a robot with other joints.
    """
    from isaaclab_arena.assets.registries import AssetRegistry

    from arena_composer import catalog

    params = entry.get("params")
    # An unregistered name is left to validation, which refuses it by name.
    if not params or not isinstance(registry_name, str) or not AssetRegistry().is_registered(registry_name):
        return []
    dropped = catalog.unexpected_params(AssetRegistry().get_asset_by_name(registry_name), params)
    for name in dropped:
        del params[name]
    # As in `apply`'s remove: an emptied commented mapping does not parse.
    if not params:
        entry["params"] = {}
    return dropped


@_one_writer
def remove_object(path: Path, node_id: str) -> Result:
    """Remove an object from `path`'s scene, along with the relations naming it
    and the object references inside it, with theirs.

    Those go with it because a relation pointing at a missing asset stops the
    spec loading at all, and a reference is a prim of its parent's USD — see
    :func:`_drop_dependents`. Task params naming it are left alone
    deliberately: a task whose target has gone is a decision about the task,
    not a reference to tidy up, and the validation error says so.
    """
    files = _files(path)
    if isinstance(files, Result):
        return files
    matched = [entry for entry in files.entries("objects") if entry.get("id") == node_id]
    if not matched:
        return Result.failed(f"no object {node_id!r} in this spec; it has {files.asset_ids()}")

    _remove(files, "objects", matched)
    return files.write([f"removed object {node_id!r}", *_drop_dependents(files, node_id)])


