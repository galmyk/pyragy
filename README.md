# pyragy

[![Tests][tests-badge]][tests]
[![PyPI version][pypi-ver]][pypi]
[![Python versions][pypi-py]][pypi]
[![Zero dependencies][zero-deps-badge]][pyproject]
[![License: GPL v3][gpl-badge]][gpl]

[tests-badge]: https://github.com/galmyk/pyragy/actions/workflows/tests.yml/badge.svg
[tests]: https://github.com/galmyk/pyragy/actions/workflows/tests.yml
[pypi-ver]: https://img.shields.io/pypi/v/pyragy.svg
[pypi-py]: https://img.shields.io/pypi/pyversions/pyragy.svg
[zero-deps-badge]: https://img.shields.io/badge/dependencies-0-brightgreen
[pyproject]: https://github.com/galmyk/pyragy/blob/main/pyproject.toml
[gpl-badge]:
  https://img.shields.io/badge/License-GPLv3-blue.svg
[pypi]: https://pypi.org/project/pyragy/
[gpl]: https://www.gnu.org/licenses/gpl-3.0

**Turkmen writing-system conversion and cross-script fuzzy search.**

Named after Magtymguly *Pyragy*, the 18th-century poet who shaped
literary Turkmen. `pyragy` is a small, zero-dependency Python library
for the practical problems Turkmen users hit because the language is
written in several scripts across several countries:

