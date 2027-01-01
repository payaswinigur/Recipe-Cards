import { useEffect, useState } from "react";
import { scanPhoto, type Draft } from "./api";
import ReviewForm from "./ReviewForm";

export default function ScanPage() {
  const [photo, setPhoto] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState("");

  // Show the photo without uploading it anywhere. The clean-up frees its memory.
  useEffect(() => {
    if (!photo) return setPreview("");
    const url = URL.createObjectURL(photo);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  async function read(file: File) {
    setPhoto(file);
    setError("");
    try {
      setDraft(await scanPhoto(file));
    } catch (problem) {
      setPhoto(null);
      setError((problem as Error).message);
    }
  }

  function startOver() {
    setPhoto(null);
    setDraft(null);
  }

  return (
    <>
      {error && <p className="flash flash--error" role="alert">{error}</p>}
      {preview && (
        <img className="scan__photo" src={preview} alt="The card you scanned"
             onError={(event) => { event.currentTarget.hidden = true; }} />
      )}
      {draft ? (
        <ReviewForm initial={draft} onStartOver={startOver} />
      ) : photo ? (
        <p role="status">Reading your card…</p>
      ) : (
        <label className="scan__drop">
          <strong>Choose a photo of a recipe card</strong>
          <span className="hint">Printed cards work best. Fill the frame and avoid shadows.</span>
          <input className="visually-hidden" type="file" accept="image/jpeg,image/png,image/heic,.heic"
                 onChange={(event) => { const file = event.target.files?.[0]; if (file) read(file); }} />
        </label>
      )}
    </>
  );
}
