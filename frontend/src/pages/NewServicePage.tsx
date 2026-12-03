import { lazy, Suspense, useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { approximatePoint } from "../components/ServiceLocationEditor";
import type { MapPoint } from "../components/ServiceMap";
import { api } from "../api/endpoints";
import { useAuth } from "../context/AuthContext";
import type { Category, Company } from "../types";

const ServiceMap = lazy(() => import("../components/ServiceMap"));

export function NewServicePage() {
  const navigate = useNavigate();
  const { user } = useAuth();

  const [categories, setCategories] = useState<Category[]>([]);
  const [myCompanies, setMyCompanies] = useState<Company[]>([]);

  const [ownerMode, setOwnerMode] = useState<"user" | "company">("user");
  const [companyId, setCompanyId] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priceMin, setPriceMin] = useState("");
  const [priceMax, setPriceMax] = useState("");
  const [durationMinutes, setDurationMinutes] = useState("");
  const [district, setDistrict] = useState(user?.profile.district || "");
  const [point, setPoint] = useState<MapPoint | null>(null);
  const [showMap, setShowMap] = useState(false);
  const [isAvailable, setIsAvailable] = useState(true);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void api.getCategories().then((cats) => {
      setCategories(cats);
      if (cats.length > 0) setCategoryId(String(cats[0].id));
    });
    if (user) {
      void api.getCompanies({ owner_id: user.id, page_size: 50 }).then((res) => {
        setMyCompanies(res.items);
        if (res.items.length > 0) setCompanyId(String(res.items[0].id));
      });
    }
  }, [user]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await api.createService({
        category_id: Number(categoryId),
        company_id: ownerMode === "company" && companyId ? Number(companyId) : null,
        title,
        description,
        price_min: Number(priceMin),
        price_max: priceMax ? Number(priceMax) : null,
        duration_minutes: durationMinutes ? Number(durationMinutes) : null,
        district: district.trim() || null,
        latitude: point?.lat ?? null,
        longitude: point?.lon ?? null,
        is_available: isAvailable,
      });
      navigate(`/services/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось создать услугу");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">Разместить услугу</h1>
        <p className="mt-1 text-sm text-slate-600">
          Опубликуйте карточку услуги от своего имени или от лица вашей компании.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <div>
          <span className="block text-sm font-medium text-slate-700">От чьего имени</span>
          <div className="mt-2 flex flex-wrap gap-3">
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-300 px-4 py-2 text-sm">
              <input
                type="radio"
                name="ownerMode"
                checked={ownerMode === "user"}
                onChange={() => setOwnerMode("user")}
              />
              От своего имени
            </label>
            <label
              className={`inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-300 px-4 py-2 text-sm ${
                myCompanies.length === 0 ? "opacity-50" : ""
              }`}
            >
              <input
                type="radio"
                name="ownerMode"
                disabled={myCompanies.length === 0}
                checked={ownerMode === "company"}
                onChange={() => setOwnerMode("company")}
              />
              От моей компании
            </label>
          </div>
          {myCompanies.length === 0 && (
            <p className="mt-1 text-xs text-slate-500">
              Чтобы публиковать услуги от компании, сначала создайте её в Личном кабинете.
            </p>
          )}
        </div>

        {ownerMode === "company" && myCompanies.length > 0 && (
          <div>
            <label className="block text-sm font-medium text-slate-700">Выберите компанию</label>
            <select
              value={companyId}
              onChange={(e) => setCompanyId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
            >
              {myCompanies.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
        )}

        <div>
          <label className="block text-sm font-medium text-slate-700">Категория</label>
          <select
            required
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
          >
            {categories.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">Название услуги</label>
          <input
            type="text"
            required
            minLength={3}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Например: Поддерживающая уборка квартиры"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">Описание услуги</label>
          <textarea
            required
            minLength={10}
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Что входит в услугу, какие инструменты и материалы используются..."
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-sm font-medium text-slate-700">Мин. цена (₽)</label>
            <input
              type="number"
              required
              min={0}
              value={priceMin}
              onChange={(e) => setPriceMin(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Макс. цена (₽)</label>
            <input
              type="number"
              min={0}
              value={priceMax}
              onChange={(e) => setPriceMax(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Длительность (мин)</label>
            <input
              type="number"
              min={5}
              max={1440}
              value={durationMinutes}
              onChange={(e) => setDurationMinutes(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-slate-700">Район</label>
            <input
              type="text"
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              placeholder="Центральный"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
            />
          </div>
          <label className="flex items-center gap-2 pt-6 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={isAvailable}
              onChange={(e) => setIsAvailable(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-brand-600"
            />
            Услуга доступна для заказа
          </label>
        </div>

        <div className="space-y-2">
          <button type="button" aria-expanded={showMap} onClick={() => setShowMap((value) => !value)}
            className="text-sm font-medium text-brand-700 hover:underline">{showMap ? "Скрыть карту" : "Отметить район работы на карте"}</button>
          {point && <button type="button" onClick={() => setPoint(null)} className="ml-4 text-sm text-slate-600">Убрать точку</button>}
          {showMap && <>
            <p className="text-xs text-slate-600">Укажите примерный район работы. Точка будет видна в каталоге.</p>
            <Suspense fallback={<p>Загружаем карту…</p>}>
              <ServiceMap point={point} onPick={(value) => setPoint(approximatePoint(value))} />
            </Suspense>
          </>}
        </div>

        {error && (
          <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="rounded-xl bg-brand-600 px-6 py-3 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
        >
          {submitting ? "Сохраняем..." : "Опубликовать услугу"}
        </button>
      </form>
    </div>
  );
}