- **Transliterate** between the official Turkmenistan **Latin** and
  **Cyrillic** alphabets — round-trip-clean for native orthography
  (with the documented `ýe`/`е` ambiguity; see
  [Accuracy & guarantees](#accuracy--guarantees)).
- **Fuzzy search** that works *across scripts*: a Latin query finds
  Cyrillic words, and common typos / dropped diacritics are forgiven.
- An experimental, editable **Perso-Arabic** mapping for Turkmen
  communities in Iran and Afghanistan.

## Installation

```bash
pip install pyragy
```

Requires Python 3.11+ and has no runtime dependencies. To install the
CLI and library in an isolated environment, use `pipx install pyragy`
for the command line tool or `uv add pyragy` for a uv-managed project.

## Web showcase

A single-page live demo lives in [`site/`](site/). It runs the real
`pyragy` wheel in the browser through Pyodide, so transliteration,
script detection, folding, and cross-script fuzzy search all work
without a backend.

To preview it locally:

```bash
./scripts/stage_site.sh
python3 -m http.server 8000 --directory site
# open http://localhost:8000/
```

The staging script builds the wheel, copies it into `site/dist/`, and
writes `site/wheel.json` so the page loads the local build instead of
PyPI. Those generated files are git-ignored.

The `GitHub Pages` workflow (`.github/workflows/pages.yml`) builds and
publishes the showcase on every push to `main` (and can be run manually
from the Actions tab).

The site is then served at `https://<user>.github.io/pyragy/` (for this
repository, `https://galmyk.github.io/pyragy/`).

## Why this is harder than `iconv`

`iconv` does a fixed byte-for-byte transliteration and does it well —
but it can't:

- decide that Latin `ýa` is one Cyrillic letter (`я`) and `ý` alone is
  another (`й`);
- search a Cyrillic word list with a Latin query;
- forgive a missing `ä`/`ö`/`ü` or a swapped pair of letters;
- carry an **exception dictionary** for loanwords and historical
  spellings.

`pyragy` is built around those needs. The linguistic knowledge lives
in plain, auditable tables (`src/pyragy/tables.py`) so a Turkmen
speaker can correct a single line without reading the engine.

## Library usage

```python
>>> import pyragy
>>> pyragy.detect_script("Салам")
'cyrl'
>>> pyragy.to_latin("Түркменистан")
'Türkmenistan'
>>> pyragy.to_cyrillic("Aşgabat şäheri")
'Ашгабат шәхери'
>>> pyragy.to_arabic("salam")  # EXPERIMENTAL
'سالام'
>>> pyragy.convert("Салам", target=pyragy.LATIN)
'Salam'

>>> # Cross-script fuzzy search: Latin query, Cyrillic corpus.
>>> pyragy.search("ashgabat", ["Ашгабат", "Мары", "Балкан"])[0]
Match(candidate='Ашгабат', score=0.875, distance=1)

>>> pyragy.fold("Şäher") == pyragy.fold("шәхер")
True
>>> pyragy.fold("Şäher")
'saher'
>>> pyragy.folded_similarity("ashgabat", "Ашгабат")
0.875

>>> index = pyragy.SearchIndex(["Ашгабат", "Мары", "Балкан"])
>>> index.search("ashgabat")[0].candidate
'Ашгабат'
>>> index.best_match("ashgabat").candidate
'Ашгабат'

>>> weighted = pyragy.SearchIndex(
...     ["asgabat", "aşgabat"], weights={"aşgabat": 10}
... )
>>> weighted.search("ashgabat")[0].candidate
'aşgabat'

```

Script codes follow ISO 15924 and are available as `pyragy.LATIN`
(`"latn"`), `pyragy.CYRILLIC` (`"cyrl"`), `pyragy.ARABIC` (`"arab"`),
and `pyragy.UNKNOWN` (`"unknown"`). Script detection counts alphabetic
characters; other scripts (Greek, Hebrew, CJK, Hangul, ...) are reported
as `unknown` when dominant, and ties between supported scripts resolve
in the order Latin, Cyrillic, Arabic.

### The transliteration engine

`Transliterator` applies an ordered set of `(source, target)` rules
with **longest-match** scanning and automatic **case restoration**
(`Я → Ýa`, `ЯШЫЛ → ÝAŞYL`). It also takes a token- and phrase-level
**exception dictionary**; the longest whole-word phrase wins:

```python
>>> from pyragy import Transliterator, tables
>>> t = Transliterator(
...     tables.CYRILLIC_TO_LATIN,
...     exceptions={
...         "тонна": "tonna",  # loanword override
...         "түркмен башы": "Türkmenbaşy",  # phrase override
...     },
... )
>>> t.convert("тонна")
'tonna'
>>> t.convert("түркмен башы")
'Türkmenbaşy'

```

## Command line

```bash
pyragy convert --to latin "Түркменистан"          # Türkmenistan
pyragy convert --from latin --to cyrillic "Salam" # Салам
pyragy detect "Салам"                             # cyrl
pyragy fold "Şäher"                               # saher
printf 'Ашгабат\nМары\nБалкан\n' | pyragy search ashgabat
# tab-separated: score, distance, candidate
# 0.875	1	Ашгабат
pyragy convert --to latin --file names.txt --lines  # one result per line
pyragy search ashgabat Ашгабат Мары --json
```

`--from` is auto-detected when omitted; `search` reads candidates from
positional args, `--file`, or one-per-line on stdin. By default,
`search` prints tab-separated `score`, `distance`, and `candidate`
columns; use `--json` for structured output. `convert`,
`detect`, `fold`, and `search` accept `--file` and `--json`; `convert`
also accepts `--lines` for line-oriented batch conversion. `search`
accepts `--threshold` as an alias for `--min-score`. The same CLI can
be invoked as `python -m pyragy` when the package is installed.

## How fuzzy search works

1. **Fold** the query and every candidate to a canonical key:
   transliterate to Latin, lowercase, then strip Turkmen diacritics so
   near-homophones collide (`ä→a`, `ö→o`, `ü→u`, `ç→c`, `ş→s`, `ž→z`,
   `ň→n`, `ý→y`).
2. Rank by **Damerau-Levenshtein** distance — classic edit distance
   plus adjacent transpositions, which matches the two most common
   Turkmen typing slips: a missing diacritic and a swapped neighbour.

Because folding is script-independent, the corpus and the query never
have to be in the same script. `similarity(a, b)` compares the raw
strings as given; `folded_similarity(a, b)` compares the same folded
keys used by `search()`. For repeated searches over a fixed corpus,
`SearchIndex` pre-folds each candidate once, offers `.search()` and
`.best_match()` methods, and accepts optional frequency weights
(`weights=...`) to break ties in favor of common words.

## Accuracy & guarantees

- **Latin → Cyrillic → Latin** is loss-less for native Turkmen
  orthography *except* for these documented ambiguities:
  - `ýe` maps to Cyrillic `е` and returns as `e` (`ýer → ер → er`).
    Cyrillic `е` already spells plain `e`, so the reverse direction
    cannot be disambiguated by a static table.
  - Standalone all-caps iotated digraphs (`ÝA`, `ÝO`, `ÝU`) collapse
    to one Cyrillic letter (`Я`, `Ё`, `Ю`) and return title-cased as
    `Ýa`, `Ýo`, `Ýu`, because a single-letter Cyrillic word is treated
    as title-case rather than all-caps.
  - Mixed casing inside a single digraph (for example `ýA`) follows the
    rule's case-restoration behavior rather than preserving per-letter
    casing.
- **Cyrillic → Latin → Cyrillic** is loss-less for native orthography
  *except* for:
  - Letters that exist only for Russian loanwords — `ц щ ъ ь э` —
    which intentionally collapse (flagged inline in `tables.py`).
  - Non-native `й` + vowel sequences (`йа`, `йо`, `йу`, `йе`), which
    become `ýa`, `ýo`, `ýu`, `ýe` and return as the single iotated
    letters `я`, `ё`, `ю`, `е`.
- **Perso-Arabic is EXPERIMENTAL.** Turkmen Arabic omits/encodes
  vowels in ways no static table fully captures, and several letters
  (`ث س ص` ≈ `s`) collapse on the way back. Before lookup, Arabic input
  is normalized: harakat and tatweel are stripped, presentation forms
  are decomposed, and common variants (`ي`/`ى`→`ی`, `ک`→`ك`) are
  unified. The table is a *starting point for native-speaker review*,
  not an authority. It is excluded from the round-trip guarantees.

## Project layout

```
src/pyragy/
  _engine.py       trie-based longest-match, case-preserving rule
                   engine + token/phrase exceptions
  tables.py        alphabets and mappings — edit linguistics HERE
  transliterate.py detect_script / to_latin / to_cyrillic /
                   to_arabic / convert + Arabic normalization
  normalize.py     fold(): cached cross-script phonetic key
  fuzzy.py         Damerau-Levenshtein, search(), best_match(),
                   folded_similarity(), SearchIndex
  cli.py           the `pyragy` command
  __main__.py      `python -m pyragy` entry point
tests/              unit, Hypothesis property, CLI, README doctests
```

## Development

Clone the repository and install the development extras:

```bash
uv sync --extra dev
uv run pytest -q
uv run pytest --cov --cov-report=term-missing
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy
```

Install the pre-commit hooks once per clone:

```bash
uv run pre-commit install
uv run pre-commit run --all-files
```

The hooks run YAML/TOML and whitespace checks, Ruff lint/format checks,
and mypy before each commit.

### Releasing

To publish a release, bump `version` in `pyproject.toml` and push a
matching annotated tag whose body lists the changes, for example:

```bash
git tag -a vX.Y.Z -m "pyragy X.Y.Z

Added:
- Brief summary of new features

Changed:
- Brief summary of changes"
git push origin vX.Y.Z
```

The tag-triggered workflow builds the distributions, checks them with
`twine check`, and publishes to PyPI via trusted publishing.

## Roadmap

The current engine is a deterministic rule + exception system — fast,
explainable, and easy to correct. The natural next steps, roughly in
order of effort vs. payoff:

1. **Grow the exception dictionary** from real corpora (loanwords,
   proper nouns). Highest accuracy-per-effort, no new machinery.
2. **Weighted lexicon data**: load real word-frequency lists into
   `SearchIndex(weights=...)` so common words win ties.
3. **Finite-state transducer** backend (e.g. `pynini`/OpenFst) for the
   genuinely ambiguous directions — Arabic vowel restoration and
   dialect mapping — where a single best path beats per-character
   rules.
4. **Regional dialect normalization** (Turkmenistan / Iran /
   Afghanistan / Iraq variants) as additional rule layers + lexicons.
5. **AI-assisted correction** as an optional layer on top: use the
   deterministic engine for the 95% it handles exactly, and fall back
   to an LLM only for genuinely ambiguous spans (Arabic vowels, OCR'd
   historical text). Keeping the deterministic core means the AI is a
   *fallback*, not the source of truth — cheaper, auditable, and
   offline-capable.

## Contributing linguistic fixes

Almost every correction is a one-line edit in `src/pyragy/tables.py`:
the alphabet mappings and the exception dictionaries. No engine
changes needed.

## License

GNU General Public License v3.0 or later (GPL-3.0-or-later). See
[`LICENSE.md`](LICENSE.md) for the full license text.
