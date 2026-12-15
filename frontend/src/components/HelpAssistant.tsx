import { apiRequest } from "../api/client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import {
  getHelpAnswer,
  helpTopics,
  quickQuestions,
  type HelpLink,
} from "../help/knowledgeBase";

interface HelpMessage {
  role: "user" | "assistant";
  text: string;
  links: HelpLink[];
  source?: string;
}

const welcome: HelpMessage = {
  role: "assistant",
  text: "Здравствуйте! Я помощник Exser. Подскажу, как заказать услугу, создать задание или разобраться с заказом. Задайте вопрос или выберите тему ниже.",
  links: [],
};

function HelpAssistantPanel() {
  const [open, setOpen] = useState(false);
  const [topicsOpen, setTopicsOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<HelpMessage[]>([welcome]);
  const launcher = useRef<HTMLButtonElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const viewport = useRef<HTMLDivElement>(null);

  const close = () => {
    setOpen(false);
    launcher.current?.focus();
  };

  useEffect(() => {
    if (!open) return;
    input.current?.focus();
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") close();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [open]);

  useEffect(() => {
    if (open && viewport.current)
      viewport.current.scrollTop = viewport.current.scrollHeight;
  }, [open, messages]);

  const pending = useRef<AbortController | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => () => pending.current?.abort(), []);

  const ask = async (text: string, local = false) => {
    const question = text.trim();
    if (!question || question.length > 1000 || pending.current) return;
    const fallback = getHelpAnswer(question);
    const history = messages
      .filter((m) => m !== welcome)
      .slice(-6)
      .map(({ role, text }) => ({ role, text: text.slice(0, 1500) }));
    setMessages((current) => [
      ...current.slice(-58),
      { role: "user", text: question, links: [] },
    ]);
    setDraft("");
    setTopicsOpen(false);
    const respond = (answer: string, source: string, links: HelpLink[]) =>
      setMessages((current) => [
        ...current,
        { role: "assistant", text: answer, source, links },
      ]);
    if (local) {
      respond(fallback.text, "Справка Exser", fallback.links);
      return;
    }
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    try {
      const result = await apiRequest<{
        answer: string | null;
        provider: string;
      }>("/ai/help", {
        method: "POST",
        body: { question, history },
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      if (result.answer) {
        respond(
          result.answer,
          "ИИ · " + result.provider,
          fallback.topicId ? fallback.links : [],
        );
        return;
      }
    } catch {
      if (controller.signal.aborted) return;
    } finally {
      if (pending.current === controller) {
        pending.current = null;
        setBusy(false);
      }
    }
    respond(fallback.text, "ИИ недоступен · Справка Exser", fallback.links);
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    ask(draft);
  };

  return (
    <>
      {open && (
        <section
          id="exser-help-panel"
          role="dialog"
          aria-modal="false"
          aria-labelledby="exser-help-title"
          className="fixed bottom-24 right-4 z-40 flex h-[560px] max-h-[calc(100dvh-8rem)] w-[calc(100vw-2rem)] max-w-sm flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl sm:right-6"
        >
          <div className="flex shrink-0 items-center justify-between gap-3 bg-brand-600 px-4 py-4 text-white">
            <div>
              <h2 id="exser-help-title" className="font-bold">
                Помощник Exser
              </h2>
              <p className="mt-0.5 text-xs text-brand-100">
                ИИ и справка сервиса
              </p>
            </div>
            <button
              type="button"
              onClick={close}
              aria-label="Закрыть помощника"
              className="rounded-lg p-2 hover:bg-brand-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-white"
            >
              ✕
            </button>
          </div>

          <div className="flex shrink-0 items-center justify-between border-b border-slate-100 px-4 py-2 text-xs">
            <button
              type="button"
              disabled={busy}
              onClick={() => setTopicsOpen((value) => !value)}
              aria-expanded={topicsOpen}
              aria-controls="exser-help-topics"
              className="rounded px-2 py-1 font-medium text-brand-700 hover:bg-brand-50"
            >
              {topicsOpen ? "Скрыть темы" : "Все темы"}
            </button>
            <button
              type="button"
              disabled={messages.length === 1}
              onClick={() => {
                pending.current?.abort();
                pending.current = null;
                setBusy(false);
                setMessages([welcome]);
                setDraft("");
                setTopicsOpen(false);
              }}
              className="rounded px-2 py-1 text-slate-500 hover:bg-slate-50 disabled:opacity-40"
            >
              Очистить диалог
            </button>
          </div>

          {topicsOpen ? (
            <div
              id="exser-help-topics"
              className="min-h-0 flex-1 space-y-2 overflow-y-auto p-4"
              aria-label="Темы справки"
            >
              {helpTopics.map((topic) => (
                <button
                  key={topic.id}
                  type="button"
                  onClick={() => ask(topic.question, true)}
                  className="block w-full rounded-xl border border-slate-200 px-3 py-2 text-left text-sm text-slate-700 hover:border-brand-500 hover:bg-brand-50"
                >
                  {topic.question}
                </button>
              ))}
            </div>
          ) : (
            <div
              ref={viewport}
              className="min-h-0 flex-1 overflow-y-auto bg-slate-50 p-4"
            >
              <div
                role="log"
                aria-label="Диалог с помощником"
                aria-live="polite"
                className="space-y-3"
              >
                {messages.map((message, index) => (
                  <div
                    key={index}
                    className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
                  >
                    <div
                      className={`max-w-[95%] rounded-2xl p-3 text-sm ${message.role === "user" ? "bg-brand-600 text-white" : "border border-slate-200 bg-white text-slate-700"}`}
                    >
                      <p className="mb-1 text-xs font-semibold opacity-70">
                        {message.role === "user"
                          ? "Вы"
                          : (message.source ?? "Помощник Exser")}
                      </p>
                      <p className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] leading-relaxed">
                        {message.text}
                      </p>
                      {message.links.length > 0 && (
                        <div className="mt-3 flex flex-wrap gap-2">
                          {message.links.map((link) => (
                            <Link
                              key={link.href}
                              to={link.href}
                              onClick={close}
                              className="rounded-lg border border-brand-100 bg-brand-50 px-2.5 py-1.5 text-xs font-medium text-brand-700 hover:bg-brand-100"
                            >
                              {link.label} →
                            </Link>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
              {busy && (
                <p role="status" className="p-3 text-sm text-brand-700">
                  Помощник отвечает…
                </p>
              )}
              {messages.length === 1 && (
                <div
                  className="mt-4 flex flex-wrap gap-2"
                  aria-label="Популярные вопросы"
                >
                  {quickQuestions.map((topic) => (
                    <button
                      key={topic.id}
                      type="button"
                      onClick={() => ask(topic.question, true)}
                      className="rounded-xl border border-brand-200 bg-white px-3 py-2 text-left text-xs text-brand-700 hover:bg-brand-50"
                    >
                      {topic.question}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          <form
            onSubmit={submit}
            className="shrink-0 border-t border-slate-200 bg-white p-3"
          >
            <p className="mb-2 text-xs text-slate-500">
              Вопрос и последние реплики передаются ИИ Groq. Не указывайте
              личные данные.
            </p>
            <label htmlFor="exser-help-question" className="sr-only">
              Вопрос помощнику
            </label>
            <div className="flex gap-2">
              <input
                ref={input}
                id="exser-help-question"
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                maxLength={1000}
                autoComplete="off"
                placeholder="Задайте вопрос об Exser…"
                className="min-w-0 flex-1 rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
              />
              <button
                type="submit"
                disabled={busy || !draft.trim()}
                aria-label="Задать вопрос"
                className="rounded-xl bg-brand-600 px-3 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-40"
              >
                ↑
              </button>
            </div>
          </form>
        </section>
      )}
      <button
        ref={launcher}
        type="button"
        onClick={() => (open ? close() : setOpen(true))}
        aria-label={open ? "Свернуть помощника" : "Открыть помощника Exser"}
        aria-expanded={open}
        aria-controls="exser-help-panel"
        className="fixed bottom-4 right-4 z-40 flex items-center gap-2 rounded-full bg-brand-600 px-4 py-3.5 text-sm font-semibold text-white shadow-lg transition hover:bg-brand-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 sm:right-6"
      >
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M8 10h8M8 14h5M21 12a9 9 0 0 1-9 9H3l2-4A9 9 0 1 1 21 12Z"
          />
        </svg>
        Помощник
      </button>
    </>
  );
}

export function HelpAssistant() {
  const { user } = useAuth();
  // Keep the dialog across navigation, but reset it when the signed-in user changes.
  return <HelpAssistantPanel key={user?.id ?? "guest"} />;
}
