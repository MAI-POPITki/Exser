import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/endpoints";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { Pagination } from "../components/Pagination";
import { ServiceCard } from "../components/ServiceCard";
import type { Category, PaginatedResponse, ProviderType, ServiceItem, ServiceSortBy } from "../types";

export function ServicesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [categories, setCategories] = useState<Category[]>([]);
  const [data, setData] = useState<PaginatedResponse<ServiceItem> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const q = searchParams.get("q") || "";
  const categoryId = searchParams.get("category_id") || "";
  const minPrice = searchParams.get("min_price") || "";
  const maxPrice = searchParams.get("max_price") || "";
  const minRating = searchParams.get("min_rating") || "";
  const providerType = (searchParams.get("provider_type") || "") as ProviderType | "";
  const district = searchParams.get("district") || "";
  const isAvailable = searchParams.get("is_available") || "";
  const sortBy = (searchParams.get("sort_by") || "newest") as ServiceSortBy;
  const page = Number(searchParams.get("page") || "1");

  const updateParam = (key: string, value: string) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.set("page", "1");
    setSearchParams(next);
  };

  useEffect(() => {
    void api.getCategories().then(setCategories).catch(() => {});
  }, []);

  const loadServices = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getServices({
        q: q || undefined,
        category_id: categoryId ? Number(categoryId) : undefined,
        min_price: minPrice ? Number(minPrice) : undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        min_rating: minRating ? Number(minRating) : undefined,
        provider_type: providerType || undefined,
        district: district || undefined,
        is_available: isAvailable === "true" ? true : isAvailable === "false" ? false : undefined,
        sort_by: sortBy,
        page,
        page_size: 9,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить каталог услуг");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadServices();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams.toString()]);

  const resetFilters = () => setSearchParams({});

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">Каталог услуг</h1>
        <p className="mt-1 text-sm text-slate-600">
          Ищите исполнителей по тексту, цене, рейтингу, району и формату работы.
        </p>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
        <input
          type="search"
          value={q}
          onChange={(e) => updateParam("q", e.target.value)}
          placeholder="Поиск по названию или описанию"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        />

        <select
          value={categoryId}
          onChange={(e) => updateParam("category_id", e.target.value)}
          aria-label="Категория"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        >
          <option value="">Все категории</option>
          {categories.map((cat) => (
            <option key={cat.id} value={cat.id}>
              {cat.name}
            </option>
          ))}
        </select>

        <input
          type="text"
          value={district}
          onChange={(e) => updateParam("district", e.target.value)}
          placeholder="Район (напр. Центральный)"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        />

        <select
          value={providerType}
          onChange={(e) => updateParam("provider_type", e.target.value)}
          aria-label="Тип исполнителя"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        >
          <option value="">Все исполнители</option>
          <option value="user">Частные специалисты</option>
          <option value="company">Компании</option>
        </select>

        <input
          type="number"
          min={0}
          value={minPrice}
          onChange={(e) => updateParam("min_price", e.target.value)}
          placeholder="Цена от (₽)"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        />

        <input
          type="number"
          min={0}
          value={maxPrice}
          onChange={(e) => updateParam("max_price", e.target.value)}
          placeholder="Цена до (₽)"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        />

        <select
          value={minRating}
          onChange={(e) => updateParam("min_rating", e.target.value)}
          aria-label="Минимальный рейтинг"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        >
          <option value="">Любой рейтинг</option>
          <option value="4.0">Рейтинг от 4.0</option>
          <option value="4.5">Рейтинг от 4.5</option>
          <option value="4.8">Рейтинг от 4.8</option>
        </select>

        <select
          value={sortBy}
          onChange={(e) => updateParam("sort_by", e.target.value)}
          aria-label="Сортировка"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        >
          <option value="newest">Сначала новые</option>
          <option value="rating_desc">Сначала с высоким рейтингом</option>
          <option value="price_asc">Сначала дешевле</option>
          <option value="price_desc">Сначала дороже</option>
        </select>

        <div className="flex items-center justify-between sm:col-span-2 lg:col-span-4">
          <label className="inline-flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={isAvailable === "true"}
              onChange={(e) => updateParam("is_available", e.target.checked ? "true" : "")}
              className="h-4 w-4 rounded border-slate-300 text-brand-600"
            />
            Только доступные сейчас
          </label>
          <button
            type="button"
            onClick={resetFilters}
            className="text-sm font-medium text-slate-600 hover:text-brand-600"
          >
            Сбросить фильтры
          </button>
        </div>
      </div>

      {loading && <LoadingSpinner />}
      {error && <ErrorState message={error} onRetry={loadServices} />}

      {!loading && !error && data && (
        <>
          {data.items.length === 0 ? (
            <EmptyState
              title="Услуги не найдены"
              description="Попробуйте изменить параметры поиска или сбросить фильтры."
              action={
                <button
                  type="button"
                  onClick={resetFilters}
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
                >
                  Сбросить фильтры
                </button>
              }
            />
          ) : (
            <>
              <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
                {data.items.map((svc) => (
                  <ServiceCard key={svc.id} service={svc} />
                ))}
              </div>
              <Pagination
                page={data.page}
                pages={data.pages}
                total={data.total}
                onPageChange={(nextPage) => updateParam("page", String(nextPage))}
              />
            </>
          )}
        </>
      )}
    </div>
  );
}
