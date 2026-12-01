import { Link } from "react-router-dom";
import type { TaskItem, TaskStatus } from "../types";

const STATUS_LABELS: Record<TaskStatus, { label: string; className: string }> = {
  OPEN: { label: "Открыто", className: "bg-emerald-50 text-emerald-700" },
  ASSIGNED: { label: "Исполнитель выбран", className: "bg-blue-50 text-blue-700" },
  COMPLETED: { label: "Выполнено", className: "bg-slate-100 text-slate-700" },
  CANCELLED: { label: "Отменено", className: "bg-red-50 text-red-700" },
};

export function TaskCard({ task }: { task: TaskItem }) {
  const statusInfo = STATUS_LABELS[task.status];

  return (
    <article className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-brand-500/50 hover:shadow-md">
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="rounded-full bg-brand-50 px-2.5 py-1 font-medium text-brand-700">
            {task.category.name}
          </span>
          <span className={`rounded-full px-2.5 py-1 font-medium ${statusInfo.className}`}>
            {statusInfo.label}
          </span>
        </div>

        <Link to={`/tasks/${task.id}`} className="mt-3 block">
          <h3 className="text-lg font-semibold text-slate-900 hover:text-brand-600">
            {task.title}
          </h3>
        </Link>

        <p className="mt-2 line-clamp-2 text-sm text-slate-600">{task.description}</p>
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4 text-sm">
        <p className="font-bold text-slate-900">
          {task.budget !== null ? `${task.budget.toLocaleString("ru-RU")} ₽` : "Бюджет по договорённости"}
        </p>
        <div className="flex items-center gap-3 text-xs text-slate-500">
          {task.district && <span>р-н {task.district}</span>}
          <span>Откликов: {task.applications_count}</span>
        </div>
      </div>
    </article>
  );
}
