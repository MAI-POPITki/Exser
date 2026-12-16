import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { apiRequest } from "../api/client";
import { Page } from "./Planning";

const kinds = { group: "Группы соседей", queue: "Очередь района", combo: "Комбо" };
type Kind = keyof typeof kinds;
type Item = { id: number; title: string; company: number | null };
type Card = {
  id: number; title: string; kind: Kind; own: boolean; joined: boolean; position: number | null;
  items: (Item & { price: number })[]; count: number; minimum: number;
  discount: number; total: number; maximum: number;
};
type Visit = { id: number; title: string; time: string };
type Board = {
  catalog: Item[];
  cards: Card[];
  pairs: { orders: Visit[]; km: number }[];
  offers: { id: number; time: string; old: string; price: number; total: number; token: string }[];
};
const panel = "rounded-2xl border border-slate-200 bg-white p-5 space-y-3";
const button = "rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50";
const field = "block w-full rounded-lg border border-slate-300 p-2 mt-1";
const date = (value: string) => new Date(value).toLocaleString("ru-RU", {
  day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
});
const start = (form: FormData) => new Date(String(form.get("start"))).toISOString();

export function Deals() {
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") || "group";
  const selected = Number(params.get("id"));
  const [data, setData] = useState<Board>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [version, reload] = useState(0);
  const [kind, setKind] = useState<Kind>("group");
  const [ids, setIds] = useState<number[]>([]);
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<Board>("/deals", { auth: true, signal: controller.signal })
      .then(setData)
      .catch(e => { if (!controller.signal.aborted) setError(e.message); });
    return () => controller.abort();
  }, [version]);

  async function send(path: string, body: unknown, message: string, method = "PUT") {
    if (busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiRequest<{ orders?: number[]; id?: number }>("/deals" + path, {
        method, auth: true, body,
      });
      setNotice(result.orders ? message + " · №" + result.orders.join(", №") : message);
      if (result.id) {
        setParams({ tab: kind, id: String(result.id) });
        setIds([]);
      }
      reload(n => n + 1);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function publish(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void send("", {
      kind, ids, title: form.get("title"), minimum: Number(form.get("minimum") || 2),
      discount: Number(form.get("discount")),
    }, "Предложение опубликовано", "POST");
  }

  async function share(card: Card) {
    const url = new URL("/deals", window.location.origin);
    url.searchParams.set("tab", card.kind);
    url.searchParams.set("id", String(card.id));
    try {
      await navigator.clipboard.writeText(url.href);
      setNotice("Ссылка скопирована");
    } catch {
      window.prompt("Скопируйте ссылку", url.href);
    }
  }

  const cards = data?.cards.filter(c => c.kind === tab && (!selected || c.id === selected));
  const company = data?.catalog.find(s => s.id === ids[0])?.company;
  return (
    <Page title="Группы и комбо" subtitle="Соберите соседей на один выезд или закажите несколько услуг вместе." error={error}>
      <div className="flex flex-wrap gap-2">
        {Object.entries({ ...kinds, move: "Переносы" }).map(([key, title]) =>
          <button key={key} className={tab === key ? button : "rounded-lg bg-white px-3 py-2"}
            onClick={() => { setParams({ tab: key }); setNotice(""); setError(""); }}>
            {title}{key === "move" && !!data?.offers.length && " (" + data.offers.length + ")"}
          </button>
        )}
        <button className="ml-auto text-brand-700" onClick={() => { setError(""); reload(n => n + 1); }}>Обновить</button>
      </div>
      {notice && <p role="status" className="rounded-xl bg-emerald-50 p-4 text-emerald-900">{notice}</p>}
      {!data && !error && <p>Загрузка…</p>}
      {tab !== "move" && !!data?.catalog.length && (
        <details className={panel} key={version}>
          <summary className="cursor-pointer font-semibold">Создать предложение</summary>
          <form onSubmit={publish} className="space-y-3">
            <select aria-label="Вид предложения" className={field} value={kind}
              onChange={e => { setKind(e.target.value as Kind); setIds([]); }}>
              {Object.entries(kinds).map(([k, name]) => <option key={k} value={k}>{name}</option>)}
            </select>
            <label className="block">{kind === "combo" ? "Название комбо" : "Район или дом и день выезда"}
              <input name="title" required minLength={2} maxLength={100} className={field}
                placeholder={kind === "combo" ? "Сантехник и электрик" : "Сокол, улица Алабяна · суббота"} />
            </label>
            <p>{kind === "combo" ? "Выберите 2–5 услуг одной компании" : "Выберите услугу"}</p>
            {data.catalog.filter(s => kind !== "combo" || (s.company && (!company || company === s.company))).map(s =>
              <label className="block" key={s.id}>
                <input type={kind === "combo" ? "checkbox" : "radio"} name="services"
                  checked={ids.includes(s.id)} disabled={ids.length >= 5 && !ids.includes(s.id)}
                  onChange={e => setIds(kind !== "combo" ? [s.id] : e.target.checked
                    ? [...ids, s.id] : ids.filter(id => id !== s.id))} /> {s.title}
                {s.company && " · компания №" + s.company}
              </label>
            )}
            {kind !== "combo" && <label className="block">Минимум участников
              <input className={field} type="number" name="minimum" required min={2} max={20} defaultValue={3} />
            </label>}
            <label className="block">Скидка, %
              <input className={field} type="number" name="discount" min={kind === "queue" ? 0 : 1}
                max={80} required defaultValue={10} />
            </label>
            {kind === "group" && <p>После достижения минимума каждый следующий сосед добавляет 5 процентных пунктов скидки всем, максимум 90%.</p>}
            <button className={button} disabled={busy || ids.length < (kind === "combo" ? 2 : 1)}>Опубликовать</button>
          </form>
        </details>
      )}
      {selected > 0 && <button className="text-brand-700" onClick={() => setParams({ tab })}>← Все предложения</button>}
      {tab !== "move" && cards?.length === 0 && <p>{selected ? "Предложение закрыто или недоступно." : "Пока нет открытых предложений."}</p>}
      <div className="grid gap-4 md:grid-cols-2">
        {cards?.map(c => (
          <article key={c.id} className={panel}>
            <h2 className="text-xl font-semibold">{c.title}</h2>
            {c.items.map(i => <Link className="block text-brand-700" key={i.id} to={"/services/" + i.id}>{i.title} · {i.price} ₽</Link>)}
            <p className="text-2xl font-bold">{c.total} ₽ <span className="text-sm text-emerald-700">{c.discount > 0 && "−" + c.discount + "%"}</span></p>
            {c.kind !== "combo" && <>
              <progress max={c.minimum} value={c.count} className="w-full accent-emerald-600" />
              <p>Участников {c.count} · нужно {c.minimum} · цена за один заказ</p>
              {c.kind === "group" && <p>Цена зависит от состава в момент назначения, максимум {c.maximum} ₽.</p>}
              {c.position && <p>Ваш номер в очереди · {c.position}</p>}
              {c.kind === "group" && c.count >= c.minimum && c.discount < 90 && c.count < 20 &&
                <p>Ещё один сосед — скидка {Math.min(90, c.discount + 5)}% для всех.</p>}
              <p className="text-sm text-slate-600">Когда группа соберётся, исполнитель назначит визиты по очереди. До этого можно выйти.</p>
              {!c.own && <button className={button} disabled={busy} onClick={() =>
                void send("/" + c.id + (c.joined ? "/leave" : "/join"), undefined,
                  c.joined ? "Вы вышли" : "Вы записаны")}>
                {c.joined ? "Выйти" : c.kind === "group" ? "Присоединиться" : "Встать в очередь"}
              </button>}
            </>}
            {((c.own && c.kind !== "combo" && c.count >= c.minimum) || (!c.own && c.kind === "combo")) &&
              <form className="space-y-2" onSubmit={e => {
                e.preventDefault();
                void send("/" + c.id + "/book", { starts_at: start(new FormData(e.currentTarget)), count: c.count }, "Заказы созданы", "POST");
              }}>
                <label>{c.own ? "Начало выезда" : "Желаемое начало работ"}
                  <input className={field} type="datetime-local" required name="start" />
                </label>
                <p className="text-sm">Между работами заложено 15 минут.</p>
                <button className={button} disabled={busy}>{c.own ? "Назначить весь выезд" : "Заказать комбо"}</button>
              </form>}
            <div className="flex justify-between">
              <button className="text-brand-700" onClick={() => void share(c)}>Скопировать ссылку</button>
              {c.own && <button disabled={busy} className="text-red-700" onClick={() => {
                if (window.confirm("Закрыть предложение для всех участников?")) void send("/" + c.id + "/close", undefined, "Предложение закрыто");
              }}>Закрыть набор</button>}
            </div>
          </article>
        ))}
      </div>
      {tab === "move" && data && <>
        <Link className="block text-brand-700" to="/together">Выбрать точку и разрешить подбор в Together →</Link>
        {data.offers.map(o => <article key={o.token} className={panel}>
          <h2 className="font-semibold">Перенос заказа №{o.id}</h2>
          <p>{date(o.old)} → {date(o.time)} · {o.price} ₽ → <b>{o.total} ₽</b></p>
          {[true, false].map(accept => <button key={String(accept)} disabled={busy} className={accept ? button : "ml-4"}
            onClick={() => void send("/answer/" + o.id, { token: o.token, accept }, accept ? "Время и цена изменены" : "Перенос отклонён")}>
            {accept ? "Принять" : "Отклонить"}
          </button>)}
        </article>)}
        {!data.pairs.length && !data.offers.length && <p>Пока нет предложений и близких заказов.</p>}
        {data.pairs.map(pair => <form key={pair.orders.map(o => o.id).join("-")} className={panel}
          onSubmit={e => {
            e.preventDefault();
            const form = new FormData(e.currentTarget);
            const id = Number(form.get("order"));
            void send("/move/" + id, { neighbor: pair.orders.find(o => o.id !== id)?.id,
              starts_at: start(form), discount: Number(form.get("discount")) }, "Предложение отправлено клиенту");
          }}>
          <h2 className="font-semibold">Заказы в {pair.km} км друг от друга</h2>
          <p>Выберите заказ для переноса</p>
          {pair.orders.map(o => <label key={o.id} className="block">
            <input type="radio" name="order" value={o.id} required /> №{o.id} · {o.title} · {date(o.time)}
          </label>)}
          <label className="block">Новое время<input type="datetime-local" className={field} required name="start" /></label>
          <label className="block">Скидка от текущей цены, %<input className={field} type="number" min={1} max={80} required defaultValue={10} name="discount" /></label>
          <button className={button} disabled={busy}>Предложить перенос</button>
        </form>)}
      </>}
      <Link className="block text-brand-700" to="/dashboard">Мои заказы →</Link>
    </Page>
  );
}
