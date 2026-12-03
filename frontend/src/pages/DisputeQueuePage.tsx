import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/endpoints";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { useAuth } from "../context/AuthContext";
import type { DisputeSummary } from "../types";
import { disputeLabels } from "./DisputePage";

export function DisputeQueuePage() {
  const { user } = useAuth();
  const canReview = Boolean(user?.can_moderate_disputes);
  const [resolved, setResolved] = useState(false);
  const [page, setPage] = useState(1);
  const [cases, setCases] = useState<DisputeSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    if (!canReview) return;
    const controller = new AbortController();
    setLoading(true);
    setError("");
    void api
      .getDisputes(resolved, page, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setCases(result);
      })
      .catch((err) => {
        if (!controller.signal.aborted)
          setError(
            err instanceof Error ? err.message : "Не удалось загрузить споры.",
          );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [canReview, page, resolved, reload]);

  if (!canReview) return <p>Этот раздел доступен модераторам споров.</p>;
  return (
    <div className="max-w-3xl space-y-4">
      <h1 className="text-2xl font-bold">Разбор споров</h1>
      <div className="flex flex-wrap gap-2">
        {([false, true] as const).map((value) => (
          <button
            type="button"
            key={String(value)}
            aria-pressed={resolved === value}
            className={`rounded-lg border px-3 py-2 text-sm ${resolved === value ? "bg-brand-50 text-brand-700" : "bg-white"}`}
            onClick={() => {
              setResolved(value);
              setPage(1);
            }}
          >
            {value ? "Закрытые" : "Открытые"}
          </button>
        ))}
        <button
          type="button"
          className="px-3 text-sm text-brand-700 hover:underline"
          onClick={() => setReload((n) => n + 1)}
        >
          Обновить
        </button>
      </div>
      {loading ? (
        <LoadingSpinner />
      ) : error ? (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      ) : (
        <>
          {cases.length === 0 && (
            <p className="text-slate-600">
              На этой странице пока нет обращений.
            </p>
          )}
          <ul className="space-y-2">
            {cases.map((item) => (
              <li key={item.id}>
                <Link
                  to={`/orders/${item.order_id}/dispute`}
                  className="block rounded-xl border border-slate-200 bg-white p-4 hover:border-brand-500"
                >
                  <span className="font-semibold text-brand-700">
                    №{item.order_id} · {item.title}
                  </span>
                  <span className="mt-1 block text-sm text-slate-600">
                    {disputeLabels[item.status]} ·{" "}
                    {new Date(item.created_at).toLocaleDateString("ru-RU")}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          {(page > 1 || cases.length === 25) && (
            <div className="flex items-center gap-4 text-sm">
              <button
                type="button"
                disabled={page === 1}
                onClick={() => setPage((n) => n - 1)}
                className="text-brand-700 disabled:opacity-40"
              >
                Назад
              </button>
              <span>{page}</span>
              <button
                type="button"
                disabled={cases.length < 25}
                onClick={() => setPage((n) => n + 1)}
                className="text-brand-700 disabled:opacity-40"
              >
                Далее
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
