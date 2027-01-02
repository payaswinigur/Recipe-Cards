# Recipe API

A Java REST API for my Digital Recipe Cards app. It uses the same four-table SQLite design as the Flask version, but sends and receives JSON, so any app could use it.

| Request | What it does |
|---|---|
| `GET /recipes` | List all recipes, newest first |
| `GET /recipes?q=garlic` | Search by recipe name or ingredient |
| `GET /recipes/{id}` | Show one recipe |
| `POST /recipes` | Add a recipe |
| `PUT /recipes/{id}` | Replace a recipe |
| `DELETE /recipes/{id}` | Remove a recipe |

## Run it

Needs Java 17 or newer, and Maven.

```
mvn compile exec:java      # starts http://localhost:8080/recipes
mvn test                   # runs the tests
```

To try it in Postman, import `postman_collection.json` and send the requests in order.

## How it is organized

| File | Job |
|---|---|
| `RecipeApi.java` | Reads web requests and picks the reply |
| `RecipeStore.java` | All of the SQL |
| `Recipe.java` | The shape of a recipe, and the rules for a valid one |
| `schema.sql` | The four tables |

## Limits

It only accepts requests from your own computer, and there are no user accounts.
