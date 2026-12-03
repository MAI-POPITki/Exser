import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export function Header() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const navClass = ({ isActive }: { isActive: boolean }) =>
    `rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      isActive ? "bg-brand-50 text-brand-700" : "text-slate-700 hover:bg-slate-100"
    }`;

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-3">
        <div className="flex items-center gap-6">
          <Link to="/" className="text-xl font-bold tracking-tight text-brand-600">
            Exser
          </Link>
          <nav className="flex flex-wrap items-center gap-1" aria-label="Основная навигация">
            <NavLink to="/services" className={navClass}>
              Услуги
            </NavLink>
            <NavLink to="/tasks" className={navClass}>
              Задания
            </NavLink>
            {user && (
              <>
                <NavLink to="/messages" className={navClass}>
                  Сообщения
                </NavLink>
                <NavLink to="/tasks/new" className={navClass}>
                  Создать задание
                </NavLink>
                <NavLink to="/services/new" className={navClass}>
                  Разместить услугу
                </NavLink>
              </>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          {user ? (
            <>
              <Link
                to="/dashboard"
                className="rounded-lg bg-slate-100 px-3.5 py-2 text-sm font-medium text-slate-900 hover:bg-slate-200"
              >
                {user.profile.full_name || user.email}
                {user.role === "ADMIN" && (
                  <span className="ml-2 rounded bg-brand-600 px-1.5 py-0.5 text-xs text-white">
                    ADMIN
                  </span>
                )}
              </Link>
              <button
                type="button"
                onClick={() => {
                  logout();
                  navigate("/");
                }}
                className="rounded-lg border border-slate-300 px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Выйти
              </button>
            </>
          ) : (
            <>
              <Link
                to="/auth/login"
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Войти
              </Link>
              <Link
                to="/auth/register"
                className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Регистрация
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
