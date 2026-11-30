# Writing the docs

How a page of this repository's docs is written, and how it stays true as the code changes under it.
It is for anyone editing the docs, person or agent. The `CLAUDE.md` beside it, and the one in
`guide/`, load it for Claude Code whenever a page in either folder is opened.
[tests/test_docs_site.py](../tests/test_docs_site.py) checks what a regex can, and this page covers
the rest.

## Who reads a page

The docs are of two kinds, and each has its own reader.

**The guide** is for people using the commands, the panel and the MCP tools: the
[README](../README.md), the pages in [guide/](../guide/) and the [changelog](../CHANGELOG.md), which
make up the [site](https://art-e-fact.github.io/arena-composer/). Its reader is a robotics engineer
who writes Python and YAML, works in a terminal with git, and has used Isaac Lab, but has not written
an IsaacLab-Arena environment spec by hand, may never have used an MCP server, and has not read this
code. Many arrive from a search, not from the page before. For many, English is a second language.

That reader needs no explanation of Python, YAML, a terminal, git, a virtual environment or JSON, or
of what a user of Isaac Lab has met: Isaac Sim, a USD asset and its prims, a mesh, a collider, a
rigid body, an articulation, an environment that resets. Everything else is explained or linked
([Whose term is it](#whose-term-is-it)). So a page of the guide is an introduction: what a thing is,
what it is for and how it fits with the rest, then what to type or click and what comes back.

**The internals** are for someone changing this code, a person or an agent, who has read
[AGENTS.md](../AGENTS.md): the pages in this folder and the nested `AGENTS.md`. Private names and
density are fine. The claims still have to be true, and the sentences readable.

## What goes where

| Place | What it holds |
| --- | --- |
| A tool's docstring, and `INSTRUCTIONS`, in [mcp_server.py](../python/arena_composer/mcp_server.py) | What each MCP tool does, takes and returns, and how the tools fit together. The client shows them to the model, so nothing else defines a tool. The first paragraph of each docstring is also the tool's row in the guide's table of tools, so write it for a person too. |
| A page of the guide | What a command, the panel or a tool does for someone using it. Never a private name, and never how the code does it. |
| A page of the internals | How the code does it: where each step is, the rules for changing it, and the reason for each rule. It links the page of the guide that shows the same part from the user's side. |
| An `AGENTS.md` | The map: where things are, the commands, and the rules a change most often breaks. Each rule says what it is, why, and what enforces it, if anything does. |
| A skill | A procedure an agent follows: the order to use the tools in, the conventions, a playbook of errors and their fixes. It names tools and their result fields and defines none. Its `description` says when to use it and when not to, since that is all a client reads to choose it. |
| A module docstring or doc comment | That module's contract, and why it is built the way it is. |
| [CHANGELOG.md](../CHANGELOG.md) | What changed for someone using the package ([Keeping a page current](#keeping-a-page-current)). |

Each fact is written once and linked from everywhere else. A sentence that fits both an internals
page and a module docstring goes in the docstring, where it is read beside the code and changes with
it. The README is the first page a visitor sees, on GitHub, on PyPI and on the site: what the package
is, its commands, how to install it, each in a few lines that link the guide, and the list of the
guide's pages, since GitHub and PyPI show no nav beside it. The tests fail a page left off that list.

## Writing a page

1. **Title it** with what a reader would ask for: `# The visual editor`, `# How it works`. A how-to
   is titled with what it does: `# Working with an agent`.
2. **Say in the first paragraph what the page is about and what it is for**, in words the guide's
   reader follows. A reader who arrives from a search reads it first, and may read nothing else.
3. **Show one example**: a command and what it prints, or a spec. In the guide, start from the spec
   `arena-composer new environments/tasks/first_spec.yaml` writes, which any reader can make. The
   name is one the template does not ship: `new` refuses to write over a file, and the template has
   a `banana_in_bowl.yaml` of its own.
4. **Give each further section a heading that names what it explains**, in the words a reader would
   search for: `## Layouts and seeds`, not `## One layout, or many`. A heading is read in the table
   of contents, without the section under it, so it cannot lean on that section to be understood. A
   link can land on it, and renaming it breaks the links into it; the tests name them.
5. **End a page of the guide with `## See also`**: the next pages to read, Arena's docs where the
   page leans on them, and, for contributors, the internals page behind it. A tutorial ends with
   `## Next steps` instead.
6. **Add a new page of the guide to the nav** in [zensical.toml](../zensical.toml). The site stages
   only the pages the nav lists, and the test fails while one is missing.

A page of the internals opens with the part of the code it covers and a link to the guide's page on
it, then points into the code: a table of where each step is documented, and the rules, each with
its reason.

## One question per page

The guide gives the whole picture first, and then a page for each topic. A reader gets the picture
from the README and [How it works](../guide/how-it-works.md), which says each thing once, in a few
lines, and links the page that covers it. Every other page answers one question a reader comes
with, and its first paragraph says which:

| Group in the nav | Pages | What a page is |
| --- | --- | --- |
| Start | Get started, How it works | A tutorial followed from top to bottom, and the overview |
| Writing a spec | Specs, Assets, Layouts and checks, Errors | An explanation of one idea: what it is, what to expect of it, what a reader can rely on |
| Tools | The visual editor, Working with an agent, Commands | How to use one tool, and its options |

A page of the guide says what a thing does for its reader, what they can rely on and what to
expect. It leaves out how the code does it, and a detail that changes nothing the reader does:
that belongs in the internals. A page that explains an idea does not also list options, and a page
that lists options links the idea.

Split a page when part of it answers a question of its own, one a reader would come for without the
rest, and that part stands alone after a sentence or two of setup. Past about 150 lines, look for
such a part. A tutorial or a how-to that is followed from top to bottom stays whole.

Group the guide's pages in the nav, `{ "Group" = [...] }` in `zensical.toml`, and leave the files
flat in `guide/`: a page's path is its address on GitHub and on the site alike, so a page can change
group without changing address.

## Prose

- **State a fact about the code or a rule to follow.** Leave out how it was found, a design that was
  dropped, and the answer to a question only ever asked in a chat. Cut a detail that does not change
  what the reader does next.
- **Say the thing itself**, with no dramatic or chatty framing. "The ideas here change slowly; the
  vocabulary does not" has to be decoded. "Which assets and kinds exist comes from the Arena you have
  installed" says it.
- **Use plain words and short sentences.** Replace an idiom or a figure of speech by what it means:
  "keeps at it until all eight pass" by "repeats it until all eight pass", "left until it bites" by
  "left until a spec needs it", "rides every message" by "is sent with every message". A term of
  art gets a few words of explanation at first use.
- **Say what happens before how**: the effect in words a newcomer follows, then the mechanism. In the
  guide, the mechanism mostly belongs in the internals, and the test that fails on a private name
  keeps it there.
- **Give the reason for a rule that is not obvious.** A rule without one is broken by the first
  reader who thinks they know better.
- **Say what a measured number was measured on**: which Arena, which spec, which machine. It can then
  be measured again, where a bare number goes stale unseen.
- **Make every universal claim true.** A sentence with every, only, never, all or always is true as
  written, or it names its exception, or it is softened. Simplifying a sentence is how a false one
  gets in.
- **Make every example run as written**, from an empty project where the page starts from one: its
  commands in order, its required arguments, and the values the text says matter.

### Whose term is it

How much a page says about a term depends on whose term it is.

- **Ours**, a word this project gave its meaning, such as the panel, a card, the dock, the asset
  browser or the spatial graph: at its first use on a page, a few words on what it is and a link to
  the page that defines it. "The panel" cannot be a page's first mention of the panel.
- **Another project's**, such as Arena's environment spec, relation kinds, embodiments, object
  references and object sets, an MCP server and its tools, NVIDIA's SimReady props, Bevy or
  lavapipe: a few words on what the sentence needs, and a link to that project's docs at its first
  use. Teach no more of it.
- **The reader's own** ([Who reads a page](#who-reads-a-page)): no explanation.

When it is unclear whether a term is another project's or the reader's own, link it and explain
nothing.

## Links

- **Link the file and name the symbol**: [spec_edit.py](../python/arena_composer/spec_edit.py),
  `SpecFiles.write`. Never link a line, `#L12` or `view.py:12`: lines move with every edit and
  nothing notices, while a symbol can be found with grep. In the guide, name no private symbol at
  all. The tests fail on a line link, and on a code span in the guide holding a leading `_` or a
  `::`.
- **Link a heading** to land a reader on one section:
  `errors.md#where-a-problem-comes-out`. The tests check that the heading exists, by GitHub's rule
  for its anchor: the heading's text lowercased, punctuation dropped, each space a hyphen.
- **Link a file of this repository by its relative path.** The tests fail on one that leads to
  nothing. On the site, a link between two of its pages stays on the site, and any other relative
  link, to source or to the internals, is pointed at GitHub at the commit built
  ([site/stage.py](site/stage.py)). The README's Markdown links are pointed at GitHub the same way
  for PyPI, but its HTML is not, so a `src` or `href` there is a full URL.
- **Link another project's docs** where a page first leans on one of its terms: the page for that
  term, at a URL that follows the project's latest version, `IsaacLab-Arena/main/` rather than a
  release's. A project's own name, Bevy or Arena, links its front page, which says what the project
  is. No test reads these URLs, so when you add one, check that it loads and that its anchor exists:
  `curl -sL <url> | grep -o 'id="<anchor>"'`.

## Markdown that renders everywhere

A page is read on GitHub, in an editor and on the site, and the README on PyPI as well. Write what
all of them render alike:

- one H1, the title;
- fenced code with a language tag, `text` for output;
- tables;
- Mermaid diagrams, each with an `accTitle` and an `accDescr`, which are what a screen reader says
  for it. A diagram is drawn in the reader's browser, so one that does not parse fails no build:
  look at it on the pull request. Keep it under about 690 px wide, the column's width on a laptop,
  or it is shrunk, text and all;
- nested lists indented four spaces. GitHub nests an item indented two, but the site draws it as an
  item of the list above;
- GitHub's alerts, `> [!NOTE]`, `> [!TIP]`, `> [!IMPORTANT]`, `> [!WARNING]` and `> [!CAUTION]`,
  which GitHub and the site both draw as boxes.

Keep raw HTML to the three places that have it, all in the README: its table of screenshots, its
comparison table, whose merged cells Markdown cannot express, and its linked picture of the showcase.

Some lines are rewritten by a script that finds them by the HTML comment above them, so keep each
marker directly above its line. [publish.sh](publish.sh) puts a new URL on the line under
`<!-- assets.png -->`, `<!-- graph.png -->`, `<!-- arena-composer.mp4 -->` and
`<!-- showcase.png -->`, in the README and in `guide/editor.md`, and stops if a marker has no URL
under it. [site/stage.py](site/stage.py) replaces the lines between `<!-- mcp-tools -->` and
`<!-- /mcp-tools -->` in `guide/agents.md` with the table of tools, in the site's copy only.

## Checking a page

A writer cannot see what their own page leaves out, and a sentence made simpler is often made less
accurate. So a new or rewritten page goes through four checks before it is done. A page of the guide
goes through all four. A page of the internals, an `AGENTS.md`, a skill and the first paragraph of a
tool's docstring skip the cold read, and keep the density their reader needs.

1. **The fact check.** Every claim a reader could check is checked against the code that implements
   it, not against a comment about it: a command and its flags, a path, a symbol, an environment
   variable and its default, a number, what a script, a tool, Arena or a workflow does. What the
   page says of Arena is checked against Arena's source, at the commit the README's
   [Which Arena it runs on](../README.md#which-arena-it-runs-on) names. Each every, only, never, all
   and always sentence is read against the source for its exception, and each example is run in the
   head from an empty project. What does not hold is wrong, stale, imprecise in a way that would make
   a reader do the wrong thing, or unverifiable. The tests check where a link leads; the fact check,
   what the page says.
2. **The cold read.** A reader who knows nothing of the project reads the page from top to bottom
   and quotes every sentence where they stop: a term the page has not explained, a phrase to decode,
   a sentence too dense for one read, a step they could not carry out as written. For an agent, that
   is a second agent, told to be the guide's reader of [Who reads a page](#who-reads-a-page) word
   for word, to read a copy of the page and no other file, and to disregard what it was told about
   this repository. It reads a copy outside the repository because a page opened in `docs/` or
   `guide/` brings this page with it. For `guide/agents.md`, run `python3 docs/site/stage.py` and
   copy `target/docs/guide/agents.md`, which holds the table of tools.
3. **Revise.** Confirm each finding of the fact check in the source before you act on it: a finding
   is a claim too. Fix the cold read's stops by the triage below.
4. **Re-check the revised claims** against the source, each every, only, never, all and always
   sentence above all, and run each example again.

The cold read's list is a detector, not a score. A reader always stops somewhere: on another
project's seven pages, a full revision cut the stops only from 227 to 195, and answering all of them
made the pages half as long again. Fix a stop when:

- the term is ours, and the page has not said what it is;
- the term is another project's, and has neither a few words nor a link;
- the reader would do the wrong thing without the answer.

Leave a stop that only asks for more about something the reader can look up or already knows.

## Keeping a page current

A page goes stale when the code changes under it, and no test reads prose. So the change that renames
a public item, or changes what one does, also fixes the pages that name it:

1. Grep the docs, the README, the skills and the tools' docstrings for the old name.
2. Fix what each hit says, not only the name.
3. Delete a page whose idea is gone, with its entry in the nav.

A change people using the package can see gets a line under `## [Unreleased]` in
[CHANGELOG.md](../CHANGELOG.md), saying what changed for them, and updates the page of the guide that
shows it. A tool's docstring and the shipped skill reach users' agents, so a change to either gets a
line under `Changed`. CI asks for the line when a docstring changes, since it is under `python/`,
but not when a skill does: it skips every `.md` file.

A renamed heading breaks the links into it, and the tests name them. A number goes stale with no
test to notice, which is why a page says what it was measured on.
