import { Link } from "react-router-dom";
import { FavoriteButton } from "../components/FavoriteButton";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { useFavorites } from "../context/FavoritesContext";

const sections = [
  { kind: "service", title: "Услуги", path: "/services" },
  { kind: "provider", title: "Исполнители", path: "/users" },
  { kind: "company", title: "Компании", path: "/companies" },
] as const;

export function FavoritesPage() {
  const favorites = useFavorites();
  if (!favorites || favorites.loading) return <LoadingSpinner />;
  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-bold text-slate-900">Избранное</h1>
      {favorites.error ? (
        <div role="alert">
          <p>{favorites.error}</p>
          <button
            type="button"
            onClick={favorites.reload}
            className="text-brand-700 underline"
          >
            Повторить
          </button>
        </div>
      ) : favorites.items.length === 0 ? (
        <p className="text-slate-600">
          Сохраните услугу или исполнителя, чтобы вернуться к ним позже.{" "}
          <Link className="text-brand-700 underline" to="/services">
            Открыть каталог
          </Link>
        </p>
      ) : (
        sections.map((section) => {
          const items = favorites.items.filter(
            (item) => item.kind === section.kind,
          );
          return (
            items.length > 0 && (
              <section key={section.kind}>
                <h2 className="mb-2 text-lg font-bold">{section.title}</h2>
                <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
                  {items.map((item) => (
                    <li
                      key={item.target_id}
                      className="flex items-center justify-between gap-3 p-4"
                    >
                      <Link
                        to={`${section.path}/${item.target_id}`}
                        className="font-medium text-brand-700 hover:underline"
                      >
                        {item.title}
                      </Link>
                      <FavoriteButton item={item} compact />
                    </li>
                  ))}
                </ul>
              </section>
            )
          );
        })
      )}
    </div>
  );
}
