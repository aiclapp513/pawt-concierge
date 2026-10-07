"use client";

import { useEffect, useRef, useState } from "react";

import { apiFetch, type AddressSuggestion } from "@/lib/api";

/**
 * An address box that suggests matching addresses below it as the person types.
 * Picking one hands back the address split into street, city, state and ZIP.
 */
export default function AddressSuggest({
  id,
  kind,
  token,
  value,
  onChange,
  onPick,
  className,
  placeholder,
  autoComplete,
  maxLength,
  required,
}: {
  id: string;
  /** Homes can be anywhere; places are only suggested near PAWT. */
  kind: "home" | "place";
  token: string | null;
  value: string;
  onChange: (value: string) => void;
  onPick: (suggestion: AddressSuggestion) => void;
  className?: string;
  placeholder?: string;
  autoComplete?: string;
  maxLength?: number;
  required?: boolean;
}) {
  const [items, setItems] = useState<AddressSuggestion[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  // Only search after the person types, not when a saved address loads or one is picked.
  const typed = useRef(false);
  // One session per address typed, so Google bills it as a single lookup.
  const session = useRef<string>("");

  useEffect(() => {
    if (!token || !typed.current || value.trim().length < 3) {
      setItems([]);
      return;
    }
    let stale = false;
    // Wait for a pause in typing, so each keystroke doesn't ask the map.
    const timer = setTimeout(() => {
      if (!session.current) session.current = crypto.randomUUID();
      const q = encodeURIComponent(value.trim());
      const path = `/addresses/suggest?q=${q}&kind=${kind}&session_token=${session.current}`;
      apiFetch<AddressSuggestion[]>(path, token)
        .then((list) => {
          if (stale) return;
          setItems(list);
          setActive(-1);
          setOpen(true);
        })
        .catch(() => {}); // No suggestions; typing the address still works.
    }, 300);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [value, kind, token]);

  async function pick(item: AddressSuggestion) {
    typed.current = false;
    setOpen(false);
    setItems([]);
    const sessionToken = session.current;
    session.current = "";
    if (!item.place_id) {
      onPick(item);
      return;
    }
    // Google suggestions carry only an id: fetch the street, city, state and ZIP.
    try {
      const id = encodeURIComponent(item.place_id);
      const full = await apiFetch<AddressSuggestion>(
        `/addresses/details?place_id=${id}&session_token=${sessionToken}`,
        token!,
      );
      onPick({ ...full, name: item.name });
    } catch {
      onChange(item.address); // Keep what they chose so they can finish typing it.
    }
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    const showing = open && items.length > 0;
    if (e.key === "ArrowDown" && showing) {
      e.preventDefault();
      setActive((active + 1) % items.length);
    } else if (e.key === "ArrowUp" && showing) {
      e.preventDefault();
      setActive((active - 1 + items.length) % items.length);
    } else if (e.key === "Enter" && showing && active >= 0) {
      e.preventDefault(); // Pick the address instead of submitting the form.
      pick(items[active]);
    } else if (e.key === "Escape" && showing) {
      e.preventDefault();
      setOpen(false);
    }
  }

  const listId = `${id}-suggestions`;
  const showing = open && items.length > 0;

  return (
    <div className="relative">
      <input
        id={id}
        role="combobox"
        aria-expanded={showing}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showing && active >= 0 ? `${listId}-${active}` : undefined}
        required={required}
        maxLength={maxLength}
        autoComplete={autoComplete}
        placeholder={placeholder}
        value={value}
        onChange={(e) => {
          typed.current = true;
          onChange(e.target.value);
        }}
        onKeyDown={onKeyDown}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        className={className}
      />
      {showing && (
        <div className="absolute inset-x-0 top-full z-20 mt-1 overflow-hidden rounded-xl bg-surface shadow-lg ring-1 ring-line">
          <ul id={listId} role="listbox" aria-label="Suggested addresses">
            {items.map((item, i) => (
              <li
                key={`${item.name}-${item.address}`}
                id={`${listId}-${i}`}
                role="option"
                aria-selected={i === active}
                // mousedown, not click, so the box doesn't lose focus and close first.
                onMouseDown={(e) => {
                  e.preventDefault();
                  pick(item);
                }}
                onMouseEnter={() => setActive(i)}
                className={`flex cursor-pointer flex-col px-4 py-2.5 ${
                  i === active ? "bg-teal-tint" : ""
                }`}
              >
                {item.name && <span className="font-semibold">{item.name}</span>}
                <span className={item.name ? "text-sm text-ink-soft" : ""}>{item.address}</span>
              </li>
            ))}
          </ul>
          <p className="border-t border-line px-4 py-1.5 text-xs text-muted">
            {items.some((i) => i.place_id) ? "Powered by Google" : "Suggestions from OpenStreetMap"}
          </p>
        </div>
      )}
    </div>
  );
}
