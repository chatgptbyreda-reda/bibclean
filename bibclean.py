#!/usr/bin/env python3
"""bibclean: turn a list of DOIs into a clean BibTeX file.

Input is anything that contains DOIs: a plain list, a notes file, a draft
manuscript, or a messy .bib file. Each DOI is looked up in Crossref and
rebuilt as a tidy BibTeX entry with a predictable citation key, so Zotero,
JabRef and LaTeX all read the same thing.

Usage
-----
    python3 bibclean.py refs.txt --out refs.bib
    python3 bibclean.py refs.txt --out refs.bib --abstract
    cat refs.txt | python3 bibclean.py - --out refs.bib
    python3 bibclean.py messy.bib --out clean.bib

Standard library only, Python 3.8 or newer. No API key needed.
"""

import argparse
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

CROSSREF_WORKS = "https://api.crossref.org/works/"
USER_AGENT = "bibclean/1.0 (+https://github.com/chatgptbyreda-reda/bibclean)"
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>{}]+", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")

ENTRY_TYPES = {
    "journal-article": "article",
    "book-chapter": "incollection",
    "proceedings-article": "inproceedings",
    "book": "book",
    "monograph": "book",
    "edited-book": "book",
    "reference-book": "book",
    "posted-content": "misc",
    "dataset": "misc",
    "report": "techreport",
    "dissertation": "phdthesis",
}

LATEX_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "#": r"\#",
    "_": r"\_",
    "$": r"\$",
}


def clean_text(text):
    if not text:
        return ""
    text = urllib.parse.unquote(text)
    text = TAG_RE.sub(" ", text)
    text = WS_RE.sub(" ", text).strip()
    return text


def latex_escape(text):
    out = []
    for char in text:
        out.append(LATEX_ESCAPES.get(char, char))
    return "".join(out)


def ascii_key(text):
    normalised = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in normalised if not unicodedata.combining(c))
    stripped = re.sub(r"[^A-Za-z0-9]+", "", stripped)
    return stripped.lower()


def find_dois(text):
    """Every DOI in the text, in order, without duplicates, punctuation trimmed."""
    seen = set()
    found = []
    for match in DOI_RE.finditer(text):
        doi = match.group(0).rstrip(".,;:)]}'")
        key = doi.lower()
        if key not in seen:
            seen.add(key)
            found.append(doi)
    return found


def fetch_work(doi, timeout=25, attempts=3):
    url = CROSSREF_WORKS + urllib.parse.quote(doi, safe="/")
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)["message"]
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise LookupError("not registered with Crossref")
            if exc.code == 429 and attempt < attempts:
                time.sleep(2 * attempt)
                continue
            raise RuntimeError("Crossref answered HTTP %s" % exc.code)
        except urllib.error.URLError as exc:
            if attempt < attempts:
                time.sleep(2 * attempt)
                continue
            raise RuntimeError("could not reach Crossref: %s" % exc.reason)
    raise RuntimeError("gave up after %s attempts" % attempts)


