import { lazy, Suspense, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { apiRequest } from "../api/client";
import { api } from "../api/endpoints";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { Pagination } from "../components/Pagination";
import { ServiceCard } from "../components/ServiceCard";
import type { MapPoint } from "../components/ServiceMap";
import type { Category, PaginatedResponse, ProviderType, ServiceItem, ServiceSortBy } from "../types";

const ServiceMap = lazy(() => import("../components/ServiceMap"));

export function ServicesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const [showMap, setShowMap] = useState(false);
  const [near, setNear] = useState<MapPoint | null>(null);
  const [radius, setRadius] = useState(5);
  const [retry, setRetry] = useState(0);
  const [offers,setOffers]=useState<Record<number,number>>({});
  useEffect(()=>{
    const c=new AbortController();
    void apiRequest<{slot:{service_id:number;price:number}}[]>("/availability/offers",{signal:c.signal})
      .then(items=>{const prices:Record<number,number>={};for(const {slot} of items) prices[slot.service_id]=Math.min(prices[slot.service_id]??Infinity,slot.price);setOffers(prices)})
      .catch(()=>{});
    return ()=>c.abort();
  },[]);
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

  const loadServices = async (signal: AbortSignal) => {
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
        near_lat: near?.lat,
        near_lon: near?.lon,
        radius_km: near ? radius : undefined,
        page,
        page_size: 9,
      }, signal);
      if (!signal.aborted) setData(res);
    } catch (err) {
      if (!signal.aborted) setError(err instanceof Error ? err.message : "Не удалось загрузить каталог услуг");
    } finally {
      if (!signal.aborted) setLoading(false);
    }
  };

  useEffect(() => {
    const controller = new AbortController();
    const timer=setTimeout(()=>void loadServices(controller.signal), q ? 300:0);
    return () => {clearTimeout(timer);controller.abort()};
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams.toString(), near, radius, retry]);

  const resetFilters = () => {
    setNear(null);
    setRadius(5);
    setSearchParams({});
  };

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
          placeholder="Опишите проблему, например «течёт кран»"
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
          <option value="newest">{q && !near ? "По совпадению" : near ? "Сначала ближайшие" : "Сначала новые"}</option>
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

      <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <button type="button" aria-expanded={showMap} onClick={() => setShowMap((open) => !open)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-brand-700 hover:bg-brand-50">
            {showMap ? "Скрыть карту" : "На карте · поиск рядом"}
          </button>
          {near && <span className="text-sm text-slate-600">Поиск в радиусе {radius} км от точки</span>}
          {near && <button type="button" className="text-sm text-brand-700" onClick={() => { setNear(null); updateParam("page", "1"); }}>Убрать фильтр по расстоянию</button>}
        </div>
        {showMap && <>
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm text-slate-600">Нажмите на карту, чтобы выбрать точку поиска. Синие метки показывают услуги с известным местоположением на этой странице.</p>
            <label className="text-sm text-slate-700">Радиус поиска
              <select value={radius} className="ml-2 rounded-lg border border-slate-300 px-2 py-1.5"
                onChange={(event) => {
                  setRadius(Number(event.target.value));
                  if (near) updateParam("page", "1");
                }}>
                {[2, 5, 10, 20, 50].map((km) => <option key={km} value={km}>{km} км</option>)}
              </select>
            </label>
          </div>
          <Suspense fallback={<LoadingSpinner label="Загружаем карту…" />}>
            <ServiceMap point={near} radius={radius} services={data?.items}
              onPick={(point) => { setNear(point); updateParam("page", "1"); }}
              onOpenService={(id) => navigate(`/services/${id}`)} />
          </Suspense>
        </>}
      </section>

      {loading && <LoadingSpinner />}
      {error && <ErrorState message={error} onRetry={() => setRetry((value) => value + 1)} />}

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
                  <ServiceCard key={svc.id} service={svc} offer={offers[svc.id]} />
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
