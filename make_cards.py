"""Makes the test photos: printed cards that look like they were shot on a phone.

You don't need to run this, since the photos are already in test-cards/.
It needs Liberation, DejaVu and other Linux fonts.

Usage:  python make_cards.py
"""
import json
import random
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

FONTS = ["Liberation Sans", "Liberation Serif", "DejaVu Serif", "Gelasio", "Carlito", "Courier Prime",
         "Fira Sans", "Crimson Text"]
HEADINGS = [("Ingredients", "Directions"), ("INGREDIENTS", "INSTRUCTIONS"), ("Ingredients:", "Method:"),
            ("You'll need", "Steps")]

# name | servings | ingredients (quantity~name) | steps
PRACTICE = """
Banana Bread|Makes 1 loaf|3~ripe bananas;1/3 cup~melted butter;3/4 cup~sugar;1~egg;1 tsp~baking soda;1 1/2 cups~flour|Heat the oven to 350 F and grease a loaf pan.;Mash the bananas and stir in the butter.;Mix in the sugar, egg and baking soda, then fold in the flour until just combined.;Bake for 55 minutes.
Tomato Soup|Serves 4|2 tbsp~olive oil;1~onion;3 cloves~garlic;2 cans~whole tomatoes;2 cups~vegetable stock;to taste~salt|Warm the oil and cook the onion until soft.;Add the garlic and cook for one minute.;Pour in the tomatoes and stock and simmer for 20 minutes, stirring now and then.;Blend until smooth.
Guacamole|Serves 6|3~avocados;1~lime;1/2 cup~red onion;2 tbsp~cilantro;1/2 tsp~salt|Mash the avocados with the lime juice.;Stir in the onion, cilantro and salt.;Serve right away.
Pancakes|Serves 3|1 1/2 cups~flour;1 tbsp~sugar;2 tsp~baking powder;1 1/4 cups~milk;1~egg;3 tbsp~butter|Whisk the dry ingredients together.;Add the milk, egg and melted butter and stir until nearly smooth.;Cook on a hot griddle until bubbles form, then flip.
Chicken Noodle Soup|Serves 6|1 tbsp~olive oil;1~onion;2~carrots;2~celery stalks;6 cups~chicken broth;2 cups~egg noodles;1/2 tsp~thyme|Cook the onion, carrots and celery in the oil until tender.;Add the broth and thyme and bring everything to a boil.;Stir in the noodles and cook for 8 minutes, until they are soft but not falling apart.;Season and serve hot.
Oatmeal Cookies|Makes 24 cookies|1 cup~butter;1 cup~brown sugar;2~eggs;1 tsp~vanilla;1 1/2 cups~flour;1 tsp~cinnamon;3 cups~rolled oats|Beat the butter and sugar until fluffy.;Mix in the eggs and vanilla.;Stir in the flour, cinnamon and oats to make a thick dough.;Drop spoonfuls onto a tray and bake at 350 F for 11 minutes.
Beef Tacos|Serves 4|1 lb~ground beef;2 tsp~chili powder;1 tsp~cumin;8~corn tortillas;1 cup~shredded lettuce;1/2 cup~cheddar cheese|Brown the beef in a wide pan and drain off the fat.;Add the spices with a splash of water and simmer for 5 minutes.;Warm the tortillas and fill them with beef, lettuce and cheese.
Potato Salad|Serves 8|2 lbs~red potatoes;3/4 cup~mayonnaise;1 tbsp~mustard;3~hard boiled eggs;1/4 cup~pickle relish;to taste~black pepper|Boil the potatoes until a fork slides in easily, then let them cool.;Whisk the mayonnaise, mustard and relish in a big bowl.;Fold in the potatoes and chopped eggs.;Chill for two hours before serving.
Apple Crisp|Serves 6|6~apples;1/2 cup~white sugar;1 tsp~cinnamon;1 cup~rolled oats;1/2 cup~flour;1/3 cup~cold butter|Slice the apples and toss them with the sugar and cinnamon.;Rub the oats, flour and butter together until crumbly.;Spread the topping over the apples and bake at 375 F for 40 minutes, until golden.
Garlic Shrimp|Serves 2|12 oz~shrimp;4 cloves~garlic;3 tbsp~butter;1~lemon;2 tbsp~parsley;1 pinch~red pepper flakes|Melt the butter and cook the garlic for 30 seconds.;Add the shrimp and pepper flakes and cook for 2 minutes on each side.;Squeeze over the lemon and scatter with parsley.
Black Bean Chili|Serves 6|2 tbsp~vegetable oil;1~green pepper;2 cans~black beans;1 can~diced tomatoes;1 tbsp~chili powder;1 cup~water|Soften the pepper in the oil over medium heat.;Stir in the chili powder and cook until it smells toasty.;Add the beans, tomatoes and water and simmer for 30 minutes with the lid off.
Lemonade|Makes 8 cups|1 cup~sugar;7 cups~cold water;1 1/2 cups~lemon juice;1 bunch~mint|Heat the sugar with one cup of the water until it dissolves.;Stir in the lemon juice and the rest of the water.;Pour over ice and top with mint.
Fried Rice|Serves 4|3 cups~cooked rice;2~eggs;1 cup~frozen peas;3 tbsp~soy sauce;2 tsp~sesame oil;4~green onions|Scramble the eggs in a hot pan and set them aside.;Fry the rice and peas until the rice starts to crisp.;Add the soy sauce, sesame oil and eggs and toss well.;Top with sliced green onions.
Blueberry Muffins|Makes 12 muffins|2 cups~flour;3/4 cup~sugar;2 tsp~baking powder;1/2 cup~milk;1/2 cup~melted butter;2~eggs;1 1/2 cups~blueberries|Heat the oven to 375 F and line a muffin tin.;Whisk the flour, sugar and baking powder together.;Stir in the milk, butter and eggs, stopping as soon as the flour disappears.;Fold in the blueberries.;Bake for 25 minutes.
"""
FINAL = """
Corn Chowder|Serves 5|4 slices~bacon;1~yellow onion;3 cups~sweet corn;2~russet potatoes;4 cups~whole milk;1/4 tsp~paprika|Fry the bacon until crisp and set it aside.;Cook the onion in the bacon fat for 6 minutes.;Add the corn, potatoes, milk and paprika and simmer gently until the potatoes are tender.;Crumble the bacon on top.
Brownies|Makes 16 squares|1/2 cup~unsalted butter;1 1/4 cups~sugar;2~large eggs;3/4 cup~cocoa powder;1/2 cup~flour;1 pinch~salt|Line a square pan and heat the oven to 325 F.;Melt the butter with the sugar and let it cool a little.;Beat in the eggs one at a time.;Fold in the cocoa, flour and salt, scrape into the pan and bake for 28 minutes.
Greek Salad|Serves 4|1~cucumber;4~tomatoes;1/2 cup~black olives;6 oz~feta cheese;3 tbsp~olive oil;1 tbsp~red wine vinegar;1 tsp~dried oregano|Chop the cucumber and tomatoes into large chunks.;Add the olives and feta.;Shake the oil, vinegar and oregano in a jar and pour over the salad just before serving.
Meatloaf|Serves 6|1 1/2 lbs~ground turkey;1~egg;3/4 cup~breadcrumbs;1/3 cup~ketchup;1~small onion;2 tsp~worcestershire sauce|Heat the oven to 375 F.;Grate the onion and mix it with everything except the ketchup.;Shape into a loaf and brush the ketchup over the top.;Bake for one hour and rest for 10 minutes before you slice it.
Hummus|Makes 2 cups|1 can~chickpeas;1/4 cup~tahini;2 cloves~garlic;1~lemon;2 tbsp~ice water;to taste~salt|Drain the chickpeas and save a spoonful for the top.;Blend the tahini, garlic and lemon juice until pale.;Add the chickpeas and ice water and blend for 3 minutes.;Season and drizzle with oil.
French Toast|Serves 2|4 slices~thick bread;2~eggs;1/2 cup~heavy cream;1 tsp~vanilla extract;1/2 tsp~nutmeg;1 tbsp~butter|Whisk the eggs, cream, vanilla and nutmeg in a shallow dish.;Soak the bread for one minute on each side.;Fry in the butter over medium heat until deep golden, turning once.
Salmon Rice Bowl|Serves 2|2~salmon fillets;1 cup~sushi rice;1~avocado;2 tbsp~soy sauce;1 tbsp~honey;1 tsp~sesame seeds|Cook the rice and keep it warm.;Brush the salmon with the soy sauce and honey.;Broil for 9 minutes, until it flakes easily.;Pile the rice, salmon and avocado into bowls and finish with the seeds.
Cornbread|Serves 9|1 cup~cornmeal;1 cup~flour;1 tbsp~baking powder;1/4 cup~honey;1 1/3 cups~buttermilk;2~eggs;5 tbsp~melted butter|Butter an iron skillet and heat it in the oven at 400 F.;Stir the cornmeal, flour and baking powder together.;Add the honey, buttermilk, eggs and butter and mix until no dry spots are left.;Bake in the hot skillet for 20 minutes.
"""


