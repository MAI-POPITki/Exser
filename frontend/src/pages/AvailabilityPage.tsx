import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api/endpoints";
import type { AvailabilitySlot } from "../types";

const format = new Intl.DateTimeFormat("ru-RU", {
  dateStyle: "medium",
  timeStyle: "short",
});

export function slotLabel(slot: AvailabilitySlot) {
  return `${format.format(new Date(slot.starts_at))} — ${format.format(new Date(slot.ends_at))}`;
}

export function AvailabilityPage() {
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
