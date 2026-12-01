import { Link } from "react-router-dom";

export function Footer() {
  return (
    <footer className="mt-16 border-t border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 py-8 text-sm text-slate-600 sm:flex-row">
        <div>
          <span className="font-semibold text-slate-900">Exser</span> — гиперлокальная платформа
          бытовых услуг
        </div>
        <div className="flex items-center gap-6">
          <Link to="/services" className="hover:text-brand-600">
            Каталог услуг
          </Link>
          <Link to="/tasks" className="hover:text-brand-600">
            Лента заданий
          </Link>
          <Link to="/dashboard" className="hover:text-brand-600">
            Личный кабинет
          </Link>
        </div>
      </div>
    </footer>
  );
}
