# bibclean

Turn a list of DOIs into a BibTeX file that Zotero, JabRef and LaTeX all read the same way.

You give it a notes file, a reading list, a draft manuscript, or a messy `.bib`.
It finds the DOIs, looks each one up in Crossref, and rebuilds the entry with
complete metadata and a predictable citation key.

```bash
$ cat refs.txt
1. https://doi.org/10.1126/science.1225829 - CRISPR
2. 10.1371/journal.pone.0000217.
3. see also doi:10.1016/j.ijbiomac.2024.129427

$ python3 bibclean.py refs.txt --out refs.bib
wrote refs.bib (3 rebuilt, 0 kept as they were, 0 failed)
```

```bibtex
@article{jinek2012programmable,
  author    = {Jinek, Martin and Chylinski, Krzysztof and Fonfara, Ines and Hauer, Michael and Doudna, Jennifer A. and Charpentier, Emmanuelle},
  title     = {{A Programmable Dual-RNA–Guided DNA Endonuclease in Adaptive Bacterial Immunity}},
  journal   = {Science},
  year      = {2012},
  volume    = {337},
  number    = {6096},
  pages     = {816--821},
  publisher = {American Association for the Advancement of Science (AAAS)},
  issn      = {0036-8075},
  doi       = {10.1126/science.1225829},
  url       = {https://doi.org/10.1126/science.1225829}
}
```

## Why

Reference lists rot. A DOI typed from a PDF loses a volume number, a hyphen
becomes a dash, a citation key changes every time someone re-imports the file,
and LaTeX refuses to compile because a title contains `&`. Rebuilding from
Crossref makes the file consistent and makes the citation keys stable enough to
use in a manuscript.

## Requirements

Python 3.8 or newer. Nothing to install, no API key, no account.

## Usage

```bash
python3 bibclean.py refs.txt                  # print the .bib to stdout
python3 bibclean.py refs.txt --out refs.bib   # write it to a file
cat refs.txt | python3 bibclean.py - --out refs.bib
python3 bibclean.py messy.bib --out clean.bib # clean an existing .bib
```

| Option | What it does |
| --- | --- |
| `--out FILE` | Write the result to FILE instead of stdout |
| `--abstract` | Include the abstract when Crossref has one |
| `--delay SECONDS` | Pause between Crossref requests (default 0.3) |

## What it does with each entry

- Citation key: first author's family name, year, and the first substantial word
  of the title, ASCII only, lowercase: `jinek2012programmable`. Duplicate keys
  get `a`, `b`, `c`.
- Author names become `Family, Given and Family, Given`. Organisations keep
  their whole name in braces.
- The title is wrapped in double braces so LaTeX does not lowercase it, and
  `& % # _ $` are escaped.
- Page ranges use `--`, which is what LaTeX wants.
- Entry type follows the Crossref type: `journal-article` becomes `@article`,
  `book-chapter` becomes `@incollection`, and so on.
- In a `.bib` input, entries with a DOI are rebuilt and entries without one are
  copied through untouched, so nothing is silently lost.

## Failures

A DOI that Crossref does not know, or a network error, is reported on stderr
with the DOI and the reason, and the rest of the file is still written. Nothing
is invented to fill a gap: if Crossref has no volume, there is no volume field.

## What it does not do

- Crossref only. It cannot fix a paper that was never registered there, and it
  does not read PDFs.
- Not a full BibLaTeX tool: no `@string` handling, no crossref inheritance.
- Output is UTF-8. Compile with `biber` + `xelatex` or `lualatex` if your
  titles contain non-ASCII characters, or with `pdflatex` after a `biber` pass.

## Rate limits

Crossref asks clients to identify themselves and not to hammer the API. The tool
sends a User-Agent naming itself, pauses 0.3 s between requests by default, and
retries once after a pause if Crossref answers 429 or the connection fails.

## Tests

```bash
python3 -m unittest discover -v
```

The tests in `test_bibclean.py` use a fixed metadata record and run offline.

## Licence

MIT. See [LICENSE](LICENSE).