def recipes(text):
    for line in text.strip().splitlines():
        name, servings, ingredients, steps = line.split("|")
        yield {"name": name, "servings": servings, "directions": steps.split(";"),
               "ingredients": [dict(zip(("quantity", "name"), i.split("~"))) for i in ingredients.split(";")]}


def font(name, size, bold=False):
    path = subprocess.run(["fc-match", "-f", "%{file}", f"{name}:style={'Bold' if bold else 'Regular'}"],
                          capture_output=True, text=True).stdout
    return ImageFont.truetype(path, size)


def draw_card(recipe, rng):
    family, size = rng.choice(FONTS), rng.randint(27, 34)
    body, title = font(family, size), font(family, size + 22, bold=True)
    card = Image.new("RGB", (1200, 2000), rng.choice(["#fffdf6", "#ffffff", "#f7f0de"]))
    pen, y = ImageDraw.Draw(card), 60

    def write(text, face, gap, indent=0):
        nonlocal y
        line = ""
        for word in text.split():
            if pen.textlength(f"{line} {word}", face) > 1060 - indent:
                pen.text((70 + indent, y), line.strip(), "#222222", face)
                y, line = y + face.size * 1.35, ""
            line += f" {word}"
        pen.text((70 + indent, y), line.strip(), "#222222", face)
        y += face.size * 1.35 + gap

    first, second = rng.choice(HEADINGS)
    bullet, numbers = rng.choice(["", "", "• ", "- "]), rng.random() < .6
    write(recipe["name"], title, 8)
    write(recipe["servings"], body, 26)
    write(first, font(family, size + 4, bold=True), 8)
    for item in recipe["ingredients"]:
        taste = item["quantity"] == "to taste"
        write(bullet + (f"{item['name']}, to taste" if taste else f"{item['quantity']} {item['name']}"), body, 6)
    y += 22
    write(second, font(family, size + 4, bold=True), 8)
    for n, step in enumerate(recipe["directions"], 1):
        write(f"{n}. {step}" if numbers else step, body, 8)
    return card.crop((0, 0, 1200, int(y) + 60))


