import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/endpoints";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { Pagination } from "../components/Pagination";
import { TaskCard } from "../components/TaskCard";
import type { Category, PaginatedResponse, TaskItem, TaskStatus } from "../types";

export function TasksPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [categories, setCategories] = useState<Category[]>([]);
  const [data, setData] = useState<PaginatedResponse<TaskItem> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const q = searchParams.get("q") || "";
  const categoryId = searchParams.get("category_id") || "";
  const district = searchParams.get("district") || "";
  const status = (searchParams.get("status") || "OPEN") as TaskStatus | "";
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

  const loadTasks = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getTasks({
        q: q || undefined,
        category_id: categoryId ? Number(categoryId) : undefined,
        district: district || undefined,
        status: status || undefined,
        page,
        page_size: 9,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить задания");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadTasks();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams.toString()]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Каталог заданий</h1>
          <p className="mt-1 text-sm text-slate-600">
            Откликайтесь на задания заказчиков или опубликуйте своё.
          </p>
        </div>
        <Link
          to="/tasks/new"
          className="rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"
        >
          + Опубликовать задание
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
        <input
          type="search"
          value={q}
          onChange={(e) => updateParam("q", e.target.value)}
          placeholder="Поиск по заданиям..."
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />

        <select
          value={categoryId}
          onChange={(e) => updateParam("category_id", e.target.value)}
          aria-label="Категория"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">Все категории</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>

        <input
          type="text"
          value={district}
          onChange={(e) => updateParam("district", e.target.value)}
          placeholder="Район"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />

        <select
          value={status}
          onChange={(e) => updateParam("status", e.target.value)}
          aria-label="Статус"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="OPEN">Только открытые</option>
          <option value="ASSIGNED">Исполнитель выбран</option>
          <option value="COMPLETED">Выполненные</option>
          <option value="">Любой статус</option>
        </select>
      </div>

      {loading && <LoadingSpinner />}
      {error && <ErrorState message={error} onRetry={loadTasks} />}

      {!loading && !error && data && (
        <>
          {data.items.length === 0 ? (
            <EmptyState
              title="Заданий пока нет"
              description="Попробуйте изменить фильтры или создайте новое задание."
            />
          ) : (
            <>
              <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
                {data.items.map((task) => (
                  <TaskCard key={task.id} task={task} />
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
