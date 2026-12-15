import { ApiError } from "../api/client";
import { FavoriteButton } from "../components/FavoriteButton";
import { slotLabel } from "./AvailabilityPage";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/endpoints";
import { ChatStartButton } from "../components/ChatStartButton";
import { ErrorState } from "../components/ErrorState";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { Modal } from "../components/Modal";
import { Rating } from "../components/Rating";
import { useAuth } from "../context/AuthContext";
import type { AvailabilitySlot, ServiceItem } from "../types";

export function ServiceDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [service, setService] = useState<ServiceItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [orderModalOpen, setOrderModalOpen] = useState(false);
  const [scheduledAt, setScheduledAt] = useState("");
  const [slots, setSlots] = useState<AvailabilitySlot[]>([]);
  const [slotId, setSlotId] = useState("");
  const [slotsLoading, setSlotsLoading] = useState(false);
  const [slotsError, setSlotsError] = useState("");

  useEffect(() => {
    if (!orderModalOpen || !id) return;
    const controller = new AbortController();
    setSlots([]);
    setSlotId("");
    setSlotsLoading(true);
    setSlotsError("");
    void api.getServiceSlots(Number(id), controller.signal).then((result) => {
      if (!controller.signal.aborted) {
        setSlots(result);
        const wanted=new URLSearchParams(location.search).get("slot");
        if(wanted && result.some(s=>s.id===Number(wanted))) setSlotId(wanted);
        else if(wanted) setSlotsError("Время уже недоступно. Выберите другое.");
      }
    }).catch(() => {
      if (!controller.signal.aborted) setSlotsError("Не удалось загрузить свободное время.");
    }).finally(() => {
      if (!controller.signal.aborted) setSlotsLoading(false);
    });
    return () => controller.abort();
  }, [id, orderModalOpen]);
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [orderError, setOrderError] = useState<string | null>(null);

  const [reportModalOpen, setReportModalOpen] = useState(false);
  const [reportReason, setReportReason] = useState("");
  const [reportSuccess, setReportSuccess] = useState(false);

  const loadService = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getService(Number(id));
      setService(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить услугу");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadService();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const handleOrderSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!service) return;
    setSubmitting(true);
    setOrderError(null);
    try {
      await api.createOrder({
        service_id: service.id,
        scheduled_at: !slotId && scheduledAt ? new Date(scheduledAt).toISOString() : null,
        expected_price: slots.find(s=>s.id===Number(slotId))?.price ?? service.price_min,
        availability_slot_id: slotId ? Number(slotId) : undefined,
        comment: comment.trim() || undefined,
      });
      setOrderModalOpen(false);
      navigate("/dashboard?tab=orders");
    } catch (err) {
      setOrderError(err instanceof Error ? err.message : "Не удалось оформить заказ");
      if (slotId && err instanceof ApiError && err.code === "SLOT_UNAVAILABLE") {
        setSlots((current) => current.filter((slot) => slot.id !== Number(slotId)));
        setSlotId("");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleReportSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!service) return;
    try {
      await api.createReport({
        target_type: "SERVICE",
        target_id: service.id,
        reason: reportReason,
      });
      setReportSuccess(true);
      setReportReason("");
    } catch {
      // handled cleanly
    }
  };

  if (loading) return <LoadingSpinner />;
  if (error || !service) {
    return <ErrorState message={error || "Услуга не найдена"} onRetry={loadService} />;
  }

  const providerHref =
    service.provider.type === "company"
      ? `/companies/${service.provider.id}`
      : `/users/${service.provider.id}`;

  const priceLabel = service.price_max
    ? `${service.price_min.toLocaleString("ru-RU")} – ${service.price_max.toLocaleString("ru-RU")} ₽`
    : `от ${service.price_min.toLocaleString("ru-RU")} ₽`;

  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-3">
      <div className="space-y-6 lg:col-span-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="rounded-full bg-brand-50 px-3 py-1 font-medium text-brand-700">
              {service.category.name}
            </span>
            <span
              className={`rounded-full px-3 py-1 font-medium ${
                service.is_available
                  ? "bg-emerald-50 text-emerald-700"
                  : "bg-slate-100 text-slate-600"
              }`}
            >
              {service.is_available ? "Доступно для заказа" : "Временно недоступно"}
            </span>
          </div>

          <h1 className="mt-4 text-2xl font-bold text-slate-900 sm:text-3xl">{service.title}</h1>
          <p className="mt-4 whitespace-pre-line text-base leading-relaxed text-slate-700">
            {service.description}
          </p>

          <dl className="mt-6 grid grid-cols-1 gap-4 border-t border-slate-100 pt-6 sm:grid-cols-3">
            <div>
              <dt className="text-xs uppercase tracking-wide text-slate-500">Стоимость</dt>
              <dd className="mt-1 text-lg font-bold text-slate-900">{priceLabel}</dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-wide text-slate-500">Район</dt>
              <dd className="mt-1 text-base font-medium text-slate-900">
                {service.district || "По договорённости"}
              </dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-wide text-slate-500">Длительность</dt>
              <dd className="mt-1 text-base font-medium text-slate-900">
                {service.duration_minutes ? `~${service.duration_minutes} мин` : "По договорённости"}
              </dd>
            </div>
          </dl>
        </div>
      </div>

      {/* Sidebar */}
      <aside className="space-y-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {service.provider.type === "company" ? "Сервисная компания" : "Частный исполнитель"}
          </p>
          <Link
            to={providerHref}
            className="mt-2 block text-xl font-bold text-slate-900 hover:text-brand-600"
          >
            {service.provider.name}
          </Link>
          <div className="mt-2 flex items-center gap-3">
            <Rating
              value={service.provider.rating}
              reviewsCount={service.provider.reviews_count}
              size="md"
            />
            {service.provider.is_verified && (
              <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                Проверен
              </span>
            )}
          </div>
          {service.provider.district && (
            <p className="mt-2 text-sm text-slate-600">Район: {service.provider.district}</p>
          )}

          <div className="mt-6 space-y-3">
            <FavoriteButton item={{ kind: "service", target_id: service.id, title: service.title }} />
            {user && service.provider_user_id !== user.id && (
              <ChatStartButton context={{ service_id: service.id }}>
                Написать исполнителю
              </ChatStartButton>
            )}
            {!user && (
              <Link to="/auth/login" className="block text-center text-sm font-medium text-brand-700">
                Войдите, чтобы написать исполнителю
              </Link>
            )}
            {user ? (
              <button
                type="button"
                disabled={!service.is_available}
                onClick={() => setOrderModalOpen(true)}
                className="w-full rounded-xl bg-brand-600 px-4 py-3 text-base font-semibold text-white transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Заказать услугу
              </button>
            ) : (
              <Link
                to="/auth/login"
                className="block w-full rounded-xl bg-brand-600 px-4 py-3 text-center text-base font-semibold text-white transition hover:bg-brand-700"
              >
                Войдите, чтобы заказать
              </Link>
            )}

            <Link
              to={providerHref}
              className="block w-full rounded-xl border border-slate-300 px-4 py-2.5 text-center text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Профиль и отзывы
            </Link>

            {user && (
              <button
                type="button"
                onClick={() => {
                  setReportSuccess(false);
                  setReportModalOpen(true);
                }}
                className="w-full text-center text-xs text-slate-500 hover:text-red-600"
              >
                Пожаловаться на услугу
              </button>
            )}
          </div>
        </div>
      </aside>

      {/* Order Modal */}
      <Modal
        open={orderModalOpen}
        title="Оформление заказа"
        onClose={() => setOrderModalOpen(false)}
      >
        <form onSubmit={handleOrderSubmit} className="space-y-4">
          <p className="text-sm text-slate-600">
            Услуга: <span className="font-semibold text-slate-900">{service.title}</span> (
            {priceLabel})
          </p>

          {slotId && <p className="font-semibold text-brand-700">Итоговая цена · {slots.find(s=>s.id===Number(slotId))?.price} ₽</p>}
          {slotsLoading && <p className="text-sm text-slate-500">Загружаем свободное время…</p>}
          {slotsError && <p role="status" className="text-sm text-slate-600">{slotsError}</p>}
          {slots.length > 0 && (
            <label className="block text-sm font-medium text-slate-700">Свободное время исполнителя
              <select value={slotId} onChange={(event) => setSlotId(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                <option value="">Предложить своё время</option>
                {slots.map((slot) => <option key={slot.id} value={slot.id}>{slotLabel(slot)}</option>)}
              </select>
            </label>
          )}
          {!slotId && <div>
            <label htmlFor="requested-order-time" className="block text-sm font-medium text-slate-700">
              Желаемая дата и время
            </label>
            <input
              id="requested-order-time"
              type="datetime-local"
              value={scheduledAt}
              onChange={(e) => setScheduledAt(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>}

          <div>
            <label className="block text-sm font-medium text-slate-700">Комментарий</label>
            <textarea
              rows={3}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Уточните детали задачи, подъезд или удобное время..."
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          {orderError && (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{orderError}</p>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => setOrderModalOpen(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
            >
              Отмена
            </button>
            <button
              type="submit"
              disabled={submitting || slotsLoading}
              className="rounded-lg bg-brand-600 px-5 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
            >
              {submitting ? "Оформляем..." : "Подтвердить заказ"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Report Modal */}
      <Modal
        open={reportModalOpen}
        title="Пожаловаться на услугу"
        onClose={() => setReportModalOpen(false)}
      >
        {reportSuccess ? (
          <div className="space-y-4">
            <p className="text-sm text-emerald-700">
              Жалоба отправлена на рассмотрение модератору.
            </p>
            <button
              type="button"
              onClick={() => setReportModalOpen(false)}
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white"
            >
              Закрыть
            </button>
          </div>
        ) : (
          <form onSubmit={handleReportSubmit} className="space-y-4">
            <textarea
              required
              minLength={5}
              rows={3}
              value={reportReason}
              onChange={(e) => setReportReason(e.target.value)}
              placeholder="Опишите причину жалобы..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setReportModalOpen(false)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm"
              >
                Отмена
              </button>
              <button
                type="submit"
                className="rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700"
              >
                Отправить жалобу
              </button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