def photograph(card, rng):
    """Put the card on a table, tilt it, light it badly, and blur it a little."""
    w, h = card.size
    table = Image.new("RGB", (w + 200, h + 200), rng.choice(["#7a5a3c", "#3d4048", "#a08c70"]))
    table.paste(card, (100, 100))
    W, H = table.size
    corner = lambda x, y: (x + rng.uniform(-28, 28), y + rng.uniform(-28, 28))
    quad = [v for p in (corner(0, 0), corner(0, H), corner(W, H), corner(W, 0)) for v in p]
    shot = table.transform((W, H), Image.Transform.QUAD, quad, Image.Resampling.BICUBIC, fillcolor="#555555")
    shot = shot.rotate(rng.uniform(-2.5, 2.5), Image.Resampling.BICUBIC, fillcolor="#555555")
    shade = Image.linear_gradient("L").rotate(rng.choice([0, 90, 180, 270])).resize((W, H))
    low = rng.randint(120, 190)
    shade = shade.point(lambda v: low + v * (255 - low) // 255)
    shot = ImageChops.multiply(shot, Image.merge("RGB", [shade] * 3))
    noise = Image.effect_noise((W, H), rng.uniform(8, 22))
    shot = Image.blend(shot, Image.merge("RGB", [noise] * 3), .08)
    return shot.filter(ImageFilter.GaussianBlur(rng.uniform(.3, 1.3)))


def make(folder, text, looks, seed):
    rng, answers = random.Random(seed), {}
    Path(folder).mkdir(exist_ok=True)
    for recipe in recipes(text):
        for look in range(1, looks + 1):
            name = f"{recipe['name'].lower().replace(' ', '-')}-{look}.jpg"
            photograph(draw_card(recipe, rng), rng).save(f"{folder}/{name}", quality=rng.randint(50, 80))
            answers[name] = recipe
    Path(folder, "answers.json").write_text(json.dumps(answers, indent=1))


if __name__ == "__main__":
    make("practice-cards", PRACTICE, 4, seed=1)   # used while writing the parser
    make("test-cards", FINAL, 5, seed=3)          # used only for the final score
