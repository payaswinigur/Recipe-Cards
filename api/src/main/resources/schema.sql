-- Same four tables as the Flask version of Digital Recipe Cards.
-- Ingredient names are stored once and linked to recipes through recipe_ingredients.

CREATE TABLE IF NOT EXISTS recipes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    image_url   TEXT,
    servings    TEXT
);

CREATE TABLE IF NOT EXISTS ingredients (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL UNIQUE COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS recipe_ingredients (
    recipe_id      INTEGER NOT NULL REFERENCES recipes(id)     ON DELETE CASCADE,
    ingredient_id  INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE RESTRICT,
    quantity       TEXT,
    position       INTEGER NOT NULL,
    PRIMARY KEY (recipe_id, ingredient_id)
);

CREATE TABLE IF NOT EXISTS directions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id    INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    step_number  INTEGER NOT NULL,
    instruction  TEXT NOT NULL,
    UNIQUE (recipe_id, step_number)
);

CREATE INDEX IF NOT EXISTS idx_recipe_ingredients_ingredient ON recipe_ingredients(ingredient_id);
