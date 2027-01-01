package recipes;

import java.util.List;

/** One recipe, in the same shape as the JSON the API sends and receives. */
public record Recipe(Integer id, String name, String imageUrl, String servings,
                     List<Ingredient> ingredients, List<String> directions) {

    public record Ingredient(String quantity, String name) {}

    /** Returns what is wrong with this recipe, or null if it can be saved. */
    public String problem() {
        if (isBlank(name)) return "A recipe needs a name.";
        if (ingredients == null || ingredients.isEmpty()) return "A recipe needs at least one ingredient.";
        for (Ingredient i : ingredients) {
            if (i == null || isBlank(i.name())) return "Every ingredient needs a name.";
        }
        if (directions == null || directions.isEmpty()) return "A recipe needs at least one direction.";
        for (String d : directions) {
            if (isBlank(d)) return "Directions cannot be blank.";
        }
        return null;
    }

    private static boolean isBlank(String s) {
        return s == null || s.isBlank();
    }
}
