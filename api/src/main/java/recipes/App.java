package recipes;

/** Starts the API at http://localhost:8080/recipes */
public class App {
    public static void main(String[] args) throws Exception {
        RecipeApi api = new RecipeApi(new RecipeStore("recipes.db"), 8080);
        api.start();
        System.out.println("Running at http://localhost:" + api.port() + "/recipes  (Ctrl+C to stop)");
    }
}
