import { useEffect, useState, type FormEvent } from "react";
import { apiRequest } from "../api/client";
import { api } from "../api/endpoints";
import type { AvailabilitySlot } from "../types";

const format = new Intl.DateTimeFormat("ru-RU", {
  dateStyle: "medium",
  timeStyle: "short",
});

export function slotLabel(slot: AvailabilitySlot) {
  return (
    (slot.discount_pct
      ? `FreeSlot −${slot.discount_pct}% · ${slot.price != null ? slot.price + " ₽ · " : ""}`
      : "") +
    `${format.format(new Date(slot.starts_at))} — ${format.format(new Date(slot.ends_at))}`
  );
}

export function AvailabilityPage() {
  const [catalog, setCatalog] = useState<
    { id: number; title: string; company_id: number | null }[]
  >([]);
  const [service, setService] = useState("");
  const [discount, setDiscount] = useState(0);
  const [expiry, setExpiry] = useState("");
  useEffect(() => {
    void apiRequest<typeof catalog>("/team/services", { auth: true })
      .then(setCatalog)
      .catch((e) => setError(e.message));
  }, []);
  const [slots, setSlots] = useState<AvailabilitySlot[]>([]);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setBusy(true);
    setError("");
    void api
      .getMySlots(controller.signal)
      .then(setSlots)
      .catch((err) => {
        if (!controller.signal.aborted) setError(err.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(false);
      });
    return () => controller.abort();
  }, [retry]);

  async function add(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const slot = await api.addSlot(
        new Date(start).toISOString(),
        new Date(end).toISOString(),
        {
          service_id: service ? Number(service) : null,
          company_id: catalog.find((s) => s.id === Number(service))?.company_id,
          discount_pct: discount,
          expires_at:
            expiry && discount ? new Date(expiry).toISOString() : null,
        },
      );
      setSlots((current) =>
        [...current, slot].sort(
          (a, b) => Date.parse(a.starts_at) - Date.parse(b.starts_at),
        ),
      );
      setStart("");
      setEnd("");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Не удалось добавить время.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: number) {
    setBusy(true);
    setError("");
    try {
      await api.removeSlot(id);
      setSlots((current) => current.filter((slot) => slot.id !== id));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Не удалось удалить время.",
      );
    } finally {
      setBusy(false);
    }
  }

  const inputStyle =
    "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2";
  return (
    <div className="max-w-3xl space-y-5">
      <h1 className="text-3xl font-bold text-slate-900">
        Календарь исполнителя
      </h1>
      <p className="text-sm text-slate-600">
        Добавьте свободное время на ближайшие 90 дней. Заказчик сможет выбрать
        его в карточке услуги. Каждый интервал доступен для одного заказа и
        показывается по местному времени.
      </p>
      <form
        className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4"
        onSubmit={(event) => void add(event)}
      >
        <label className="flex-1 text-sm font-medium">
          Начало
          <input
            type="datetime-local"
            required
            value={start}
            onChange={(e) => setStart(e.target.value)}
            className={inputStyle}
          />
        </label>
        <label className="flex-1 text-sm font-medium">
          Окончание
          <input
            type="datetime-local"
            required
            value={end}
            min={start || undefined}
            onChange={(e) => setEnd(e.target.value)}
            className={inputStyle}
          />
        </label>
        <label className="w-full text-sm">
          Услуга или смена компании
          <select
            className={inputStyle + " w-full"}
            value={service}
            onChange={(e) => {
              setService(e.target.value);
              if (!e.target.value) setDiscount(0);
            }}
          >
            <option value="">Общий интервал без скидки</option>
            {catalog.map((s) => (
              <option key={s.id} value={s.id}>
                {s.company_id ? "Компания №" + s.company_id + " · " : ""}
                {s.title}
              </option>
            ))}
          </select>
        </label>
        {service && (
          <label className="text-sm">
            Скидка FreeSlot, %
            <input
              className={inputStyle}
              type="number"
              min={0}
              max={90}
              required
              value={discount}
              onChange={(e) => setDiscount(+e.target.value)}
            />
          </label>
        )}
        {discount > 0 && (
          <label className="text-sm">
            Действует до (по умолчанию до начала)
            <input
              type="datetime-local"
              className={inputStyle}
              max={start}
              value={expiry}
              onChange={(e) => setExpiry(e.target.value)}
            />
          </label>
        )}
        <button
          type="submit"
          disabled={busy}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          Добавить время
        </button>
      </form>
      {error && (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Предстоящие интервалы</h2>
        <button
          type="button"
          disabled={busy}
          onClick={() => setRetry((n) => n + 1)}
          className="text-sm text-brand-700"
        >
          Обновить
        </button>
      </div>
      {slots.length === 0 && !busy && (
        <p className="text-sm text-slate-600">Пока нет интервалов.</p>
      )}
      <ul className="space-y-2">
        {slots.map((slot) => (
          <li
            key={slot.id}
            className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm"
          >
            <span>{slotLabel(slot)}</span>
            {slot.booked ? (
              <span className="text-slate-600">Занято</span>
            ) : (
              <button
                type="button"
                disabled={busy}
                onClick={() => void remove(slot.id)}
                className="text-red-700"
              >
                Удалить свободное время
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
