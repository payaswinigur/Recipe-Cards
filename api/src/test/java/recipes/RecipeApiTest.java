package recipes;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Starts the real API on a spare port with an empty database, then sends it real requests. */
class RecipeApiTest {

    private static final String CARBONARA = """
            {"name":"Carbonara","servings":"4",
             "ingredients":[{"quantity":"200g","name":"Spaghetti"},{"quantity":"2 cloves","name":"Garlic"}],
             "directions":["Boil the pasta.","Mix and serve."]}""";
    private static final String GARLIC_BREAD = """
            {"name":"Garlic Bread",
             "ingredients":[{"quantity":"1","name":"Bread"},{"quantity":"4 cloves","name":"garlic"}],
             "directions":["Toast it."]}""";

    @TempDir Path folder;
    private RecipeApi api;
    private final HttpClient client = HttpClient.newHttpClient();

    @BeforeEach void startApi() throws Exception {
        api = new RecipeApi(new RecipeStore(folder.resolve("test.db").toString()), 0);
        api.start();
    }

    @AfterEach void stopApi() { api.stop(); }

    private HttpResponse<String> call(String method, String path, String body) throws Exception {
        return client.send(HttpRequest.newBuilder(URI.create("http://localhost:" + api.port() + path))
                .method(method, HttpRequest.BodyPublishers.ofString(body)).build(),
                HttpResponse.BodyHandlers.ofString());
    }

    @Test void createsAndShowsARecipe() throws Exception {
        HttpResponse<String> created = call("POST", "/recipes", CARBONARA);
        assertEquals(201, created.statusCode());
        assertEquals("/recipes/1", created.headers().firstValue("Location").orElse(""));
        String shown = call("GET", "/recipes/1", "").body();
        assertTrue(shown.contains("\"quantity\":\"200g\",\"name\":\"Spaghetti\""));
        assertTrue(shown.indexOf("Boil the pasta.") < shown.indexOf("Mix and serve."));
    }

    @Test void searchFindsRecipesByNameOrIngredient() throws Exception {
        call("POST", "/recipes", CARBONARA);
        call("POST", "/recipes", GARLIC_BREAD);
        String byIngredient = call("GET", "/recipes?q=garlic", "").body();
        assertTrue(byIngredient.contains("Carbonara") && byIngredient.contains("Garlic Bread"));
        assertFalse(call("GET", "/recipes?q=spaghetti", "").body().contains("Garlic Bread"));
    }

    @Test void percentSignIsNotAWildcard() throws Exception {
        call("POST", "/recipes", CARBONARA);
        assertEquals("[]", call("GET", "/recipes?q=100%25", "").body());
    }

    @Test void searchTextCannotChangeTheQuery() throws Exception {
        call("POST", "/recipes", CARBONARA);
        assertEquals("[]", call("GET", "/recipes?q=%27%20OR%201%3D1%20--", "").body());
    }

    @Test void deleteRemovesARecipeButKeepsSharedIngredients() throws Exception {
        call("POST", "/recipes", CARBONARA);
        call("POST", "/recipes", GARLIC_BREAD);
        assertEquals(204, call("DELETE", "/recipes/1", "").statusCode());
        assertEquals(404, call("GET", "/recipes/1", "").statusCode());
        assertTrue(call("GET", "/recipes/2", "").body().contains("4 cloves"));
    }

    @Test void badRequestsGetClearErrors() throws Exception {
        HttpResponse<String> noName = call("POST", "/recipes", "{\"ingredients\":[]}");
        assertEquals(400, noName.statusCode());
        assertTrue(noName.body().contains("needs a name"));
        assertEquals(400, call("POST", "/recipes", "not json").statusCode());
        assertEquals(400, call("POST", "/recipes", "").statusCode());
        assertEquals(400, call("GET", "/recipes/abc", "").statusCode());
        assertEquals(404, call("DELETE", "/recipes/99", "").statusCode());
        assertEquals(404, call("GET", "/nothing", "").statusCode());
        assertEquals(405, call("PATCH", "/recipes/1", "").statusCode());
    }

    @Test void updatesARecipe() throws Exception {
        call("POST", "/recipes", CARBONARA);
        assertEquals(200, call("PUT", "/recipes/1", GARLIC_BREAD).statusCode());
        String shown = call("GET", "/recipes/1", "").body();
        assertTrue(shown.contains("Garlic Bread"));
        assertFalse(shown.contains("Spaghetti"));
        assertEquals(404, call("PUT", "/recipes/99", GARLIC_BREAD).statusCode());
        assertEquals(400, call("PUT", "/recipes/1", "{}").statusCode());
    }
}
