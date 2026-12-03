import { API_BASE_URL } from "../api/client";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/endpoints";
import { ChatStartButton } from "../components/ChatStartButton";
import { ErrorState } from "../components/ErrorState";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { Rating } from "../components/Rating";
import { useAuth } from "../context/AuthContext";
import type { ApplicationItem, Company, TaskItem } from "../types";

export function TaskDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();

  const [task, setTask] = useState<TaskItem | null>(null);
  const [applications, setApplications] = useState<ApplicationItem[]>([]);
  const [myCompanies, setMyCompanies] = useState<Company[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [proposedPrice, setProposedPrice] = useState("");
  const [message, setMessage] = useState("");
  const [companyId, setCompanyId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [acceptingId, setAcceptingId] = useState<number | null>(null);

  const loadTaskData = async () => {
    setLoading(true);
    setError(null);
    try {
      const taskData = await api.getTask(Number(id));
      setTask(taskData);
      if (taskData.budget !== null) {
        setProposedPrice(String(taskData.budget));
      }
      if (user) {
        const [apps, comps] = await Promise.all([
          api.getTaskApplications(taskData.id).catch(() => []),
          api.getCompanies({ owner_id: user.id, page_size: 50 }).catch(() => ({ items: [] })),
        ]);
        setApplications(apps);
        setMyCompanies(comps.items);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить задание");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadTaskData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, user?.id]);

  const handleApply = async (e: FormEvent) => {
    e.preventDefault();
    if (!task) return;
    setSubmitting(true);
    setActionError(null);
    try {
      await api.createApplication(task.id, {
        company_id: companyId ? Number(companyId) : null,
        proposed_price: Number(proposedPrice),
        message,
      });
      setMessage("");
      await loadTaskData();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Не удалось отправить отклик");
    } finally {
      setSubmitting(false);
    }
  };

  const handleAccept = async (applicationId: number) => {
    setAcceptingId(applicationId);
    setActionError(null);
    try {
      await api.acceptApplication(applicationId);
      navigate("/dashboard?tab=orders");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Не удалось принять отклик");
    } finally {
      setAcceptingId(null);
    }
  };

  if (loading) return <LoadingSpinner />;
  if (error || !task) {
    return <ErrorState message={error || "Задание не найдено"} onRetry={loadTaskData} />;
  }

  const isOwner = user?.id === task.customer_id;

  return (
    <div className="space-y-8">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="rounded-full bg-brand-50 px-3 py-1 font-medium text-brand-700">
            {task.category.name}
          </span>
          <span className="rounded-full bg-slate-100 px-3 py-1 font-medium text-slate-700">
            Статус: {task.status}
          </span>
        </div>

        <h1 className="mt-4 text-2xl font-bold text-slate-900 sm:text-3xl">{task.title}</h1>
        <p className="mt-4 whitespace-pre-line text-base leading-relaxed text-slate-700">
          {task.description}
        </p>

        {!!task.photo_ids?.length && (
          <ul className="mt-4 flex flex-wrap gap-3" aria-label="Фото задания">
            {task.photo_ids.map((id, index) => {
              const url = `${API_BASE_URL}/tasks/${task.id}/photos/${id}`;
              return <li key={id}><a href={url} target="_blank" rel="noreferrer">
                <img src={url} alt={`Фото задания ${index + 1}`} loading="lazy"
                  className="h-32 w-32 rounded-xl border border-slate-200 object-cover" />
              </a></li>;
            })}
          </ul>
        )}
        <dl className="mt-6 grid grid-cols-1 gap-4 border-t border-slate-100 pt-6 sm:grid-cols-3">
          <div>
            <dt className="text-xs uppercase text-slate-500">Бюджет</dt>
            <dd className="mt-1 text-lg font-bold text-slate-900">
              {task.budget !== null ? `${task.budget.toLocaleString("ru-RU")} ₽` : "По договорённости"}
            </dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-slate-500">Район</dt>
            <dd className="mt-1 text-base font-medium text-slate-900">
              {task.district || "Не указан"}
            </dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-slate-500">Заказчик</dt>
            <dd className="mt-1 text-base font-medium text-slate-900">
              <Link to={`/users/${task.customer.id}`} className="hover:text-brand-600">
                {task.customer.full_name}
              </Link>
            </dd>
          </div>
        </dl>
      </div>

      {actionError && (
        <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">
          {actionError}
        </p>
      )}

      {/* Application form for non-owners on OPEN task */}
      {!isOwner && task.status === "OPEN" && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-bold text-slate-900">Откликнуться на задание</h2>
          {user ? (
            <form onSubmit={handleApply} className="mt-4 space-y-4">
              {myCompanies.length > 0 && (
                <div>
                  <label className="block text-sm font-medium text-slate-700">Откликнуться от</label>
                  <select
                    value={companyId}
                    onChange={(e) => setCompanyId(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    <option value="">От своего имени ({user.profile.full_name})</option>
                    {myCompanies.map((c) => (
                      <option key={c.id} value={c.id}>
                        От компании «{c.name}»
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Ваша цена (₽)
                </label>
                <input
                  type="number"
                  required
                  min={0}
                  value={proposedPrice}
                  onChange={(e) => setProposedPrice(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm sm:max-w-xs"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Комментарий заказчику
                </label>
                <textarea
                  required
                  minLength={5}
                  rows={3}
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder="Расскажите о своём опыте и когда готовы приступить..."
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="rounded-xl bg-brand-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
              >
                {submitting ? "Отправляем..." : "Отправить отклик"}
              </button>
            </form>
          ) : (
            <p className="mt-2 text-sm text-slate-600">
              <Link to="/auth/login" className="font-medium text-brand-600 hover:underline">
                Войдите в аккаунт
              </Link>
              , чтобы оставить отклик на задание.
            </p>
          )}
        </div>
      )}

      {/* Applications list */}
      {user && (
        <div className="space-y-4">
          <h2 className="text-xl font-bold text-slate-900">
            {isOwner ? `Отклики исполнителей (${applications.length})` : "Ваш отклик"}
          </h2>

          {applications.length === 0 ? (
            <p className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600">
              {isOwner ? "Пока нет откликов на это задание." : "Вы ещё не откликались на это задание."}
            </p>
          ) : (
            <div className="space-y-3">
              {applications.map((app) => {
                const href =
                  app.applicant.type === "company"
                    ? `/companies/${app.applicant.id}`
                    : `/users/${app.applicant.id}`;
                return (
                  <div
                    key={app.id}
                    className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center"
                  >
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-3">
                        <Link to={href} className="font-semibold text-slate-900 hover:text-brand-600">
                          {app.applicant.type === "company" ? "Компания: " : ""}
                          {app.applicant.name}
                        </Link>
                        <Rating
                          value={app.applicant.rating}
                          reviewsCount={app.applicant.reviews_count}
                        />
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                          {app.status}
                        </span>
                      </div>
                      <p className="text-sm text-slate-700">{app.message}</p>
                    </div>

                    <div className="flex items-center gap-4">
                      <ChatStartButton context={{ application_id: app.id }}>
                        {isOwner ? "Написать исполнителю" : "Написать заказчику"}
                      </ChatStartButton>
                      <p className="text-lg font-bold text-slate-900">
                        {app.proposed_price.toLocaleString("ru-RU")} ₽
                      </p>
                      {isOwner && task.status === "OPEN" && app.status === "PENDING" && (
                        <button
                          type="button"
                          disabled={acceptingId === app.id}
                          onClick={() => handleAccept(app.id)}
                          className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                        >
                          {acceptingId === app.id ? "Выбираем..." : "Выбрать исполнителя"}
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
