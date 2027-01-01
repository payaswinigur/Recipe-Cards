# Digital Recipe Cards

Take a photo of a printed recipe card and get a clean digital one. You can also write, edit,
and search recipes, including by an ingredient you already have in the fridge.

**98% of details read correctly** (471 of 480) on 40 computer-made test photos. Photo clean-up
raised that from 87%.

<img src="docs/scan.png" alt="A photo of a cornbread recipe card above the editable recipe the scanner made from it" width="420">

## Features

- **Full CRUD** — create, read, update, and delete recipes through the browser.
- **Scan a paper card** — take a photo of a printed card, check what was read,
  and save it as a digital one.
- **Search by recipe or by ingredient** — "garlic" returns every recipe that
  uses it, resolved through a single indexed join.
- **Structured recipe data** — ingredients keep quantity and name in separate
  fields, and directions stay an ordered sequence, so the card layout stays
  correct for a recipe of any length.
- **Server-side validation** that reports what is missing and gives back what
  you already typed instead of clearing the form.

## The schema

Four tables, normalized to third normal form:

```
recipes ──┬── recipe_ingredients ──── ingredients
          └── directions
```

The decision worth explaining is `recipe_ingredients`. Ingredient *names* live
in their own table with a `UNIQUE` constraint, and the join table connects a
name to a recipe along with a quantity.

That means "olive oil" is stored exactly once no matter how many recipes use
it. The alternative — repeating the text on every recipe row — makes
"which recipes use pancetta?" a scan over duplicated strings, and makes a typo
in one row invisible. Here it is an indexed lookup.

Quantity lives on the join row rather than on the ingredient, because 200 g of
spaghetti is a fact about *this recipe's use of* spaghetti, not about spaghetti.

Directions stay a plain child table: a step belongs to exactly one recipe, so
there is nothing to deduplicate and a many-to-many would only add a join.

Two constraints do real work:

- `ON DELETE CASCADE` on both child tables means deleting a recipe removes its
  ingredient links and directions in the same statement — no orphan rows.
- `ON DELETE RESTRICT` on `ingredients` stops a name being deleted while a
  recipe still points at it. `prune_orphan_ingredients()` clears names nothing
  references any more.

SQLite leaves foreign keys **off** by default, per connection, so `db.py` issues
`PRAGMA foreign_keys = ON` on every connection. Without it the cascade rules are
silently inert.

## Scanning a card

1. **Clean up the photo** (`open_photo`): check it really is an image, even out
   shadows, and straighten it.
2. **Read the text** (`read_lines`): Tesseract, a free text reader that runs on
   your own computer, returns each line and how sure it is.
3. **Sort the lines** (`parse`): work out the name, servings, ingredients and steps.
4. **Suggest fixes** (`closest`): compare each ingredient with ones already on the
   site using edit distance, so "garlc" offers "garlic".
5. **Check it**: a React and TypeScript screen shows the photo and the draft.
   Nothing is saved until you press Create recipe, and the photo is never stored.

### How accurate is it?

`python measure.py` scores 40 test photos of 8 recipes the scanner was not tuned on:

| | Details right |
|---|---|
| Without photo clean-up | 417 of 480 (86.9%) |
| With photo clean-up | **471 of 480 (98.1%)** |

The photos are computer-made: printed text, tilted, shadowed and blurred to look
like phone photos. Real photos will probably score lower.

### Limits

- Printed cards only. It is not made for handwriting.
- Cards need "Ingredients" and "Directions" headings, or similar words.
- Highlighting caught only 2 of the 9 mistakes, so compare everything before saving.
- Render's free Python setup has no Tesseract, so scanning won't work there yet.

## Running it

Install Tesseract first. On a Mac with [Homebrew](https://brew.sh): `brew install tesseract`

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

flask --app app init-db           # create the tables and load starter recipes
flask --app app run --debug
```

Open http://127.0.0.1:5000.

`init-db` drops and recreates the tables, so re-running it resets everything.

### Tests

| What | Command | Covers |
|---|---|---|
| Web app and scanner | `python -m pytest` | 36 tests: reading cards, missing data, fake image files, oversized uploads |
| Java API | `cd api && mvn test` | 7 tests that send real HTTP requests |
| Scan screen | `cd frontend && npm run build` | TypeScript type checks |

Run `pip install pytest` before the first one.

To change the scan screen, edit the files in `frontend/`, then:

```bash
cd frontend
npm install
npm run build
```

## The Java API

`api/` has a second version of the back end: a REST API in Java that uses the same four tables and
sends JSON, so another app could use the recipes. See [api/README.md](api/README.md).

## Deploying

This is a Flask app, so it needs a Python process running. GitHub Pages serves
static files only and cannot host it.

It is set up for [Render](https://render.com) via `render.yaml`:

1. Push this repo to GitHub.
2. On Render: **New → Blueprint**, pick the repo, **Apply**.
3. Render reads `render.yaml`, installs the dependencies, and starts gunicorn.

The free tier has an ephemeral disk, so `DATABASE_PATH` points at `/tmp` and
`create_app()` builds and seeds the database on startup whenever the file is
missing. A restart therefore restores the starter recipes rather than serving an
empty page. That is deliberate for a public demo: anyone can try the delete
button, and the site repairs itself.

Gunicorn runs a single worker with four threads. SQLite is one file, and
multiple worker processes writing to it produce "database is locked" errors;
threads give the concurrency without the contention.

For persistent data instead, attach a Render disk and point `DATABASE_PATH` at
it, or deploy to a host with a persistent filesystem.

## Layout

```
app.py           routes and form handling
db.py            every SQL statement in the project
scan.py          photo in, draft recipe out
measure.py       accuracy score (make_cards.py makes its photos)
frontend/        the scan screen, in React and TypeScript
api/             the REST API, in Java
tests/           tests for the web app and scanner
schema.sql       table definitions, constraints, indexes
seed.py          starter recipes
templates/       Jinja templates (base, index, detail, form, 404)
static/style.css hand-written CSS, no framework
```

SQL is kept out of the route handlers entirely: `app.py` is about HTTP, `db.py`
is about data. Create and update share one `_replace_children()` helper so the
two write paths cannot drift apart.

## Built with

Python · Flask · Java · SQLite · Tesseract · React · TypeScript · Jinja2 · HTML · CSS

The card scanner was built with AI assistance from Claude.