def year_of(work):
    for field in ("issued", "published-print", "published-online", "created"):
        parts = (work.get(field) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            return str(parts[0][0])
    return ""


def author_field(work):
    people = []
    for author in work.get("author") or []:
        family = (author.get("family") or "").strip()
        given = (author.get("given") or "").strip()
        if family:
            people.append("%s, %s" % (family, given) if given else family)
        elif author.get("name"):
            people.append("{%s}" % author["name"].strip())
    return " and ".join(people)


def editor_field(work):
    people = []
    for editor in work.get("editor") or []:
        family = (editor.get("family") or "").strip()
        given = (editor.get("given") or "").strip()
        if family:
            people.append("%s, %s" % (family, given) if given else family)
        elif editor.get("name"):
            people.append("{%s}" % editor["name"].strip())
    return " and ".join(people)


def cite_key(work, used):
    people = work.get("author") or []
    family = ""
    if people:
        family = (people[0].get("family") or people[0].get("name") or "").strip()
    family = ascii_key(family) or "anon"
    year = year_of(work) or "nd"
    word = ""
    title = clean_text((work.get("title") or [""])[0])
    for candidate in re.findall(r"[A-Za-z0-9]+", title):
        if len(candidate) > 3 and candidate.lower() not in ("the", "and", "with", "from", "into", "their", "this", "that"):
            word = candidate.lower()
            break
    base = "%s%s%s" % (family, year, word)
    key = base
    suffix = 0
    while key in used:
        suffix += 1
        key = "%s%s" % (base, chr(96 + suffix))
    used.add(key)
    return key


def build_entry(doi, work, used, include_abstract=False):
    entry_type = ENTRY_TYPES.get(work.get("type") or "", "misc")
    fields = []
    authors = author_field(work)
    if authors:
        fields.append(("author", authors))
    editors = editor_field(work)
    if editors:
        fields.append(("editor", editors))
    title = clean_text((work.get("title") or [""])[0])
    if title:
        fields.append(("title", "{%s}" % latex_escape(title)))
    journal = clean_text((work.get("container-title") or [""])[0])
    if journal:
        name = "booktitle" if entry_type in ("incollection", "inproceedings") else "journal"
        fields.append((name, latex_escape(journal)))
    year = year_of(work)
    if year:
        fields.append(("year", year))
    if work.get("volume"):
        fields.append(("volume", latex_escape(str(work["volume"]))))
    if work.get("issue"):
        fields.append(("number", latex_escape(str(work["issue"]))))
    pages = work.get("page") or ""
    if pages:
        fields.append(("pages", latex_escape(pages.replace("-", "--"))))
    if work.get("publisher"):
        fields.append(("publisher", latex_escape(clean_text(work["publisher"]))))
    if work.get("ISSN"):
        fields.append(("issn", str(work["ISSN"][0])))
    resolved = work.get("DOI") or doi
    fields.append(("doi", resolved))
    fields.append(("url", "https://doi.org/" + resolved))
    if include_abstract:
        abstract = clean_text(work.get("abstract") or "")
        if abstract:
            fields.append(("abstract", latex_escape(abstract)))

    lines = ["@%s{%s," % (entry_type, cite_key(work, used))]
    for index, (name, value) in enumerate(fields):
        comma = "," if index < len(fields) - 1 else ""
        lines.append("  %-9s = {%s}%s" % (name, value, comma))
    lines.append("}")
    return "\n".join(lines)


def bib_blocks(text):
    """Split a .bib file into @-blocks so entries without a DOI survive untouched."""
    parts = re.split(r"(?m)^(?=@)", text)
    return [part.strip() for part in parts if part.strip()]


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Rebuild BibTeX entries from the DOIs in a file, using Crossref."
    )
    parser.add_argument("input", help="file with DOIs, or a .bib file; use - for stdin")
    parser.add_argument("--out", help="write the .bib here instead of stdout")
    parser.add_argument("--abstract", action="store_true", help="include abstracts when Crossref has them")
    parser.add_argument("--delay", type=float, default=0.3, help="seconds between Crossref requests (default 0.3)")
    args = parser.parse_args(argv)

    if args.input == "-":
        text = sys.stdin.read()
        is_bib = False
    else:
        with open(args.input, encoding="utf-8") as handle:
            text = handle.read()
        is_bib = args.input.lower().endswith(".bib")

    entries = []
    kept = []
    failures = []
    used = set()
    total = 0

    if is_bib:
        for block in bib_blocks(text):
            dois = find_dois(block)
            if not dois:
                kept.append(block)
                continue
            total += 1
            doi = dois[0]
            try:
                work = fetch_work(doi)
            except (LookupError, RuntimeError) as exc:
                failures.append((doi, str(exc)))
                kept.append(block)
                continue
            entries.append(build_entry(doi, work, used, args.abstract))
            time.sleep(args.delay)
    else:
        dois = find_dois(text)
        total = len(dois)
        for doi in dois:
            try:
                work = fetch_work(doi)
            except (LookupError, RuntimeError) as exc:
                failures.append((doi, str(exc)))
                continue
            entries.append(build_entry(doi, work, used, args.abstract))
            time.sleep(args.delay)

    output = "\n\n".join(entries + kept) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(output)
        print("wrote %s (%d rebuilt, %d kept as they were, %d failed)"
              % (args.out, len(entries), len(kept), len(failures)), file=sys.stderr)
    else:
        sys.stdout.write(output)

    for doi, reason in failures:
        print("not rebuilt: %s (%s)" % (doi, reason), file=sys.stderr)
    if total and not entries:
        print("no entries were rebuilt - check the input", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
