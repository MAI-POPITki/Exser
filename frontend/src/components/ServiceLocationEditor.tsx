import { lazy, Suspense, useState } from "react";
import { api } from "../api/endpoints";
import type { ServiceItem } from "../types";
import type { MapPoint } from "./ServiceMap";

const ServiceMap = lazy(() => import("./ServiceMap"));

export function approximatePoint(point: MapPoint): MapPoint {
  return {
    lat: Math.round(point.lat * 100) / 100,
    lon: Math.round(point.lon * 100) / 100,
  };
}

export function ServiceLocationEditor({
  service,
  onSaved,
}: {
  service: ServiceItem;
  onSaved: (svc: ServiceItem) => void;
}) {
  const [open, setOpen] = useState(false);
  const [point, setPoint] = useState<MapPoint | null>(
    service.latitude !== null && service.longitude !== null
      ? { lat: service.latitude, lon: service.longitude }
      : null,
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function save() {
    setBusy(true);
    setError("");
    try {
      onSaved(
        await api.updateServiceLocation(
          service.id,
          point?.lat ?? null,
          point?.lon ?? null,
        ),
      );
      setOpen(false);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Не удалось сохранить точку.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-3 space-y-3">
      <button
        type="button"
        aria-expanded={open}
        className="text-sm font-medium text-brand-700 hover:underline"
        onClick={() => setOpen((value) => !value)}
      >
        {open ? "Закрыть карту" : "Изменить точку на карте"}
      </button>
      {open && (
        <div className="space-y-2">
          <p className="text-xs text-slate-600">
            Укажите примерный район работы. Точка будет видна в каталоге.
          </p>
          <Suspense fallback={<p>Загружаем карту…</p>}>
            <ServiceMap
              point={point}
              onPick={(value) => setPoint(approximatePoint(value))}
            />
          </Suspense>
          {error && (
            <p className="text-sm text-red-700" role="alert">
              {error}
            </p>
          )}
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              disabled={busy}
              onClick={() => void save()}
              className="rounded-lg bg-brand-600 px-3 py-1.5 text-sm text-white"
            >
              Сохранить
            </button>
            {point && (
              <button
                type="button"
                disabled={busy}
                onClick={() => setPoint(null)}
                className="text-sm text-slate-600"
              >
                Убрать точку
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
