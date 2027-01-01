import { useState, type FormEvent } from "react";
import { saveRecipe, type Draft, type Ingredient } from "./api";

type Props = { initial: Draft; onStartOver: () => void };

export default function ReviewForm({ initial, onStartOver }: Props) {
  const [draft, setDraft] = useState(initial);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  // React only notices a new object, so each edit copies the draft instead of changing it.
  const update = (changes: Partial<Draft>) => setDraft({ ...draft, ...changes });

  const editIngredient = (at: number, changes: Partial<Ingredient>) =>
    update({ ingredients: draft.ingredients.map((row, i) => (i === at ? { ...row, check: false, ...changes } : row)) });

  const editStep = (at: number, text: string) =>
    update({ directions: draft.directions.map((step, i) => (i === at ? { text, check: false } : step)) });

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      const { url } = await saveRecipe(draft);
      window.location.href = url;
    } catch (problem) {
      setError((problem as Error).message);
      setSaving(false);
    }
  }

  const unsure = [draft.nameCheck, ...draft.ingredients.map((row) => row.check), ...draft.directions.map((step) => step.check)]
    .filter(Boolean).length;

  return (
    <form className="form" onSubmit={save}>
      <p role="status">
        {unsure > 0 && `Start with the ${unsure === 1 ? "highlighted line" : `${unsure} highlighted lines`}. `}
        Compare everything with your card before you save.
      </p>

      <div className="field">
        <label htmlFor="name">Name</label>
        <input id="name" required className={draft.nameCheck ? "check" : ""} value={draft.name}
               onChange={(event) => update({ name: event.target.value, nameCheck: false })} />
      </div>
      <div className="field">
        <label htmlFor="servings">Servings</label>
        <input id="servings" value={draft.servings} onChange={(event) => update({ servings: event.target.value })} />
      </div>

      <fieldset className="field">
        <legend>Ingredients</legend>
        {draft.ingredients.map((row, i) => (
          <div className="scan__row" key={i}>
            <input aria-label={`Quantity ${i + 1}`} className={row.check ? "check" : ""} value={row.quantity}
                   onChange={(event) => editIngredient(i, { quantity: event.target.value })} />
            <input aria-label={`Ingredient ${i + 1}`} className={row.check ? "check" : ""} value={row.name}
                   onChange={(event) => editIngredient(i, { name: event.target.value, suggestion: null })} />
            <button type="button" className="btn btn--quiet" aria-label={`Remove ingredient ${i + 1}`}
                    onClick={() => update({ ingredients: draft.ingredients.filter((_, at) => at !== i) })}>✕</button>
            {row.suggestion && (
              <p className="scan__note">
                Did you mean{" "}
                <button type="button" onClick={() => editIngredient(i, { name: row.suggestion!, suggestion: null })}>
                  {row.suggestion}
                </button>?
              </p>
            )}
          </div>
        ))}
        <button type="button" className="btn btn--quiet"
                onClick={() => update({ ingredients: [...draft.ingredients, { quantity: "", name: "", check: false, suggestion: null }] })}>
          + Add ingredient
        </button>
      </fieldset>

      <fieldset className="field">
        <legend>Directions</legend>
        {draft.directions.map((step, i) => (
          <div className="scan__row scan__row--step" key={i}>
            <textarea aria-label={`Step ${i + 1}`} rows={2} className={step.check ? "check" : ""} value={step.text}
                      onChange={(event) => editStep(i, event.target.value)} />
            <button type="button" className="btn btn--quiet" aria-label={`Remove step ${i + 1}`}
                    onClick={() => update({ directions: draft.directions.filter((_, at) => at !== i) })}>✕</button>
          </div>
        ))}
        <button type="button" className="btn btn--quiet"
                onClick={() => update({ directions: [...draft.directions, { text: "", check: false }] })}>
          + Add step
        </button>
      </fieldset>

      {error && <p className="flash flash--error" role="alert">{error}</p>}
      <div className="form__actions">
        <button className="btn btn--primary" disabled={saving}>Create recipe</button>
        <button type="button" className="btn btn--quiet" onClick={onStartOver}>Scan a different card</button>
      </div>
    </form>
  );
}
