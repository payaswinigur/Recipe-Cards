"""Digital Recipe Cards — a Flask CRUD app over a normalized SQLite database.

Routes:
    GET   /                       list every recipe, with search
    GET   /recipe/<id>            one recipe card
    GET   /recipe/new             blank form
    POST  /recipe/new             create
    GET   /recipe/<id>/edit       form filled with existing values
    POST  /recipe/<id>/edit       update
    POST  /recipe/<id>/delete     delete
    GET   /scan                   scan a paper card (React page)
    POST  /api/scan               photo in, draft recipe out; saves nothing
    POST  /api/recipes            create a recipe from JSON
"""

import os
from pathlib import Path

from flask import (
    Flask, abort, flash, jsonify, redirect, render_template, request, url_for
)

import db as database
import scan as scanner
import seed as seeder

BASE_DIR = Path(__file__).resolve().parent


def create_app(database_path=None):
    app = Flask(__name__)
    app.config["DATABASE"] = (
        database_path
        or os.environ.get("DATABASE_PATH")
        or str(BASE_DIR / "recipes.db")
    )
    # Only used to sign flash-message cookies. Set a real value in the
    # environment before running anywhere but your own machine.
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-not-a-secret")

    # Flask refuses anything bigger before reading it into memory.
    app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024

    app.teardown_appcontext(database.close_db)

    # On a host with an ephemeral disk (Render's free tier, for one), the
    # database file is gone after every restart. Build and seed it on the
    # way up so the deployed demo is never an empty page, and so anyone who
    # deletes every recipe only does so until the next restart.
    #
    # This is a no-op once the schema exists, so it never touches real data.
    with app.app_context():
        if not database.is_initialized():
            database.init_db()
            seeder.seed()

    # ---------------------------------------------------------------- read

    @app.route("/")
    def index():
        search = (request.args.get("q") or "").strip()
        recipes = database.list_recipes(search or None)
        return render_template("index.html", recipes=recipes, search=search)

    @app.route("/recipe/<int:recipe_id>")
    def detail(recipe_id):
        data = database.get_recipe(recipe_id)
        if data is None:
            abort(404)
        return render_template("detail.html", **data)

    # -------------------------------------------------------------- create

    @app.route("/recipe/new", methods=["GET", "POST"])
    def create():
        if request.method == "GET":
            return render_template("form.html", recipe=None, ingredients=[], directions=[])

        form = _read_form(request.form)
        error = _validate(form)
        if error:
            flash(error, "error")
            return render_template("form.html", recipe=form, **_echo(form)), 400

        recipe_id = database.create_recipe(
            form["name"], form["image_url"], form["servings"],
            form["ingredients"], form["directions"],
        )
        flash(f"Added “{form['name']}”.", "success")
        return redirect(url_for("detail", recipe_id=recipe_id))

    # -------------------------------------------------------------- update

    @app.route("/recipe/<int:recipe_id>/edit", methods=["GET", "POST"])
    def edit(recipe_id):
        data = database.get_recipe(recipe_id)
        if data is None:
            abort(404)

        if request.method == "GET":
            return render_template(
                "form.html",
                recipe=data["recipe"],
                ingredients=data["ingredients"],
                directions=[d["instruction"] for d in data["directions"]],
            )

        form = _read_form(request.form)
        error = _validate(form)
        if error:
            flash(error, "error")
            return render_template("form.html", recipe=form, **_echo(form)), 400

        database.update_recipe(
            recipe_id, form["name"], form["image_url"], form["servings"],
            form["ingredients"], form["directions"],
        )
        database.prune_orphan_ingredients()
        flash("Changes saved.", "success")
        return redirect(url_for("detail", recipe_id=recipe_id))

    # -------------------------------------------------------------- delete

    @app.route("/recipe/<int:recipe_id>/delete", methods=["POST"])
    def delete(recipe_id):
        if not database.delete_recipe(recipe_id):
            abort(404)
        database.prune_orphan_ingredients()
        flash("Recipe deleted.", "success")
        return redirect(url_for("index"))

    # ---------------------------------------------------------------- scan

    @app.route("/scan")
    def scan():
        return render_template("scan.html")

    @app.route("/api/scan", methods=["POST"])
    def api_scan():
        photo = request.files.get("photo")
        if photo is None:
            return jsonify(error="Choose a photo first."), 400
        try:
            lines = scanner.read_lines(scanner.open_photo(photo.read()))
        except scanner.BadPhoto as problem:
            return jsonify(error=str(problem)), 400
        draft = scanner.parse(lines, database.list_ingredient_names())
        if not draft["ingredients"] and not draft["directions"]:
            return jsonify(error="Couldn't find a recipe in that photo. Try a closer, brighter one."), 422
        return jsonify(draft)

    @app.route("/api/recipes", methods=["POST"])
    def api_create():
        recipe = _read_json(request.get_json(silent=True))
        if recipe is None:
            return jsonify(error="That recipe is not in the right format."), 400
        error = _validate(recipe)
        if error:
            return jsonify(error=error), 400
        recipe_id = database.create_recipe(**recipe)
        flash(f"Added “{recipe['name']}”.", "success")
        return jsonify(url=url_for("detail", recipe_id=recipe_id)), 201

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error="Photos can be up to 15 MB."), 413

    # --------------------------------------------------------------- error

    @app.errorhandler(404)
    def not_found(_):
        return render_template("404.html"), 404

    # ----------------------------------------------------------- CLI setup

    @app.cli.command("init-db")
    def init_db_command():
        """Create the tables, then load the starter recipes."""
        database.init_db()
        seeder.seed()
        print(f"Initialized {app.config['DATABASE']}")

    return app


# -------------------------------------------------------------------------
# form helpers
# -------------------------------------------------------------------------

def _read_form(form):
    """Turn the posted form into the shape db.py expects.

    Ingredient rows arrive as parallel lists, so quantity[i] pairs with
    name[i]. Directions arrive as one textarea, one step per line.
    """
    quantities = form.getlist("quantity")
    names = form.getlist("ingredient")
    ingredients = [
        {"quantity": q, "name": n}
        for q, n in zip(quantities, names)
        if n.strip()
    ]
    directions = [
        line.strip()
        for line in (form.get("directions") or "").splitlines()
        if line.strip()
    ]
    return {
        "name": (form.get("name") or "").strip(),
        "image_url": (form.get("image_url") or "").strip(),
        "servings": (form.get("servings") or "").strip(),
        "ingredients": ingredients,
        "directions": directions,
    }


def _read_json(body):
    """The same shape as _read_form, from JSON. None if any type is wrong."""
    try:
        recipe = {
            "name": body["name"].strip(),
            "image_url": "",
            "servings": body["servings"].strip(),
            "ingredients": [
                {"quantity": row["quantity"].strip(), "name": row["name"].strip()}
                for row in body["ingredients"] if row["name"].strip()
            ],
            "directions": [step.strip() for step in body["directions"] if step.strip()],
        }
    except (AttributeError, KeyError, TypeError):
        return None
    return recipe


def _validate(form):
    """Return an error message, or None if the form is usable."""
    if not form["name"]:
        return "A recipe needs a name."
    if not form["ingredients"]:
        return "A recipe needs at least one ingredient."
    if not form["directions"]:
        return "A recipe needs at least one direction."
    return None


def _echo(form):
    """Re-render the form with what the user typed, so a validation error
    does not throw away their work."""
    return {"ingredients": form["ingredients"], "directions": form["directions"]}


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
