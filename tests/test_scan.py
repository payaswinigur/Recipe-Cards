from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

import scan
from app import create_app

CARD = Path(__file__).parent.parent / "test-cards" / "brownies-1.jpg"


@pytest.fixture
def client(tmp_path):
    return create_app(str(tmp_path / "test.db")).test_client()


def upload(client, raw, name="card.jpg"):
    return client.post("/api/scan", data={"photo": (BytesIO(raw), name)})


def lines(*texts, sure=95):
    return [{"text": t, "sure": sure} for t in texts]


# ------------------------------------------------------------------ parsing

@pytest.mark.parametrize("text, expected", [
    ("2 tbsp olive oil", ("2 tbsp", "olive oil")),
    ("1 1/2 cups flour", ("1 1/2 cups", "flour")),
    ("½ cup of milk", ("½ cup", "milk")),
    ("2-3 cloves garlic", ("2-3 cloves", "garlic")),
    ("3 eggs", ("3", "eggs")),
    ("4 green onions", ("4", "green onions")),      # "g" is a unit, "green" is not
    ("salt, to taste", ("to taste", "salt")),
    ("parsley", ("", "parsley")),
])
def test_split_ingredient(text, expected):
    assert scan.split_ingredient(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("11/2 cups flour", "1 1/2 cups flour"),
    ("legg", "1 egg"),
    ("lemon", "lemon"),
    ("2 Ibs potatoes", "2 lbs potatoes"),
    ("1tsp salt", "1 tsp salt"),
])
def test_fix_misreads(text, expected):
    assert scan.fix_misreads(text, ["eggs"]) == expected


def test_wrapped_steps_are_joined():
    numbered = scan.parse(lines("Soup", "Directions", "1. Chop the onion and", "carrots.", "2. Simmer."))
    plain = scan.parse(lines("Soup", "Directions", "Chop the onion and", "carrots.", "Simmer."))
    for draft in (numbered, plain):
        assert [s["text"] for s in draft["directions"]] == ["Chop the onion and carrots.", "Simmer."]


def test_unsure_lines_are_marked():
    draft = scan.parse(lines("Soup", "Ingredients") + lines("1 onion", sure=40) + lines("2 carrots", "salt"))
    assert [i["check"] for i in draft["ingredients"]] == [True, False, True]


# -------------------------------------------------------------- suggestions

@pytest.mark.parametrize("a, b, distance", [("garlic", "garlic", 0), ("garlc", "garlic", 1), ("kitten", "sitting", 3), ("", "egg", 3)])
def test_edit_distance(a, b, distance):
    assert scan.edit_distance(a, b) == scan.edit_distance(b, a) == distance


def test_suggests_only_close_names():
    known = ["garlic", "olive oil", "egg"]
    assert scan.closest("garlc", known) == "garlic"
    assert scan.closest("0live oi", known) == "olive oil"
    assert scan.closest("Garlic", known) is None        # already right
    assert scan.closest("leg", known) is None           # too short to guess
    assert scan.closest("salmon", known) is None
    assert scan.closest("salmon", []) is None


# -------------------------------------------------------------------- photos

def test_photo_to_saved_recipe(client):
    draft = upload(client, CARD.read_bytes()).get_json()
    assert draft["name"] == "Brownies"
    assert len(draft["ingredients"]) == 6 and len(draft["directions"]) == 4

    draft["directions"] = [step["text"] for step in draft["directions"]]
    saved = client.post("/api/recipes", json=draft)
    assert saved.status_code == 201
    page = client.get(saved.get_json()["url"]).text
    assert "Brownies" in page and "cocoa powder" in page
    assert "Brownies" in client.get("/?q=cocoa").text


def test_scanning_saves_nothing(client):
    upload(client, CARD.read_bytes())
    assert "Brownies" not in client.get("/").text


def test_sideways_iphone_photo(client):
    photo = Image.open(CARD).rotate(90, expand=True)
    tag = Image.Exif()
    tag[0x0112] = 6                                     # "turn me a quarter clockwise"
    raw = BytesIO()
    photo.save(raw, "HEIF", exif=tag.tobytes(), quality=85)
    assert upload(client, raw.getvalue(), "IMG_1.HEIC").get_json()["name"] == "Brownies"


@pytest.mark.parametrize("raw", [b"", b"not a photo", b"\xff\xd8\xff", b"<svg></svg>", CARD.read_bytes()[:3000]])
def test_fake_or_broken_photos_are_refused(client, raw):
    reply = upload(client, raw)                         # named card.jpg, but it isn't one
    assert reply.status_code == 400 and reply.get_json()["error"]


def test_blank_photo_and_no_photo(client):
    raw = BytesIO()
    Image.new("RGB", (800, 600), "white").save(raw, "JPEG")
    assert upload(client, raw.getvalue()).status_code == 422
    assert client.post("/api/scan").status_code == 400


def test_photo_over_15_mb_is_refused(client):
    assert upload(client, b"x" * (16 * 1024 * 1024)).status_code == 413


@pytest.mark.parametrize("body", [None, [], "hi", {}, {"name": 5, "servings": "", "ingredients": [], "directions": []},
                                  {"name": "Soup", "servings": "", "ingredients": [], "directions": ["Stir."]}])
def test_bad_recipes_get_a_400(client, body):
    assert client.post("/api/recipes", json=body).status_code == 400
