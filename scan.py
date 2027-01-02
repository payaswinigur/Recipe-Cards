"""Turns a photo of a printed recipe card into a draft recipe.

Three steps, each its own function:
    open_photo   check the upload really is an image, and clean it up
    read_lines   Tesseract finds the text, and says how sure it is of each line
    parse        work out which lines are the name, ingredients and steps

Nothing here saves anything. The person checks the draft first.
"""

import re
from io import BytesIO

import pytesseract
from PIL import Image, ImageChops, ImageFilter, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

register_heif_opener()                     # iPhone photos are often HEIC

MAX_PIXELS = 50_000_000                    # a small file can unpack into a huge image
SURE = 70                                  # Tesseract scores 0-100; below this, ask the person to check


class BadPhoto(Exception):
    """The photo can't be used. The message says why."""


# ------------------------------------------------------------------ photo

def open_photo(raw):
    """Go by what is inside the file, not by its name, which anyone can change."""
    try:
        photo = Image.open(BytesIO(raw), formats=["JPEG", "PNG", "HEIF"])
        if photo.width * photo.height > MAX_PIXELS:
            raise BadPhoto("That photo is too large.")
        photo = ImageOps.exif_transpose(photo)          # phones store "rotate me" as a note
        photo = photo.convert("L")                      # grayscale
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        raise BadPhoto("Use a JPEG, PNG or HEIC photo.")
    # Tesseract reads best when letters are about 30 pixels tall.
    scale = 2000 / max(photo.size)
    photo = photo.resize((max(1, round(photo.width * scale)), max(1, round(photo.height * scale))))
    return straighten(even_out_light(photo))


def even_out_light(photo):
    """Remove shadows: work out how bright the bare paper is at each spot, then
    keep only how much darker the ink is than the paper around it."""
    small = photo.resize((photo.width // 8 + 1, photo.height // 8 + 1))
    paper = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6)).resize(photo.size)
    ink = ImageChops.subtract(paper, photo)
    return ImageOps.autocontrast(ImageOps.invert(ink), cutoff=1)


