import { useState } from "react";
import { useFavorites } from "../context/FavoritesContext";
import type { FavoriteItem } from "../types";

export function FavoriteButton({
  item,
  compact = false,
}: {
  item: FavoriteItem;
  compact?: boolean;
}) {
  const favorites = useFavorites();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (!favorites?.canSave) return null;
  const saved = favorites.items.some(
    (entry) => entry.kind === item.kind && entry.target_id === item.target_id,
  );
  const label = saved ? "Убрать из избранного" : "В избранное";

  async function toggleFavorite() {
    if (!favorites || busy) return;
    setBusy(true);
    setError("");
    try {
      await favorites.toggle(item, !saved);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Не удалось изменить избранное.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <button
        type="button"
        disabled={busy || favorites.loading || Boolean(favorites.error)}
        aria-pressed={saved}
        aria-label={`${label}: ${item.title}`}
        title={label}
        onClick={() => void toggleFavorite()}
        className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm font-medium text-brand-700 hover:bg-brand-50 disabled:opacity-50"
      >
        <span aria-hidden="true">{saved ? "★" : "☆"}</span>
        {!compact && ` ${label}`}
      </button>
      {error && (
        <p className="mt-1 text-xs text-red-700" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
