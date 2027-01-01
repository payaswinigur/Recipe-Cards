"""Scores the scanner on photos where the right answer is known.

Usage:  python measure.py            the final score, on test-cards/
        python measure.py --show     also list every mistake
"""
import json
import sys
from pathlib import Path

import scan
from seed import RECIPES

# The site starts with these, so the scanner knows them too.
KNOWN = sorted({i["name"] for r in RECIPES for i in r["ingredients"]})


def tidy(text):
    return " ".join(text.lower().replace("’", "'").split()).strip(" .")


def compare(draft, answer):
    """Yield (kind, right?, expected, was it highlighted?) for every piece of a card."""
    yield "names", tidy(draft["name"]) == tidy(answer["name"]), answer["name"], draft["nameCheck"]
    yield "servings", tidy(draft["servings"]) == tidy(answer["servings"]), answer["servings"], False
    found = {(tidy(i["quantity"]), tidy(i["name"])) for i in draft["ingredients"]}
    for item in answer["ingredients"]:
        want = (tidy(item["quantity"]), tidy(item["name"]))
        flagged = any(i["check"] for i in draft["ingredients"] if want[0] == tidy(i["quantity"]) or want[1] == tidy(i["name"]))
        yield "ingredients", want in found, " | ".join(want), flagged
    steps = [tidy(s["text"]) for s in draft["directions"]]
    for n, step in enumerate(answer["directions"]):
        flagged = n < len(steps) and draft["directions"][n]["check"]
        yield "steps", tidy(step) in steps, step, flagged


if __name__ == "__main__":
    folder = Path("practice-cards" if "--practice" in sys.argv else "test-cards")
    totals, wrong, caught = {}, 0, 0
    for name, answer in json.loads((folder / "answers.json").read_text()).items():
        draft = scan.parse(scan.read_lines(scan.open_photo((folder / name).read_bytes())), KNOWN)
        for kind, right, expected, flagged in compare(draft, answer):
            count = totals.setdefault(kind, [0, 0])
            count[0] += right
            count[1] += 1
            wrong += not right
            caught += flagged and not right
            if not right and "--show" in sys.argv:
                print(f"{name}  missed: {expected}")
        if "--show" in sys.argv and draft["ingredients"] == []:
            print(name, draft)
    for kind, (right, total) in totals.items():
        print(f"{kind:12}{right}/{total}  {right / total:.1%}")
    right, total = (sum(c[i] for c in totals.values()) for i in (0, 1))
    print(f"{'everything':12}{right}/{total}  {right / total:.1%}")
    print(f"{caught} of the {wrong} mistakes were highlighted for the person to check")
