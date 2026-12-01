"use client";

import { useEffect, useRef, useState } from "react";

import { inputClass } from "./FormField";

export function MultiSelect({
  options,
  value,
  onChange,
  placeholder = "Sélectionner…",
  addLabel = "Ajouter…",
  labels,
}: {
  options: string[];
  value: string[];
  onChange: (value: string[]) => void;
  placeholder?: string;
  addLabel?: string;
  labels?: Record<string, string>;
}) {
  const [open, setOpen] = useState(false);
  const [custom, setCustom] = useState("");
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const allOptions = Array.from(new Set([...options, ...value]));

  function toggle(option: string) {
    onChange(value.includes(option) ? value.filter((item) => item !== option) : [...value, option]);
  }

  function addCustom() {
    const item = custom.trim();
    if (!item) return;
    if (!value.includes(item)) onChange([...value, item]);
    setCustom("");
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
        className={`${inputClass} flex min-h-[42px] flex-wrap items-center gap-1.5 text-left`}
      >
        {value.length ? (
          value.map((item) => (
            <span
              key={item}
              className="inline-flex items-center gap-1 rounded-full border border-brand-100 bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-700"
            >
              {labels?.[item] ?? item}
              <span
                role="button"
                tabIndex={0}
                aria-label={`Retirer ${item}`}
                onClick={(event) => {
                  event.stopPropagation();
                  toggle(item);
                }}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    event.stopPropagation();
                    toggle(item);
                  }
                }}
                className="cursor-pointer text-brand-500 hover:text-brand-700"
              >
                ×
              </span>
            </span>
          ))
        ) : (
          <span className="text-slate-400">{placeholder}</span>
        )}
        <span className="ml-auto text-slate-400">▾</span>
      </button>

      {open ? (
        <div className="absolute z-30 mt-1 max-h-64 w-full overflow-auto rounded-lg border border-slate-200 bg-white p-2 shadow-lg">
          <div className="mb-2 flex gap-2">
            <input
              value={custom}
              onChange={(event) => setCustom(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  addCustom();
                }
              }}
              placeholder={addLabel}
              className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs outline-none focus:border-brand-500"
            />
            <button
              type="button"
              onClick={addCustom}
              className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 text-xs font-semibold text-slate-600 hover:bg-slate-100"
            >
              +
            </button>
          </div>
          {allOptions.map((option) => (
            <label
              key={option}
              className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-xs text-slate-700 hover:bg-slate-50"
            >
              <input
                type="checkbox"
                checked={value.includes(option)}
                onChange={() => toggle(option)}
              />
              {labels?.[option] ?? option}
            </label>
          ))}
        </div>
      ) : null}
    </div>
  );
}