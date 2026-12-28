"""Check the PT-BR vector artwork after latexmk has stabilized the references."""

import argparse
import re
from pathlib import Path

import pymupdf


def check(pdf):
    aux = pdf.with_suffix(".aux").read_text(encoding="utf-8")
    # Follow the proposition labels even if earlier edits change pagination.
    targets = {}
    for prop in ("VI.XXXI", "VI.XXXII"):
        match = re.search(r"\\newlabel\{prop:" + re.escape(prop) + r"\}\{\{[^}]*\}\{(\d+)\}", aux)
        if not match:
            raise ValueError(f"Missing {prop} in the auxiliary file")
        targets[prop] = int(match[1])

    errors = []
    with pymupdf.open(pdf) as book:
        for page in book:
            number = page.number + 1
            bounds = page.rect
            # byrnebook.cls uses a mirrored text block, 10 mm inset + 76 mm wide.
            inner = 86 * 72 / 25.4
            left, right = (inner, bounds.width) if number % 2 else (0, bounds.width - inner)
            margin = pymupdf.Rect(left, 0, right, bounds.height)
            figure = pymupdf.Rect()
            for path in page.get_cdrawings():
                box = pymupdf.Rect(path["rect"])
                half = (path.get("width") or 0) / 2
                box += (-half, -half, half, half)
                if box.is_empty:
                    continue
                if not bounds.contains(box):
                    errors.append(f"Page {number} has a path outside the sheet at {box}")
                # Inline glyphs can slightly overhang the type area. Classify
                # each path by its centre, then test the whole diagram.
                if number in targets.values() and margin.contains((box.tl + box.br) / 2):
                    figure |= box
            if number in targets.values():
                # Both outer diagrams span over 40 mm. Reject fragments and
                # small inline illustrations mistaken for a missing diagram.
                if not margin.contains(figure) or figure.width < 35 * 72 / 25.4:
                    errors.append(f"Page {number} has missing or misplaced margin art at {figure}")
        for prop, number in targets.items():
            if not 1 <= number <= len(book):
                errors.append(f"{prop} points outside the book to page {number}")
        if errors:
            raise SystemExit("\n".join(errors[:10]))
        print(f"Checked {len(book)} pages and the outer diagrams at {targets}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    check(parser.parse_args().pdf)