def straighten(photo):
    """Try small turns and keep the best one. When text is level, rows of pixels
    switch sharply between inky lines and blank gaps, so look for the sharpest switching."""
    small = photo.resize((600, max(1, 600 * photo.height // photo.width)))

    def sharpness(angle):
        turned = small.rotate(angle, Image.Resampling.BILINEAR, fillcolor=255)
        rows = list(turned.resize((1, turned.height), Image.Resampling.BOX).tobytes())   # each row's average
        return sum((a - b) ** 2 for a, b in zip(rows, rows[1:]))

    best = max((step / 2 for step in range(-16, 17)), key=sharpness)
    return photo.rotate(best, Image.Resampling.BICUBIC, fillcolor=255)


# ------------------------------------------------------------------- text

def read_lines(photo):
    """Return [{"text", "sure"}], top to bottom. "sure" is the least certain word's score."""
    try:
        # psm 4: one column of text in different sizes, which is what a card is
        data = pytesseract.image_to_data(photo, config="--psm 4", timeout=30,
                                         output_type=pytesseract.Output.DICT)
    except pytesseract.TesseractNotFoundError:
        raise BadPhoto("Scanning needs Tesseract installed. See the README.")
    except RuntimeError:
        raise BadPhoto("That photo took too long to read. Try a closer, clearer one.")

    lines = {}
    for i, word in enumerate(data["text"]):
        if word.strip():
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            lines.setdefault(key, []).append((word, float(data["conf"][i])))
    return [{"text": " ".join(w for w, _ in words), "sure": min(c for _, c in words)}
            for words in lines.values()]


# ------------------------------------------------------------------ parse

INGREDIENTS = re.compile(r"^\W*(ingredients?|you(’|')?ll need)\W*$", re.I)
DIRECTIONS = re.compile(r"^\W*(directions?|instructions?|method|steps|preparation)\W*$", re.I)
SERVINGS = re.compile(r"\b(serves|servings?|makes|yields?)\b.*\d|\d.*\bservings?\b", re.I)
BULLET = re.compile(r"^(?:[•·*+«»¢©®°\-–—~]|[eo](?=\s+[\d¼½¾⅓⅔⅛]))+\s*")
STEP_NUMBER = re.compile(r"^\d{1,2}\s*[.):]\s+")

NUMBER = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+\s?[¼½¾⅓⅔⅛]|[¼½¾⅓⅔⅛]|\d+(?:\.\d+)?)"
UNIT = (r"(?:cups?|tbsps?|tablespoons?|tsps?|teaspoons?|g|kg|grams?|ml|l|liters?|oz|ounces?|lbs?|pounds?"
        r"|cloves?|cans?|sticks?|pinch(?:es)?|slices?|sprigs?|bunch(?:es)?|packages?|pkgs?)")
QUANTITY = re.compile(rf"^({NUMBER}(?:\s*(?:-|–|to)\s*{NUMBER})?(?:\s*{UNIT}\b\.?)?|(?:a\s+)?pinch)\s+(?:of\s+)?(.+)$", re.I)
TO_TASTE = re.compile(r"^(.+?),?\s+to taste\.?$", re.I)


def fix_misreads(text, known):
    """Undo mistakes Tesseract makes often at the start of an ingredient."""
    text = re.sub(r"^1(?=[1-3]/[2348]\b)", "1 ", text)           # "11/2 cups" -> "1 1/2 cups"
    text = re.sub(rf"^({NUMBER})\s*(Ib|1b)(?=s?\b)", r"\1 lb", text)   # "2 Ibs" -> "2 lbs"
    text = re.sub(rf"^({NUMBER})(?={UNIT}\b)", r"\1 ", text, flags=re.I)   # "1tsp" -> "1 tsp"
    if match := re.match(r"^[lLI|](\s*)(.+)$", text):            # "legg" -> "1 egg"
        names = {k.lower() for k in known}
        rest = match[2].lower()
        if match[1] or rest in names or rest + "s" in names:     # but leave "lemon" alone
            text = "1 " + match[2]
    return text


def split_ingredient(text):
    """'2 tbsp olive oil' -> ('2 tbsp', 'olive oil')"""
    if match := QUANTITY.match(text):
        return match[1], match[2]
    if match := TO_TASTE.match(text):
        return "to taste", match[1]
    return "", text


def parse(lines, known_ingredients=()):
    """Sort lines into a draft: name, servings, ingredients, directions."""
    draft = {"name": "", "nameCheck": False, "servings": "", "ingredients": [], "directions": []}
    part = "top"
    numbered = False
    for line in lines:
        text, check = line["text"].strip(), line["sure"] < SURE
        if not re.search(r"[^\W_]", text):             # a drawn line or a smudge
            continue
        if INGREDIENTS.match(text):
            part = "ingredients"
        elif DIRECTIONS.match(text):
            part = "directions"
        elif part != "directions" and not draft["servings"] and SERVINGS.search(text):
            draft["servings"] = text
        elif part == "top" and not draft["name"]:
            draft["name"], draft["nameCheck"] = text, check
        elif part == "directions":
            steps = draft["directions"]
            starts_with_number = bool(STEP_NUMBER.match(text))
            numbered = numbered or starts_with_number
            # Long steps wrap onto a second line. With numbered steps, a line with no
            # number continues the last one. Without, a step runs until its full stop.
            new_step = not steps or (starts_with_number if numbered else steps[-1]["text"].endswith((".", "!")))
            text = BULLET.sub("", STEP_NUMBER.sub("", text))
            if new_step:
                steps.append({"text": text, "check": check})
            else:
                steps[-1]["text"] += " " + text
                steps[-1]["check"] |= check
        else:
            quantity, name = split_ingredient(fix_misreads(BULLET.sub("", text), known_ingredients))
            if part == "top" and not quantity:         # a tagline under the title
                continue
            draft["ingredients"].append({"quantity": quantity, "name": name,
                                         "check": check or not quantity,   # the amount may have been missed
                                         "suggestion": closest(name, known_ingredients)})
    return draft


# ------------------------------------------------------------ suggestions

def edit_distance(a, b):
    """How many letters you must add, remove or change to turn a into b (Levenshtein).

    Fills in a grid one row at a time. Each cell is the answer for the first
    few letters of a and b, worked out from three cells already filled in.
    """
    row = list(range(len(b) + 1))
    for i, letter_a in enumerate(a, 1):
        previous, row = row, [i]
        for j, letter_b in enumerate(b, 1):
            row.append(min(previous[j] + 1,                             # remove a letter
                           row[j - 1] + 1,                              # add a letter
                           previous[j - 1] + (letter_a != letter_b)))   # change it, or keep it
    return row[-1]


def closest(name, known):
    """An ingredient already on the site that this is probably a misreading of, or None."""
    name = name.lower()
    allowed = 2 if len(name) >= 8 else 1 if len(name) >= 4 else 0
    best = min(((edit_distance(name, k.lower()), k) for k in known), default=None)
    return best[1] if best and 0 < best[0] <= allowed else None
