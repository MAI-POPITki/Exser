import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/endpoints";
import { useAuth } from "../context/AuthContext";

export function ModeratorActivationPage() {
  const { user, refreshUser } = useAuth();
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function activate(event: FormEvent) {
    event.preventDefault();
    if (busy || code.trim().length !== 43) return;
    setBusy(true);
    setError("");
    try {
      await api.activateDisputeModerator(code.trim());
      setCode("");
      await refreshUser();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось активировать доступ.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="mx-auto max-w-md space-y-4 rounded-2xl border border-slate-200 bg-white p-6">
      <h1 className="text-xl font-bold text-slate-900">Доступ к разбору споров</h1>
      {user?.can_moderate_disputes ? (
        <Link to="/moderation/disputes" className="font-medium text-brand-700 underline">
          Открыть очередь споров
        </Link>
      ) : user?.email.endsWith("@exser.local") ? (
        <p className="text-sm text-slate-700">Выйдите из демо-аккаунта и войдите в личный аккаунт Exser.</p>
      ) : (
        <>
          <p className="text-sm text-slate-600">Код активирует доступ для <strong>{user?.email}</strong>.</p>
          <form onSubmit={(event) => void activate(event)} className="space-y-3">
            <label className="block text-sm font-medium">
              Одноразовый код
              <input type="password" autoComplete="off" spellCheck={false} required
                minLength={43} maxLength={43} value={code}
                onChange={(event) => setCode(event.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
            </label>
            {error && <p className="text-sm text-red-700" role="alert">{error}</p>}
            <button type="submit" disabled={busy || code.trim().length !== 43}
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">
              {busy ? "Активируем…" : "Активировать доступ"}
            </button>
          </form>
        </>
      )}
    </section>
  );
}
