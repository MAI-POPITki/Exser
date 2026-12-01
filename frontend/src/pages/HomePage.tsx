import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/endpoints";
import { ErrorState } from "../components/ErrorState";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { ServiceCard } from "../components/ServiceCard";
import type { Category, ServiceItem } from "../types";

export function HomePage() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [categories, setCategories] = useState<Category[]>([]);
  const [popularServices, setPopularServices] = useState<ServiceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHome = async () => {
    setLoading(true);
    setError(null);
    try {
      const [cats, svcs] = await Promise.all([
        api.getCategories(),
        api.getServices({ sort_by: "rating_desc", is_available: true, page_size: 6 }),
      ]);
      setCategories(cats);
      setPopularServices(svcs.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить данные");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadHome();
  }, []);

  const handleSearch = (e: FormEvent) => {
    e.preventDefault();
    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim());
    navigate(`/services${params.toString() ? `?${params.toString()}` : ""}`);
  };

  return (
    <div className="space-y-12">
      {/* Hero section */}
      <section className="rounded-3xl bg-gradient-to-br from-brand-600 to-brand-700 px-6 py-12 text-white shadow-lg sm:px-10">
        <div className="max-w-3xl">
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
            Проверенные бытовые услуги рядом с вашим домом
          </h1>
          <p className="mt-3 text-base text-brand-100 sm:text-lg">
            Найдите частного мастера или сервисную компанию по району и рейтингу — либо опубликуйте
            задание и выберите лучший отклик.
          </p>

          <form onSubmit={handleSearch} className="mt-6 flex flex-col gap-3 sm:flex-row">
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Например: уборка квартиры, замена смесителя, выгул собаки..."
              className="flex-1 rounded-xl border-0 px-4 py-3.5 text-base text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-white"
            />
            <button
              type="submit"
              className="rounded-xl bg-slate-900 px-6 py-3.5 text-base font-semibold text-white transition hover:bg-slate-800"
            >
              Найти услугу
            </button>
          </form>

          <div className="mt-5 flex flex-wrap items-center gap-3 text-sm">
            <Link
              to="/tasks/new"
              className="rounded-lg bg-white/15 px-4 py-2 font-medium text-white backdrop-blur transition hover:bg-white/25"
            >
              + Опубликовать задание (с ИИ-помощником)
            </Link>
            <Link
              to="/tasks"
              className="rounded-lg px-3 py-2 font-medium text-brand-100 hover:text-white"
            >
              Смотреть открытые задания →
            </Link>
          </div>
        </div>
      </section>

      {loading && <LoadingSpinner />}
      {error && <ErrorState message={error} onRetry={loadHome} />}

      {!loading && !error && (
        <>
          {/* Categories */}
          <section>
            <div className="flex items-center justify-between">
              <h2 className="text-2xl font-bold text-slate-900">Категории услуг</h2>
              <Link to="/services" className="text-sm font-medium text-brand-600 hover:underline">
                Все услуги →
              </Link>
            </div>
            <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {categories.map((cat) => (
                <Link
                  key={cat.id}
                  to={`/services?category_id=${cat.id}`}
                  className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-brand-500 hover:shadow-md"
                >
                  <h3 className="text-base font-semibold text-slate-900">{cat.name}</h3>
                  {cat.description && (
                    <p className="mt-1.5 line-clamp-2 text-sm text-slate-600">{cat.description}</p>
                  )}
                </Link>
              ))}
            </div>
          </section>

          {/* Popular services */}
          <section>
            <div className="flex items-center justify-between">
              <h2 className="text-2xl font-bold text-slate-900">Популярные услуги</h2>
              <Link to="/services" className="text-sm font-medium text-brand-600 hover:underline">
                Открыть каталог →
              </Link>
            </div>
            <div className="mt-5 grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
              {popularServices.map((svc) => (
                <ServiceCard key={svc.id} service={svc} />
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
