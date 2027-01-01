package recipes;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;

/** All of the SQL lives here. Every value goes in through a ? so input can never change the query. */
public class RecipeStore {

    /** The short version of a recipe, used in lists. */
    public record Summary(int id, String name, String imageUrl, String servings) {}

    private final String url;

    public RecipeStore(String databaseFile) throws SQLException, IOException {
        this.url = "jdbc:sqlite:" + databaseFile;
        try (InputStream in = RecipeStore.class.getResourceAsStream("/schema.sql");
             Connection db = connect(); Statement st = db.createStatement()) {
            String schema = new String(in.readAllBytes(), StandardCharsets.UTF_8).replaceAll("--.*", "");
            for (String sql : schema.split(";")) {
                if (!sql.isBlank()) st.execute(sql);
            }
        }
    }

    private Connection connect() throws SQLException {
        Connection db = DriverManager.getConnection(url);
        try (Statement st = db.createStatement()) {
            st.execute("PRAGMA foreign_keys = ON");   // off by default in SQLite, on every connection
        }
        return db;
    }

    /** Newest first. A search matches the recipe name or any ingredient in it. */
    public List<Summary> list(String search) throws SQLException {
        String sql = """
                SELECT DISTINCT r.id, r.name, r.image_url, r.servings
                  FROM recipes r
                  LEFT JOIN recipe_ingredients ri ON ri.recipe_id = r.id
                  LEFT JOIN ingredients i         ON i.id = ri.ingredient_id
                 WHERE r.name LIKE ? ESCAPE '\\' OR i.name LIKE ? ESCAPE '\\'
                 ORDER BY r.id DESC
                """;
        // % and _ are wildcards in LIKE. Escape them so searching "100%" means exactly that.
        String safe = (search == null ? "" : search.strip())
                .replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_");
        List<Summary> found = new ArrayList<>();
        try (Connection db = connect(); PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, "%" + safe + "%");
            ps.setString(2, "%" + safe + "%");
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    found.add(new Summary(rs.getInt(1), rs.getString(2), rs.getString(3), rs.getString(4)));
                }
            }
        }
        return found;
    }

    public Optional<Recipe> get(int id) throws SQLException {
        try (Connection db = connect();
             PreparedStatement ps = db.prepareStatement(
                     "SELECT name, image_url, servings FROM recipes WHERE id = ?")) {
            ps.setInt(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) return Optional.empty();
                return Optional.of(new Recipe(id, rs.getString(1), rs.getString(2), rs.getString(3),
                        ingredientsOf(db, id), directionsOf(db, id)));
            }
        }
    }

    /** Saves the recipe and everything in it, or nothing at all if any part fails. */
    public int create(Recipe recipe) throws SQLException {
        try (Connection db = connect()) {
            db.setAutoCommit(false);
            try {
                int id = insert(db, "INSERT INTO recipes (name, image_url, servings) VALUES (?, ?, ?)",
                        recipe.name().strip(), recipe.imageUrl(), recipe.servings());
                saveParts(db, id, recipe);
                db.commit();
                return id;
            } catch (SQLException e) {
                db.rollback();
                throw e;
            }
        }
    }

    /** Replaces everything in a recipe. Returns false if there was no such recipe. */
    public boolean update(int id, Recipe recipe) throws SQLException {
        try (Connection db = connect()) {
            db.setAutoCommit(false);
            try {
                int changed = run(db, "UPDATE recipes SET name = ?, image_url = ?, servings = ? WHERE id = ?",
                        recipe.name().strip(), recipe.imageUrl(), recipe.servings(), id);
                if (changed == 0) return false;            // nothing was changed, so nothing to save
                run(db, "DELETE FROM recipe_ingredients WHERE recipe_id = ?", id);
                run(db, "DELETE FROM directions WHERE recipe_id = ?", id);
                saveParts(db, id, recipe);
                removeUnusedIngredients(db);
                db.commit();
                return true;
            } catch (SQLException e) {
                db.rollback();
                throw e;
            }
        }
    }

    /** Returns false if there was no such recipe. */
    public boolean delete(int id) throws SQLException {
        try (Connection db = connect()) {
            db.setAutoCommit(false);
            try {
                boolean existed = run(db, "DELETE FROM recipes WHERE id = ?", id) > 0;
                removeUnusedIngredients(db);               // CASCADE already removed its links and directions
                db.commit();
                return existed;
            } catch (SQLException e) {
                db.rollback();
                throw e;
            }
        }
    }

    // ---- helpers ----

    private void saveParts(Connection db, int recipeId, Recipe recipe) throws SQLException {
        Set<Integer> used = new HashSet<>();
        int position = 0;
        for (Recipe.Ingredient item : recipe.ingredients()) {
            int ingredientId = ingredientId(db, item.name().strip());
            if (!used.add(ingredientId)) continue;          // same ingredient listed twice
            insert(db, "INSERT INTO recipe_ingredients (recipe_id, ingredient_id, quantity, position) "
                    + "VALUES (?, ?, ?, ?)", recipeId, ingredientId, item.quantity(), position++);
        }
        int step = 1;
        for (String direction : recipe.directions()) {
            insert(db, "INSERT INTO directions (recipe_id, step_number, instruction) VALUES (?, ?, ?)",
                    recipeId, step++, direction.strip());
        }
    }

    /** Reuses the ingredient if the name is already stored, so "Garlic" and "garlic" share one row. */
    private int ingredientId(Connection db, String name) throws SQLException {
        try (PreparedStatement ps = db.prepareStatement("SELECT id FROM ingredients WHERE name = ?")) {
            ps.setString(1, name);
            try (ResultSet rs = ps.executeQuery()) {
                if (rs.next()) return rs.getInt(1);
            }
        }
        return insert(db, "INSERT INTO ingredients (name) VALUES (?)", name);
    }

    private static void removeUnusedIngredients(Connection db) throws SQLException {
        run(db, "DELETE FROM ingredients WHERE id NOT IN (SELECT ingredient_id FROM recipe_ingredients)");
    }

    /** Runs one change and returns how many rows it affected. */
    private static int run(Connection db, String sql, Object... values) throws SQLException {
        try (PreparedStatement ps = db.prepareStatement(sql)) {
            for (int i = 0; i < values.length; i++) ps.setObject(i + 1, values[i]);
            return ps.executeUpdate();
        }
    }

    /** Runs an INSERT and returns the new row's id. */
    private static int insert(Connection db, String sql, Object... values) throws SQLException {
        run(db, sql, values);
        // Some versions of the SQLite driver do not support getGeneratedKeys(), so ask SQLite directly.
        try (Statement st = db.createStatement(); ResultSet rs = st.executeQuery("SELECT last_insert_rowid()")) {
            return rs.getInt(1);
        }
    }

    private List<Recipe.Ingredient> ingredientsOf(Connection db, int id) throws SQLException {
        List<Recipe.Ingredient> items = new ArrayList<>();
        try (PreparedStatement ps = db.prepareStatement("""
                SELECT ri.quantity, i.name
                  FROM recipe_ingredients ri JOIN ingredients i ON i.id = ri.ingredient_id
                 WHERE ri.recipe_id = ? ORDER BY ri.position
                """)) {
            ps.setInt(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) items.add(new Recipe.Ingredient(rs.getString(1), rs.getString(2)));
            }
        }
        return items;
    }

    private List<String> directionsOf(Connection db, int id) throws SQLException {
        List<String> steps = new ArrayList<>();
        try (PreparedStatement ps = db.prepareStatement(
                "SELECT instruction FROM directions WHERE recipe_id = ? ORDER BY step_number")) {
            ps.setInt(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) steps.add(rs.getString(1));
            }
        }
        return steps;
    }
}
