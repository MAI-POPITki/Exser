import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { api } from "../api/endpoints";
import type { FavoriteItem } from "../types";
import { useAuth } from "./AuthContext";

const FavoritesContext = createContext<{
  items: FavoriteItem[];
  canSave: boolean;
  loading: boolean;
  error: string | null;
  reload: () => void;
  toggle: (item: FavoriteItem, saved: boolean) => Promise<void>;
} | null>(null);

export function useFavorites() {
  return useContext(FavoritesContext);
}

function FavoritesForUser({
  children,
  userId,
}: {
  children: ReactNode;
  userId?: number;
}) {
  const [items, setItems] = useState<FavoriteItem[]>([]);
  const [loading, setLoading] = useState(Boolean(userId));
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const pending = useRef(new Set<string>());

  useEffect(() => {
    if (!userId) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    void api
      .getFavorites(controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setItems(result);
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setError("Не удалось загрузить избранное.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [userId, attempt]);

  async function toggle(item: FavoriteItem, saved: boolean) {
    const key = `${item.kind}:${item.target_id}`;
    if (pending.current.has(key)) return;
    pending.current.add(key);
    try {
      await api.setFavorite(item.kind, item.target_id, saved);
      setItems((current) => {
        const others = current.filter(
          (entry) =>
            entry.kind !== item.kind || entry.target_id !== item.target_id,
        );
        return saved ? [item, ...others] : others;
      });
    } finally {
      pending.current.delete(key);
    }
  }

  return (
    <FavoritesContext.Provider
      value={{
        items,
        canSave: Boolean(userId),
        loading,
        error,
        reload: () => setAttempt((n) => n + 1),
        toggle,
      }}
    >
      {children}
    </FavoritesContext.Provider>
  );
}

export function FavoritesProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  return (
    <FavoritesForUser key={user?.id ?? "guest"} userId={user?.id}>
      {children}
    </FavoritesForUser>
  );
}
