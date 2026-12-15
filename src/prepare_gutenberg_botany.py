"""Convert two public-domain Gutenberg editions into source-located plant excerpts."""

import argparse
import json
import re
from pathlib import Path


def body(path):
    text = path.read_text(encoding="utf-8-sig")
    start, stop = text.index("*** START OF THE PROJECT GUTENBERG EBOOK"), text.index("*** END OF THE PROJECT GUTENBERG EBOOK")
    return text[text.index("\n", start) + 1:stop]


def greenaway(path):
    text = body(path)
    # The later reversed index runs from sentiments to flowers.
    first = text.index("\nAbecedary ")
    second = text.index("\nAbsence ", first)
    entries = text[first:second]
    for match in re.finditer(r"(?m)^([A-Za-z][^\n]*?) {2,}_([^_\n]+)_\s*$", entries):
        label, meaning = (part.strip() for part in match.groups())
        yield {
            "work_title": "Language of Flowers",
            "author": "Kate Greenaway",
            "url": "https://www.gutenberg.org/ebooks/31591",
            "locator": f"Alphabetical flower catalogue, {label}",
            "culture_region": "western",
            "language": "en",
            "plant_heading": label,
            "passages": [f"{label}\n{meaning}"],
        }


def smith(path):
    text = body(path)
    # The numbered printed headings are distinct from the plates and index.
    headers = list(re.finditer(r"(?m)^([1-4])\. ([A-Z][A-Z'’ ()-]{3,})[ \t]*$", text))
    for index, heading in enumerate(headers):
        label = heading[2].strip()
        end = headers[index + 1].start() if index + 1 < len(headers) else len(text)
        candidates = re.split(r"\n\s*\n", text[heading.end():end].strip())
        paragraphs = [" ".join(part.split()) for part in candidates
                      if part.strip() and not re.match(r"\s*(?:\[|PLATE |INDEX\b)", part)]
        if not paragraphs or len(paragraphs[0]) > 900:
            continue
        first_sentence = re.split(r"(?<=[.!?])\s+(?=[A-Z])", paragraphs[0], maxsplit=1)[0]
        if not 12 <= len(first_sentence) <= 350:
            continue
        yield {
            "work_title": f"Flowers Shown to the Children — {label.title()}",
            "author": "C. E. Smith",
            "url": "https://www.gutenberg.org/ebooks/40040",
            "locator": f"Numbered entry {heading[1]}. {label}, opening sentence",
            "culture_region": "western",
            "language": "en",
            "plant_heading": label,
            "passages": [f"{label}\n{first_sentence}"],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("greenaway", type=Path)
    parser.add_argument("smith", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    first, second = list(greenaway(args.greenaway)), list(smith(args.smith))
    if not first or not second:
        parser.error("Both Gutenberg inputs must contain their edition's printed plant entries.")
    args.output.write_text(json.dumps(first + second, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"31591": len(first), "40040": len(second)}))


if __name__ == "__main__":
    main()
