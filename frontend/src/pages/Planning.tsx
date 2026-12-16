import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import { apiRequest } from "../api/client";
import { api } from "../api/endpoints";
import type { AvailabilitySlot, ServiceItem } from "../types";
import { slotLabel } from "./AvailabilityPage";
import { useAuth } from "../context/AuthContext";

const MapView = lazy(() => import("../components/ServiceMap"));
const btn =
  "rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50";
const field =
  "block mt-1 rounded-lg border border-slate-300 px-3 py-2 text-sm max-w-full";
const panel = "rounded-2xl bg-white border border-slate-200 p-5 space-y-4";
const row =
  "flex flex-wrap gap-3 justify-between items-center border-t border-slate-100 pt-3";
const date = (v: string) =>
  new Date(v).toLocaleString("ru-RU", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
export function Page({
  title,
  subtitle,
  error,
  children,
}: {
  title: string;
  subtitle: string;
  error: string;
  children: ReactNode;
}) {
  return (
    <section className="space-y-5 max-w-5xl mx-auto">
      <nav className="flex flex-wrap gap-2">
        {[
          ["smartday", "SmartDay"],
          ["freeslot", "FreeSlot"],
          ["together", "Together"],
          ["deals", "Группы и комбо"],
          ["team", "Команда"],
          ["availability", "Календарь"],
        ].map(([path, label]) => (
          <NavLink
            key={path}
            to={"/" + path}
            className={({ isActive }) =>
              "rounded-full px-4 py-2 text-sm font-medium " +
              (isActive ? "bg-slate-900 text-white" : "bg-white text-brand-700")
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>
      <div>
        <h1 className="text-3xl font-bold">{title}</h1>
        <p className="mt-2 text-slate-600">{subtitle}</p>
      </div>
      {error && (
        <p role="alert" className="bg-red-50 text-red-800 rounded-xl p-4">
          {error}
        </p>
      )}
      {children}
    </section>
  );
}
export function useData<T>(path: string) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const [version, reload] = useState(0);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const c = new AbortController();
    apiRequest<T>(path, { auth: true, signal: c.signal })
      .then(setData)
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [path, version]);
  async function put(url: string, body?: unknown) {
    setError("");
    setBusy(true);
    try {
      await apiRequest(url, { method: "PUT", body, auth: true });
      reload((n) => n + 1);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return { data, error, put, busy };
}

type Plan = {
  items: {
    service_id: number;
    slot_id: number;
    title: string;
    starts_at: string;
    ends_at: string;
    price: number;
  }[];
  total: number;
};
export function SmartDay() {
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [selected, setSelected] = useState<ServiceItem[]>([]);
  const [q, search] = useState("");
  const [error, setError] = useState("");
  const [plan, setPlan] = useState<Plan>();
  const [receipt, setReceipt] = useState<number[]>([]);
  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [budget, setBudget] = useState(5000);
  const [buffer, setBuffer] = useState(15);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const { user } = useAuth();
  useEffect(() => {
    const c = new AbortController();
    const timer = setTimeout(
      () =>
        api
          .getServices({ q, is_available: true, page_size: 100 }, c.signal)
          .then((r) => setServices(r.items))
          .catch((e) => {
            if (!c.signal.aborted) setError(e.message);
          }),
      300,
    );
    return () => {
      clearTimeout(timer);
      c.abort();
    };
  }, [q]);
  async function calculate(confirm: boolean) {
    setBusy(true);
    setError("");
    try {
      const body = {
        service_ids: selected.map((s) => s.id),
        starts_at: new Date(start).toISOString(),
        ends_at: new Date(end).toISOString(),
        budget,
        buffer,
      };
      if (confirm && plan) {
        const result = await apiRequest<{ order_ids: number[] }>(
          "/smartday/confirm",
          {
            method: "POST",
            auth: true,
            body: {
              ...body,
              key,
              slots: Object.fromEntries(
                plan.items.map((i) => [i.service_id, i.slot_id]),
              ),
              prices: Object.fromEntries(
                plan.items.map((i) => [i.service_id, i.price]),
              ),
            },
          },
        );
        setReceipt(result.order_ids);
      } else {
        setPlan(undefined);
        const preview = await apiRequest<Plan>("/smartday/preview", {
          method: "POST",
          auth: true,
          body,
        });
        setKey(crypto.randomUUID());
        setPlan(preview);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Page
      title="SmartDay"
      subtitle="Выберите от двух до пяти услуг. Найдём самый доступный вариант в заданном окне до 24 часов."
      error={error}
    >
      {receipt.length ? (
        <div className={panel}>
          <h2 className="font-bold">Созданы заказы № {receipt.join(", ")}</h2>
          <Link className="text-brand-700" to="/dashboard?tab=orders">
            Открыть мои заказы →
          </Link>
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-2">
          <fieldset disabled={busy} className={panel}>
            <h2 className="font-semibold">Услуги · {selected.length} из 5</h2>
            {selected.map((s) => (
              <button
                key={s.id}
                className="block rounded-lg px-3 py-2 bg-brand-50 text-brand-700 text-left"
                onClick={() => {
                  setSelected(selected.filter((x) => x.id !== s.id));
                  setPlan(undefined);
                }}
              >
                {s.title} ×
              </button>
            ))}
            <input
              aria-label="Поиск услуг"
              placeholder="Например, течёт кран"
              className={field + " w-full"}
              value={q}
              onChange={(e) => search(e.target.value)}
            />
            <div className="max-h-80 overflow-y-auto">
              {services
                .filter(
                  (s) =>
                    s.provider_user_id !== user?.id &&
                    !selected.some((i) => i.id === s.id),
                )
                .map((s) => (
                  <button
                    className={
                      row +
                      " text-left w-full pb-3 text-sm hover:text-brand-700"
                    }
                    key={s.id}
                    disabled={selected.length >= 5}
                    onClick={() => {
                      setSelected([...selected, s]);
                      setPlan(undefined);
                    }}
                  >
                    <span>{s.title}</span>
                    <b>+ от {s.price_min} ₽</b>
                  </button>
                ))}
            </div>
          </fieldset>
          <div className="space-y-5">
            <form
              className={panel}
              onChange={() => setPlan(undefined)}
              onSubmit={(e) => {
                e.preventDefault();
                void calculate(false);
              }}
            >
              <fieldset
                disabled={busy}
                className="flex flex-wrap gap-4 text-sm"
              >
                <label>
                  Начало
                  <input
                    className={field}
                    type="datetime-local"
                    value={start}
                    required
                    onChange={(e) => setStart(e.target.value)}
                  />
                </label>
                <label>
                  Окончание
                  <input
                    className={field}
                    type="datetime-local"
                    value={end}
                    min={start}
                    required
                    onChange={(e) => setEnd(e.target.value)}
                  />
                </label>
                <label>
                  Бюджет, ₽
                  <input
                    className={field}
                    type="number"
                    min={0}
                    required
                    value={budget}
                    onChange={(e) => setBudget(+e.target.value)}
                  />
                </label>
                <label>
                  Перерыв, мин
                  <input
                    className={field}
                    type="number"
                    min={0}
                    max={180}
                    required
                    value={buffer}
                    onChange={(e) => setBuffer(+e.target.value)}
                  />
                </label>
              </fieldset>
              <button className={btn} disabled={busy || selected.length < 2}>
                Рассчитать план
              </button>
            </form>
            {plan && (
              <div className={panel}>
                <h2 className="font-bold">План на {plan.total} ₽</h2>
                {plan.items.map((i) => (
                  <div key={i.slot_id} className={row}>
                    <span>
                      {i.title}
                      <small className="block">
                        {date(i.starts_at)} — {date(i.ends_at)}
                      </small>
                    </span>
                    <b>{i.price} ₽</b>
                  </div>
                ))}
                <button
                  className={btn}
                  disabled={busy}
                  onClick={() => void calculate(true)}
                >
                  Забронировать все услуги
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </Page>
  );
}

export function FreeSlot() {
  const { data, error } = useData<
    { slot: AvailabilitySlot; title: string; base_price: number }[]
  >("/availability/offers");
  return (
    <Page
      title="FreeSlot"
      subtitle="Свободное время со скидкой. В карточке услуги выберите указанный интервал."
      error={error}
    >
      <Link className="inline-block text-brand-700" to="/availability">
        Опубликовать своё время →
      </Link>
      {data?.length === 0 && (
        <div className={panel}>Сейчас предложений со скидкой нет.</div>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        {data?.map(({ slot, title, base_price }) => (
          <Link
            className={panel + " hover:border-brand-500"}
            key={slot.id}
            to={"/services/" + slot.service_id + "?slot=" + slot.id}
          >
            <b className="text-emerald-700">
              −{slot.discount_pct}% · {slot.price} ₽{" "}
              <s className="font-normal text-slate-500">{base_price} ₽</s>
            </b>
            <h2 className="font-semibold">{title}</h2>
            <p>{slotLabel(slot)}</p>
            <small>До {date(slot.expires_at || slot.starts_at)}</small>
          </Link>
        ))}
      </div>
    </Page>
  );
}

type Group = {
  orders: {
    id: number;
    title: string;
    time: string;
    joined: boolean;
    grouped: boolean;
  }[];
  pairs: {
    ids: number[];
    titles: string[];
    times: string[];
    distance: number;
    grouped: boolean;
  }[];
};
export function Together() {
  const { data, error, put, busy } = useData<Group>("/together");
  const [point, pick] = useState<{ lat: number; lon: number } | null>(null);
  return (
    <Page
      title="Together"
      subtitle="Отметьте примерное место выезда и разрешите подбор соседнего заказа. Другие заказчики не увидят вашу точку."
      error={error}
    >
      <div className={panel}>
        <h2 className="font-semibold">Мои выезды</h2>
        {data?.orders.some((o) => !o.joined) && (
          <Suspense fallback="Загрузка карты…">
            <MapView point={point} onPick={pick} />
          </Suspense>
        )}
        {data?.orders.length === 0 && (
          <p>
            Для участия нужен предстоящий заказ из каталога с указанным
            временем.
          </p>
        )}
        {data?.orders.map((o) => (
          <div className={row} key={o.id}>
            <div>
              {o.title} · {date(o.time)}
              {o.grouped && " · В группе"}
            </div>
            <button
              disabled={busy || (!point && !o.joined)}
              className={btn}
              onClick={() =>
                void put("/together/" + o.id, o.joined ? null : point)
              }
            >
              {o.joined ? "Отозвать согласие" : "Разрешить подбор"}
            </button>
          </div>
        ))}
      </div>
      <div className={panel}>
        <h2 className="font-semibold">Маршруты исполнителя</h2>
        <Link className="text-brand-700" to="/deals?tab=move">Близкие заказы и переносы со скидкой →</Link>
        <p>До 3 км между заказами одной категории с запасом на дорогу.</p>
        {data?.pairs.length === 0 && <p>Совместимых заказов пока нет.</p>}
        {data?.pairs.map((p) => (
          <div key={p.ids.join()} className={row}>
            <div>
              {p.titles.map((t, i) => (
                <div key={i}>
                  №{p.ids[i]} · {date(p.times[i])} · {t}
                </div>
              ))}
              ≈ {p.distance} км
            </div>
            {p.grouped ? (
              <b>Объединены</b>
            ) : (
              <button
                className={btn}
                disabled={busy}
                onClick={() => void put("/together/pair", { ids: p.ids })}
              >
                Объединить
              </button>
            )}
          </div>
        ))}
      </div>
    </Page>
  );
}

type Team = {
  id: number;
  name: string;
  role: string;
  staff: { name: string; user_id: number; role: string }[];
  orders: {
    id: number;
    title: string;
    scheduled_at?: string;
    assigned_id?: number;
    locked: boolean;
    status: string;
  }[];
};
const roles: Record<string, string> = {
  owner: "Владелец",
  dispatcher: "Диспетчер",
  master: "Мастер",
};
export function Teams() {
  const { data, error, put, busy } = useData<Team[]>("/team");
  return (
    <Page
      title="Команда компании"
      subtitle="Управляйте сотрудниками и распределяйте заказы. Мастера публикуют смены в календаре."
      error={error}
    >
      {data?.length === 0 && (
        <Link className="text-brand-700" to="/dashboard?tab=services">
          Создать компанию в кабинете →
        </Link>
      )}
      {data?.map((c) => (
        <div key={c.id} className={panel}>
          <h2 className="font-bold">
            {c.name} · {roles[c.role]}
          </h2>
          {c.role === "owner" && (
            <form
              className="flex flex-wrap gap-2 items-end"
              onSubmit={(e) => {
                e.preventDefault();
                const fields = new FormData(e.currentTarget);
                void put("/team/" + c.id, {
                  user_id: Number(fields.get("id")),
                  role: fields.get("role"),
                });
              }}
            >
              <label>
                ID из профиля
                <input
                  name="id"
                  className={field}
                  type="number"
                  min={1}
                  required
                />
              </label>
              <select aria-label="Роль" name="role" className={field}>
                <option value="master">Мастер</option>
                <option value="dispatcher">Диспетчер</option>
              </select>
              <button disabled={busy} className={btn}>
                Добавить или изменить
              </button>
            </form>
          )}
          {c.staff.map((s) => (
            <div className={row} key={s.user_id}>
              {s.name} №{s.user_id} · {roles[s.role]}
              {c.role === "owner" && (
                <button
                  disabled={busy}
                  className="text-red-700"
                  onClick={() =>
                    void put("/team/" + c.id, {
                      user_id: s.user_id,
                      role: "remove",
                    })
                  }
                >
                  Отозвать доступ
                </button>
              )}
            </div>
          ))}
          <h3 className="font-semibold">Активные заказы · {c.orders.length}</h3>
          {c.orders.map((o) => (
            <div className={row} key={o.id}>
              <span>
                №{o.id} · {o.title} {o.scheduled_at && date(o.scheduled_at)}{" "}
                {o.assigned_id && "· Мастер №" + o.assigned_id}
              </span>
              {c.role !== "master" &&
                !o.locked &&
                o.status !== "IN_PROGRESS" && (
                  <select
                    className={field}
                    aria-label="Назначить мастера"
                    value={o.assigned_id || ""}
                    disabled={busy}
                    onChange={(e) =>
                      void put(
                        "/team/" +
                          c.id +
                          "/orders/" +
                          o.id +
                          "?user_id=" +
                          e.target.value,
                      )
                    }
                  >
                    <option value="" disabled>
                      Назначить мастера
                    </option>
                    {c.staff
                      .filter((s) => s.role === "master")
                      .map((s) => (
                        <option key={s.user_id} value={s.user_id}>
                          {s.name}
                        </option>
                      ))}
                  </select>
                )}
            </div>
          ))}
        </div>
      ))}
    </Page>
  );
}
