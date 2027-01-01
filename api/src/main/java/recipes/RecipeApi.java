package recipes;

import com.google.gson.Gson;
import com.google.gson.JsonParseException;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.sql.SQLException;
import java.util.Map;
import java.util.Optional;

/**
 * Turns web requests into calls on RecipeStore.
 *
 *   GET    /recipes           list all, or search with ?q=garlic
 *   POST   /recipes           add one
 *   GET    /recipes/{id}      show one
 *   PUT    /recipes/{id}      replace one
 *   DELETE /recipes/{id}      remove one
 */
public class RecipeApi {

    private static final int MAX_BODY_BYTES = 1_000_000;

    private final RecipeStore store;
    private final HttpServer server;
    private final Gson gson = new Gson();

    /** Port 0 picks any free port, which the tests use. */
    public RecipeApi(RecipeStore store, int port) throws IOException {
        this.store = store;
        this.server = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), port), 0);
        server.createContext("/", this::handle);
    }

    public void start() { server.start(); }

    public void stop() { server.stop(0); }

    public int port() { return server.getAddress().getPort(); }

    private void handle(HttpExchange request) throws IOException {
        try (request) {
            try {
                route(request);
            } catch (JsonParseException | IllegalArgumentException e) {
                error(request, 400, "The request was not valid.");
            } catch (SQLException e) {
                e.printStackTrace();                       // details stay in our log, not in the reply
                error(request, 500, "Something went wrong.");
            }
        }
    }

    private void route(HttpExchange request) throws IOException, SQLException {
        String method = request.getRequestMethod();
        String[] path = request.getRequestURI().getPath().split("/");   // "/recipes/3" -> "", "recipes", "3"

        if (path.length < 2 || path.length > 3 || !path[1].equals("recipes")) {
            error(request, 404, "Not found.");
        } else if (path.length == 2) {
            switch (method) {
                case "GET" -> send(request, 200, store.list(searchTerm(request)));
                case "POST" -> create(request);
                default -> notAllowed(request, "GET, POST");
            }
        } else {
            int id = Integer.parseInt(path[2]);            // not a number -> IllegalArgumentException -> 400
            switch (method) {
                case "GET" -> show(request, id);
                case "PUT" -> update(request, id);
                case "DELETE" -> remove(request, id);
                default -> notAllowed(request, "GET, PUT, DELETE");
            }
        }
    }

    private void create(HttpExchange request) throws IOException, SQLException {
        Recipe recipe = readRecipe(request);
        if (recipe == null) return;
        int id = store.create(recipe);
        request.getResponseHeaders().set("Location", "/recipes/" + id);
        send(request, 201, store.get(id).orElseThrow());
    }

    private void update(HttpExchange request, int id) throws IOException, SQLException {
        Recipe recipe = readRecipe(request);
        if (recipe == null) return;
        store.update(id, recipe);
        show(request, id);                                 // sends the saved recipe, or 404 if there is none
    }

    /** Reads and checks the recipe in a request. If it is not valid, sends the error and returns null. */
    private Recipe readRecipe(HttpExchange request) throws IOException {
        byte[] body = request.getRequestBody().readNBytes(MAX_BODY_BYTES + 1);
        if (body.length > MAX_BODY_BYTES) {
            error(request, 413, "That recipe is too large.");
            return null;
        }
        Recipe recipe = gson.fromJson(new String(body, StandardCharsets.UTF_8), Recipe.class);
        String problem = recipe == null ? "Send a recipe as JSON." : recipe.problem();
        if (problem != null) {
            error(request, 400, problem);
            return null;
        }
        return recipe;
    }

    private void show(HttpExchange request, int id) throws IOException, SQLException {
        Optional<Recipe> recipe = store.get(id);
        if (recipe.isPresent()) send(request, 200, recipe.get());
        else error(request, 404, "No recipe with id " + id + ".");
    }

    private void remove(HttpExchange request, int id) throws IOException, SQLException {
        if (store.delete(id)) request.sendResponseHeaders(204, -1);     // 204 = done, nothing to send back
        else error(request, 404, "No recipe with id " + id + ".");
    }

    // ---- helpers ----

    private static String searchTerm(HttpExchange request) {
        String query = request.getRequestURI().getRawQuery();
        if (query == null) return null;
        for (String part : query.split("&")) {
            if (part.startsWith("q=")) return URLDecoder.decode(part.substring(2), StandardCharsets.UTF_8);
        }
        return null;
    }

    private void notAllowed(HttpExchange request, String allowed) throws IOException {
        request.getResponseHeaders().set("Allow", allowed);
        error(request, 405, "That method is not supported here.");
    }

    private void error(HttpExchange request, int status, String message) throws IOException {
        send(request, status, Map.of("error", message));
    }

    private void send(HttpExchange request, int status, Object body) throws IOException {
        byte[] json = gson.toJson(body).getBytes(StandardCharsets.UTF_8);
        request.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        request.sendResponseHeaders(status, json.length);
        request.getResponseBody().write(json);
    }
}
