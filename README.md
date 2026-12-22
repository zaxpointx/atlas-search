# Atlas search

Ask one plain question and get answers from four atlases and 48 respected engineering and security guides. It runs on your own computer and costs nothing.

```bash
python3 scripts/guide_library.py search "users can see other users data by changing the id in the url"
```

Every result shows which atlas it came from, a link to the source, the date it was checked, and how strong the evidence is.

## Narrow it

```bash
python3 scripts/guide_library.py search "how do I stop retries from making an outage worse" --atlas guides
```

`--atlas` takes one of these:

- `ornl`: [ORNL atlas](https://github.com/zaxpointx/ornl-public-tech-research), Oak Ridge National Laboratory only.
- `labs`: [National labs atlas](https://github.com/zaxpointx/national-labs-atlas), the other DOE labs and Y-12.
- `cyber`: [Cyber atlas](https://github.com/zaxpointx/cyber-learning-atlas), attacks, defenses, incidents and hands-on labs.
- `software`: [Software engineering atlas](https://github.com/zaxpointx/software-engineering-atlas), how hard software is built.
- `guides`: only the outside guides. See [the list and a reading path](library/README.md).

To read a whole passage, copy the `show:` id from a result:

```bash
python3 scripts/guide_library.py show "labs:projects/ideas-worth-stealing.md:23"
```

## Reading the labels

- `KNOWN`: the source says it. `CORROBORATED`: a second independent source agrees. `INFERRED`: our reasoning. `UNKNOWN`: looked for, not found. A passage can carry several, so open it to see which claim each one belongs to.
- `GUIDE`: text from an outside guide, at the pinned version.
- `not labeled`: nobody tagged that passage. Check it yourself.
- `(page)` after a date means the date covers the page, not that passage.

## Set it up

Put this folder next to the four atlas folders. Then download the guides (about 90 MB) and build the index:

```bash
python3 scripts/guide_library.py fetch
```

```bash
python3 scripts/guide_library.py build
```

The NIST PDFs need `pdftotext` (`brew install poppler`). Matching by meaning needs [Ollama](https://ollama.com/) and `ollama pull nomic-embed-text`. Without it, search uses words only and says so. Rebuild after you edit an atlas.

## How good is it?

A fresh grader asked 30 questions the search had never been tuned on, and checked whether the top five results really answer them.

- **First set, 2026-12-22:** 19 of 30. We changed the search because of it.
- **Second set, new questions, same day:** 26 of 30, which was the target. 21 of 24 questions it covers were answered, and it warned on 5 of 6 it does not cover.

Thirty questions is a small test, so read 26 as "most of the time", not as an exact rate.

The gain came mostly from [library/asks/](library/asks): about 6,000 everyday questions, each tied to the section that answers it. In a random check of 120, 96 were fully answered by their section, 20 partly and 4 not. On the 125 practice questions the library covers, the right page is now in the top five for 114, up from 94.

**Weak spots.** It can say "On topic" when a specific fact is missing, such as a salary or a price, because the subject itself is covered. Try a second wording before giving up. History is in [docs/](docs/bookshelf-2026-12-21.md).

## Keep it fresh

This reports quiet projects, old checks, changed guides and dead links. It changes nothing.

```bash
python3 scripts/upkeep.py
```
