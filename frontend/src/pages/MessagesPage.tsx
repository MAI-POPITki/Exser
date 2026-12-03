import { PrivatePhoto } from "../components/PrivatePhoto";
import { PhotoPicker, type PickedPhoto } from "../components/PhotoPicker";
import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { api } from "../api/endpoints";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { useAuth } from "../context/AuthContext";
import type { ChatItem, ChatMessage } from "../types";

const POLL_INTERVAL = 3000;

function errorText(err: unknown) {
  return err instanceof Error ? err.message : "Не удалось загрузить переписку";
}

function mergeMessages(current: ChatMessage[], incoming: ChatMessage[]) {
  const byId = new Map(current.map((message) => [message.id, message]));
  for (const message of incoming) byId.set(message.id, message);
  return [...byId.values()].sort((a, b) => a.id - b.id);
}

function ChatThread({ chatId }: { chatId: number }) {
  const { user } = useAuth();
  const [chat, setChat] = useState<ChatItem | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sendError, setSendError] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [photos, setPhotos] = useState<PickedPhoto[]>([]);
  const [preparingPhoto, setPreparingPhoto] = useState(false);
  const [sending, setSending] = useState(false);
  const sendingRef = useRef(false);
  const [hasOlder, setHasOlder] = useState(false);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [reload, setReload] = useState(0);
  const cursor = useRef(0);
  const viewport = useRef<HTMLDivElement>(null);
  const stickToBottom = useRef(true);
  const historyHeight = useRef<number | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    let readThrough = 0;
    let marking = false;
    const markVisibleRead = async () => {
      const shown = cursor.current;
      if (stopped || marking || !shown || shown <= readThrough || document.hidden || !document.hasFocus() || !stickToBottom.current) return;
      marking = true;
      try {
        await api.markChatRead(chatId, shown, controller.signal);
        if (!stopped) {
          readThrough = shown;
          window.dispatchEvent(new Event("exser:chat-read"));
        }
      } catch {
        // Retry on a subsequent poll while this conversation is open.
      } finally {
        marking = false;
      }
    };
    const poll = async () => {
      try {
        const page = await api.getMessages(
          chatId,
          { after_id: cursor.current },
          controller.signal,
        );
        if (stopped) return;
        if (page.items.length) {
          cursor.current = page.items[page.items.length - 1].id;
          setMessages((current) => mergeMessages(current, page.items));
        }
        setError(null);
        void markVisibleRead();
      } catch (err) {
        if (stopped) return;
        setError(errorText(err));
        if (err instanceof ApiError && [401, 403, 404].includes(err.status)) {
          setChat(null);
          setMessages([]);
          return;
        }
      }
      if (!stopped) timer = setTimeout(() => void poll(), POLL_INTERVAL);
    };
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [detail, page] = await Promise.all([
          api.getChat(chatId, controller.signal),
          api.getMessages(chatId, undefined, controller.signal),
        ]);
        if (stopped) return;
        setChat(detail);
        setMessages(page.items);
        setHasOlder(page.has_more);
        cursor.current = page.items[page.items.length - 1]?.id ?? 0;
        stickToBottom.current = true;
        void markVisibleRead();
        timer = setTimeout(() => void poll(), POLL_INTERVAL);
      } catch (err) {
        if (!stopped) setError(errorText(err));
      } finally {
        if (!stopped) setLoading(false);
      }
    };
    void load();
    window.addEventListener("focus", markVisibleRead);
    document.addEventListener("visibilitychange", markVisibleRead);
    return () => {
      window.removeEventListener("focus", markVisibleRead);
      document.removeEventListener("visibilitychange", markVisibleRead);
      stopped = true;
      controller.abort();
      clearTimeout(timer);
    };
  }, [chatId, reload]);

  useLayoutEffect(() => {
    const el = viewport.current;
    if (!el) return;
    if (historyHeight.current !== null) {
      el.scrollTop += el.scrollHeight - historyHeight.current;
      historyHeight.current = null;
    } else if (stickToBottom.current) {
      el.scrollTop = el.scrollHeight;
    }
  }, [messages, loading]);

  const loadOlder = async () => {
    if (loadingOlder || !messages.length) return;
    setLoadingOlder(true);
    try {
      const page = await api.getMessages(chatId, { before_id: messages[0].id });
      historyHeight.current = viewport.current?.scrollHeight ?? null;
      setMessages((current) => mergeMessages(current, page.items));
      setHasOlder(page.has_more);
      setError(null);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setLoadingOlder(false);
    }
  };

  const send = async (e: FormEvent) => {
    e.preventDefault();
    const body = draft.trim();
    const photo = photos[0]?.data;
    if ((!body && !photo) || preparingPhoto || body.length > 4000 || sendingRef.current) return;
    sendingRef.current = true;
    setSending(true);
    setSendError(null);
    try {
      const message = await (photo ? api.sendMessage(chatId, body, photo) : api.sendMessage(chatId, body));
      stickToBottom.current = true;
      setMessages((current) => mergeMessages(current, [message]));
      // Only polling advances the cursor, so a concurrent incoming message isn't skipped.
      setDraft("");
      setPhotos([]);
    } catch (err) {
      setSendError(errorText(err));
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  };

  if (loading) return <LoadingSpinner />;
  if (!chat) {
    return (
      <div className="p-6">
        <p role="alert" className="text-red-700">
          {error || "Диалог недоступен"}
        </p>
        <button
          type="button"
          className="mt-3 text-brand-700"
          onClick={() => setReload((v) => v + 1)}
        >
          Повторить загрузку
        </button>
      </div>
    );
  }

  return (
    <section
      className="flex h-[70vh] min-h-[420px] flex-col"
      aria-label="Переписка"
    >
      <div className="border-b border-slate-200 p-4">
        <Link
          to="/messages"
          className="mb-2 block text-sm text-brand-700 md:hidden"
        >
          ← Все диалоги
        </Link>
        <Link
          to={`/users/${chat.peer.id}`}
          className="font-bold text-slate-900 hover:text-brand-700"
        >
          {chat.peer.name}
        </Link>
        <p className="mt-1 text-sm text-slate-500">
          {chat.order_id
            ? `Заказ №${chat.order_id} · `
            : chat.application_id
              ? "Отклик · "
              : "Услуга · "}
          {chat.service_id ? (
            <Link
              to={`/services/${chat.service_id}`}
              className="hover:underline"
            >
              {chat.title}
            </Link>
          ) : (
            chat.title
          )}
        </p>
      </div>
      {error && (
        <p
          role="alert"
          className="bg-amber-50 px-4 py-2 text-sm text-amber-800"
        >
          {error}. Повторяем подключение…
        </p>
      )}
      <div
        ref={viewport}
        className="min-h-0 flex-1 overflow-y-auto bg-slate-50 p-4"
        onScroll={() => {
          const el = viewport.current;
          if (el)
            stickToBottom.current =
              el.scrollHeight - el.scrollTop - el.clientHeight < 80;
        }}
      >
        {hasOlder && (
          <button
            type="button"
            disabled={loadingOlder}
            onClick={() => void loadOlder()}
            className="mx-auto mb-4 block rounded-lg border bg-white px-3 py-2 text-sm text-brand-700 disabled:opacity-50"
          >
            {loadingOlder ? "Загружаем…" : "Загрузить предыдущие сообщения"}
          </button>
        )}
        {messages.length === 0 && (
          <p className="py-12 text-center text-sm text-slate-500">
            Напишите первое сообщение — обсудите детали, стоимость и удобное
            время.
          </p>
        )}
        <div
          role="log"
          aria-label="Сообщения диалога"
          aria-live="polite"
          className="space-y-3"
        >
          {messages.map((message) => {
            const own = message.sender_id === user?.id;
            return (
              <div
                key={message.id}
                className={`flex ${own ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 ${own ? "bg-brand-600 text-white" : "border border-slate-200 bg-white text-slate-900"}`}
                >
                  <p
                    className={`mb-1 text-xs font-medium ${own ? "text-brand-100" : "text-slate-500"}`}
                  >
                    {own ? "Вы" : chat.peer.name}
                  </p>
                  <p className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-sm">
                    {message.body}
                  </p>
                  {message.has_photo && <PrivatePhoto path={`/chats/${chatId}/messages/${message.id}/photo`} alt="Фото в сообщении" />}
                  <time
                    dateTime={message.created_at}
                    className={`mt-1 block text-right text-xs ${own ? "text-brand-100" : "text-slate-400"}`}
                  >
                    {new Date(message.created_at).toLocaleString("ru-RU", {
                      day: "numeric",
                      month: "short",
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </time>
                </div>
              </div>
            );
          })}
        </div>
      </div>
      <form onSubmit={send} className="border-t border-slate-200 p-4">
        <label htmlFor="chat-message" className="sr-only">
          Сообщение
        </label>
        <textarea
          id="chat-message"
          rows={2}
          maxLength={4000}
          value={draft}
          disabled={sending}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Напишите сообщение…"
          className="w-full resize-none rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100 disabled:opacity-60"
        />
        <PhotoPicker photos={photos} onChange={setPhotos} onProcessing={setPreparingPhoto} limit={1} disabled={sending} />
        {sendError && (
          <p role="alert" className="mt-2 text-sm text-red-700">
            {sendError}. Текст сохранён — попробуйте отправить снова.
          </p>
        )}
        <div className="mt-2 flex items-center justify-between gap-3">
          <span className="text-xs text-slate-400">{draft.length} / 4000</span>
          <button
            type="submit"
            disabled={sending || preparingPhoto || (!draft.trim() && !photos.length)}
            className="rounded-xl bg-brand-600 px-5 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
          >
            {sending ? "Отправляем…" : "Отправить"}
          </button>
        </div>
      </form>
    </section>
  );
}

export function MessagesPage() {
  const { chatId: rawId } = useParams();
  const chatId = rawId ? Number(rawId) : null;
  const { user } = useAuth();
  const [chats, setChats] = useState<ChatItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    setLoading(true);
    const load = async () => {
      try {
        const result = await api.getChats(page, controller.signal);
        if (stopped) return;
        setChats(result.items);
        setPages(result.pages);
        setError(null);
      } catch (err) {
        if (!stopped) setError(errorText(err));
      } finally {
        if (!stopped) {
          setLoading(false);
          timer = setTimeout(() => void load(), POLL_INTERVAL);
        }
      }
    };
    void load();
    return () => {
      stopped = true;
      controller.abort();
      clearTimeout(timer);
    };
  }, [page, user?.id]);

  return (
    <div>
      <h1 className="mb-5 text-2xl font-bold text-slate-900">Сообщения</h1>
      <div className="grid overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm md:grid-cols-[280px_minmax(0,1fr)]">
        <aside
          aria-label="Список диалогов"
          className={`border-slate-200 md:border-r ${chatId !== null ? "hidden md:block" : ""}`}
        >
          {loading && <LoadingSpinner />}
          {error && (
            <p role="alert" className="p-4 text-sm text-red-700">
              {error}. Повторяем подключение…
            </p>
          )}
          {!loading && !error && chats.length === 0 && (
            <p className="p-5 text-sm text-slate-500">
              Диалогов пока нет. Откройте услугу и нажмите «Написать
              исполнителю» или начните чат из заказа или отклика.
            </p>
          )}
          <nav className="max-h-[65vh] overflow-y-auto" aria-label="Диалоги">
            {chats.map((chat) => (
              <Link
                key={chat.id}
                to={`/messages/${chat.id}`}
                aria-current={chat.id === chatId ? "page" : undefined}
                className={`block border-b border-slate-100 p-4 hover:bg-slate-50 ${chat.id === chatId ? "bg-brand-50" : ""}`}
              >
                <p className="truncate text-sm font-semibold text-slate-900">
                  {chat.peer.name}
                  {!!chat.unread_count && <span className="ml-2 rounded-full bg-brand-600 px-2 py-0.5 text-xs text-white" aria-label={`Непрочитанных: ${chat.unread_count}`}>{chat.unread_count}</span>}
                </p>
                <p className="mt-1 truncate text-xs text-brand-700">
                  {chat.title}
                </p>
                <p className="mt-2 truncate text-sm text-slate-500">
                  {chat.last_message
                    ? `${chat.last_message.sender_id === user?.id ? "Вы: " : ""}${chat.last_message.body || "Фото"}`
                    : "Начните переписку"}
                </p>
              </Link>
            ))}
          </nav>
          {pages > 1 && (
            <div className="flex justify-between p-3 text-sm">
              <button
                type="button"
                disabled={page === 1 || loading}
                onClick={() => setPage((v) => v - 1)}
                className="text-brand-700 disabled:opacity-40"
              >
                Назад
              </button>
              <span>
                {page} / {pages}
              </span>
              <button
                type="button"
                disabled={page >= pages || loading}
                onClick={() => setPage((v) => v + 1)}
                className="text-brand-700 disabled:opacity-40"
              >
                Далее
              </button>
            </div>
          )}
        </aside>
        <div className="min-w-0">
          {chatId !== null ? (
            Number.isSafeInteger(chatId) && chatId > 0 ? (
              <ChatThread key={`${user?.id}:${chatId}`} chatId={chatId} />
            ) : (
              <p role="alert" className="p-6 text-red-700">
                Диалог не найден. <Link to="/messages">Все диалоги</Link>
              </p>
            )
          ) : (
            <p className="hidden p-12 text-center text-slate-500 md:block">
              Выберите диалог, чтобы обсудить услугу.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
