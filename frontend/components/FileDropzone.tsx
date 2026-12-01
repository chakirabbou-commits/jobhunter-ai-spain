"use client";

import { useRef, useState } from "react";

export function FileDropzone({
  onFile,
  accept = ".pdf,.docx",
  disabled = false,
}: {
  onFile: (file: File) => void;
  accept?: string;
  disabled?: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [name, setName] = useState<string | null>(null);

  function pick(file: File | undefined) {
    if (!file) return;
    setName(file.name);
    onFile(file);
  }

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        if (!disabled) pick(event.dataTransfer.files?.[0]);
      }}
      className={`rounded-xl border-2 border-dashed p-8 text-center transition ${
        dragging ? "border-brand-500 bg-brand-50" : "border-slate-300 bg-white"
      } ${disabled ? "opacity-60" : ""}`}
    >
      <p className="text-sm font-medium text-ink">Glissez votre CV ici</p>
      <p className="mt-1 text-xs text-slate-500">PDF ou DOCX, 10 Mo maximum</p>
      <button
        type="button"
        disabled={disabled}
        onClick={() => inputRef.current?.click()}
        className="mt-4 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
      >
        Choisir un fichier
      </button>
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(event) => pick(event.target.files?.[0])}
      />
      {name ? <p className="mt-3 text-xs text-slate-600">Sélectionné : {name}</p> : null}
    </div>
  );
}