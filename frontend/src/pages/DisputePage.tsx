import { useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/endpoints";
import { ErrorState } from "../components/ErrorState";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { PhotoPicker, type PickedPhoto } from "../components/PhotoPicker";
import { PrivatePhoto } from "../components/PrivatePhoto";
import { useAuth } from "../context/AuthContext";
import type {
  DisputeActor,
  DisputeDetail,
  DisputeOutcome,
  DisputeStatus,
  OrderItem,
} from "../types";

export const disputeLabels: Record<DisputeStatus, string> = {
  OPEN: "На рассмотрении",
  NEEDS_INFO: "Нужно уточнение",
  RESOLVED: "Решение принято",
};

const actors: Record<DisputeActor, string> = {
  customer: "Заказчик",
  provider: "Исполнитель",
  moderator: "Модератор",
};
const outcomes: Record<DisputeOutcome, string> = {
  FULL: "Рекомендован полный возврат",
  PARTIAL: "Рекомендован частичный возврат",
  REJECTED: "В возврате отказано",
};
const fieldStyle =
  "mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";
const buttonStyle =
  "rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50";

function EntryForm({
  isNew,
  viewer,
  onSubmit,
}: {
  isNew: boolean;
  viewer: DisputeActor;
  onSubmit: (body: string, photos: string[]) => Promise<void>;
}) {
  const [body, setBody] = useState("");
  const [photos, setPhotos] = useState<PickedPhoto[]>([]);
  const [processing, setProcessing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || processing || body.trim().length < 5) return;
    setBusy(true);
    setError("");
    try {
      await onSubmit(
        body.trim(),
        photos.map((photo) => photo.data),
      );
      setBody("");
      setPhotos([]);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Не удалось отправить обращение.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={(event) => void submit(event)}
      className="space-y-4 rounded-xl border border-slate-200 bg-white p-5"
    >
      <label className="block font-medium text-slate-800">
        {isNew
          ? "Что пошло не так?"
          : viewer === "provider"
            ? "Ответ исполнителя"
            : "Дополнение заказчика"}
        <textarea
          required
          minLength={5}
          maxLength={4000}
          rows={4}
          value={body}
          disabled={busy}
          onChange={(event) => setBody(event.target.value)}
          className={fieldStyle}
          placeholder={
            isNew
              ? "Что было согласовано и что произошло?"
              : "Добавьте детали, которые помогут разобраться."
          }
        />
      </label>
      <PhotoPicker
        photos={photos}
        onChange={setPhotos}
        onProcessing={setProcessing}
        limit={3}
        disabled={busy}
      />
      <p className="text-sm text-slate-600">
        Можно приложить до трёх фото. Их увидят участники спора и модератор.
      </p>
      {error && (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
      <button
        type="submit"
        className={buttonStyle}
        disabled={busy || processing || body.trim().length < 5}
      >
        {busy
          ? "Отправляем…"
          : isNew
            ? "Отправить обращение"
            : "Отправить ответ"}
      </button>
    </form>
  );
}

function ReviewForm({
  data,
  onChange,
}: {
  data: DisputeDetail;
  onChange: (result: DisputeDetail) => void;
}) {
  const [action, setAction] = useState<DisputeOutcome | "INFO">("INFO");
  const [reason, setReason] = useState("");
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || reason.trim().length < 5) return;
    setBusy(true);
    setError("");
    try {
      const result =
        action === "INFO"
          ? await api.requestDisputeInfo(data.order_id, reason.trim())
          : await api.decideDispute(data.order_id, {
              outcome: action,
              reason: reason.trim(),
              amount: action === "PARTIAL" ? Number(amount) : undefined,
            });
      onChange(result);
      setReason("");
      setAmount("");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Не удалось сохранить решение.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={(event) => void submit(event)}
      className="space-y-4 rounded-xl border border-slate-200 bg-white p-5"
    >
      <h2 className="font-semibold">Разбор обращения</h2>
      <label className="block text-sm font-medium">
        Действие
        <select
          value={action}
          onChange={(event) => setAction(event.target.value as typeof action)}
          className={fieldStyle}
        >
          <option value="INFO">Запросить уточнение</option>
          <option value="FULL">Рекомендовать полный возврат</option>
          {data.order.price > 1 && (
            <option value="PARTIAL">Рекомендовать частичный возврат</option>
          )}
          <option value="REJECTED">Отказать в возврате</option>
        </select>
      </label>
      {action === "PARTIAL" && (
        <label className="block text-sm font-medium">
          Рекомендованная сумма, ₽
          <input
            type="number"
            required
            min={1}
            max={data.order.price - 1}
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            className={fieldStyle}
          />
        </label>
      )}
      <label className="block text-sm font-medium">
        {action === "INFO" ? "Что нужно уточнить?" : "Обоснование решения"}
        <textarea
          required
          minLength={5}
          maxLength={4000}
          rows={3}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          className={fieldStyle}
        />
      </label>
      <p className="text-sm text-slate-600">
        Участники увидят этот текст. Платёжных операций в Exser пока нет.
      </p>
      {error && (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
      <button
        type="submit"
        className={buttonStyle}
        disabled={busy || reason.trim().length < 5}
      >
        {busy
          ? "Сохраняем…"
          : action === "INFO"
            ? "Отправить запрос"
            : "Сохранить решение"}
      </button>
    </form>
  );
}

export function DisputePage() {
  const { orderId } = useParams();
  return <OrderDispute key={orderId} orderId={Number(orderId)} />;
}

function OrderDispute({ orderId }: { orderId: number }) {
  const { user } = useAuth();
  const [data, setData] = useState<DisputeDetail | null>(null);
  const [order, setOrder] = useState<OrderItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      setLoading(true);
      setError("");
      try {
        if (!Number.isSafeInteger(orderId) || orderId < 1)
          throw new Error("Заказ не найден.");
        const result = await api.getDispute(orderId, controller.signal);
        const info =
          result?.order ?? (await api.getOrder(orderId, controller.signal));
        if (!controller.signal.aborted) {
          setData(result);
          setOrder(info);
        }
      } catch (err) {
        if (!controller.signal.aborted)
          setError(
            err instanceof Error
              ? err.message
              : "Не удалось открыть обращение.",
          );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void load();
    return () => controller.abort();
  }, [orderId, reload]);

  if (loading) return <LoadingSpinner />;
  if (error || !order)
    return (
      <ErrorState
        message={error || "Заказ не найден."}
        onRetry={() => setReload((n) => n + 1)}
      />
    );

  const canOpen =
    user?.id === order.customer_id &&
    ["IN_PROGRESS", "COMPLETED", "DISPUTED"].includes(order.status);
  const caseOrder = data?.order ?? order;
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <Link
        to={
          data?.viewer === "moderator"
            ? "/moderation/disputes"
            : "/dashboard?tab=orders"
        }
        className="text-sm text-brand-700 hover:underline"
      >
        ← {data?.viewer === "moderator" ? "К списку споров" : "К заказам"}
      </Link>
      <header>
        <h1 className="text-2xl font-bold text-slate-900">
          {data ? "Обращение по заказу" : "Сообщить о проблеме"}
        </h1>
        <p className="mt-1 text-slate-600">
          Заказ №{order.id} · {caseOrder.title} ·{" "}
          {caseOrder.price.toLocaleString("ru-RU")} ₽
        </p>
        <p className="mt-1 text-sm text-slate-500">
          {caseOrder.customer.name} · {caseOrder.provider.name}
        </p>
      </header>
      {!data ? (
        canOpen ? (
          <EntryForm
            isNew
            viewer="customer"
            onSubmit={async (body, photos) =>
              setData(await api.openDispute(orderId, body, photos))
            }
          />
        ) : (
          <p className="text-slate-600">
            Обращение может отправить заказчик после начала работы.
          </p>
        )
      ) : (
        <>
          <div className="flex items-center justify-between gap-3">
            <h2 className="font-semibold">{disputeLabels[data.status]}</h2>
            <button
              type="button"
              className="text-sm text-brand-700 hover:underline"
              onClick={() => setReload((n) => n + 1)}
            >
              Обновить
            </button>
          </div>
          {data.viewer === "moderator" && (
            <details className="rounded-xl border border-slate-200 bg-white p-4">
              <summary className="cursor-pointer font-medium">
                Условия заказа
              </summary>
              <p className="mt-2 whitespace-pre-wrap break-words text-sm text-slate-700">
                {caseOrder.description}
              </p>
            </details>
          )}
          <ol className="space-y-3" aria-label="Материалы обращения">
            {data.entries.map((entry) => (
              <li
                key={entry.id}
                className="rounded-xl border border-slate-200 bg-white p-4"
              >
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-sm">
                  <strong>{actors[entry.author_kind]}</strong>
                  <time dateTime={entry.created_at} className="text-slate-500">
                    {new Date(entry.created_at).toLocaleString("ru-RU")}
                  </time>
                </div>
                <p className="whitespace-pre-wrap break-words text-sm text-slate-800">
                  {entry.body}
                </p>
                <div className="mt-2 grid grid-cols-2 gap-3 sm:grid-cols-3">
                  {entry.photo_ids.map((photoId) => (
                    <PrivatePhoto
                      key={photoId}
                      path={`/disputes/${orderId}/photos/${photoId}`}
                      alt="Фото к обращению"
                    />
                  ))}
                </div>
              </li>
            ))}
          </ol>
          {data.outcome && (
            <section className="rounded-xl border border-slate-200 bg-brand-50 p-5">
              <h2 className="font-semibold">
                {outcomes[data.outcome]}
                {data.recommended_amount !== null
                  ? ` · ${data.recommended_amount.toLocaleString("ru-RU")} ₽`
                  : ""}
              </h2>
              <p className="mt-2 whitespace-pre-wrap break-words text-sm">
                {data.decision_reason}
              </p>
              {data.recommended_amount !== null && (
                <p className="mt-2 text-sm text-slate-600">
                  Это решение по обращению. Оплата и перечисление денег в Exser
                  пока недоступны.
                </p>
              )}
            </section>
          )}
          {data.status !== "RESOLVED" &&
            (data.viewer === "moderator" ? (
              <ReviewForm data={data} onChange={setData} />
            ) : (
              <EntryForm
                isNew={false}
                viewer={data.viewer}
                onSubmit={async (body, photos) =>
                  setData(await api.replyToDispute(orderId, body, photos))
                }
              />
            ))}
        </>
      )}
    </div>
  );
}
