// Talks to the Flask routes. The types match what scan.py sends back.

export type Ingredient = { quantity: string; name: string; check: boolean; suggestion: string | null };
export type Step = { text: string; check: boolean };
export type Draft = {
  name: string;
  nameCheck: boolean;
  servings: string;
  ingredients: Ingredient[];
  directions: Step[];
};

async function post<T>(path: string, options: RequestInit): Promise<T> {
  const response = await fetch(path, { method: "POST", ...options });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error ?? "Something went wrong. Try again.");
  return data;
}

export function scanPhoto(photo: File) {
  const body = new FormData();
  body.append("photo", photo);
  return post<Draft>("/api/scan", { body });
}

export function saveRecipe(draft: Draft) {
  return post<{ url: string }>("/api/recipes", {
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...draft, directions: draft.directions.map((step) => step.text) }),
  });
}
