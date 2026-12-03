import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/endpoints";
import { ChatStartButton } from "../components/ChatStartButton";
import { MessagesPage } from "../pages/MessagesPage";
import type { ChatItem, ChatMessage, ChatMessagePage } from "../types";

vi.mock("../api/endpoints", () => ({
  api: {
    getChats: vi.fn(),
    getChat: vi.fn(),
    getMessages: vi.fn(),
    sendMessage: vi.fn(),
    openChat: vi.fn(),
  },
}));
vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ user: { id: 1 } }),
}));

const message = (id: number, body: string, sender_id = 2): ChatMessage => ({
  id,
  body,
  sender_id,
  chat_id: 7,
  created_at: "2026-12-03T12:00:00Z",
});
const first = message(1, "Здравствуйте, обсудим ремонт?");
const chat: ChatItem = {
  id: 7,
  title: "Ремонт крана",
  peer: { id: 2, name: "Мастер Иван" },
  service_id: 3,
  order_id: null,
  application_id: null,
  last_message: first,
  updated_at: first.created_at,
};

function renderChat() {
  return render(
    <MemoryRouter initialEntries={["/messages/7"]}>
      <Routes>
        <Route path="/messages/:chatId?" element={<MessagesPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api.getChats).mockResolvedValue({
    items: [chat],
    total: 1,
    page: 1,
    page_size: 30,
    pages: 1,
  });
  vi.mocked(api.getChat).mockResolvedValue(chat);
  vi.mocked(api.getMessages).mockResolvedValue({
    items: [first],
    has_more: false,
  });
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("Private chat", () => {
  it("loads history, sends a trimmed message, and disables an empty composer", async () => {
    vi.mocked(api.sendMessage).mockResolvedValue(
      message(2, "Можно завтра?", 1),
    );
    renderChat();
    await screen.findByRole("textbox", { name: "Сообщение" });
    expect(screen.getByRole("log")).toHaveTextContent(first.body);
    expect(screen.getByRole("button", { name: "Отправить" })).toBeDisabled();
    fireEvent.change(screen.getByRole("textbox"), {
      target: { value: "  Можно завтра?  " },
    });
    fireEvent.click(screen.getByRole("button", { name: "Отправить" }));
    await waitFor(() =>
      expect(api.sendMessage).toHaveBeenCalledWith(7, "Можно завтра?"),
    );
    await screen.findByText("Можно завтра?");
    expect(screen.getByRole("textbox")).toHaveValue("");
  });

  it("preserves the draft when sending fails and lets the user retry", async () => {
    vi.mocked(api.sendMessage)
      .mockRejectedValueOnce(new Error("Нет соединения"))
      .mockResolvedValueOnce(message(2, "Мой вопрос", 1));
    renderChat();
    await screen.findByRole("textbox");
    fireEvent.change(screen.getByRole("textbox"), {
      target: { value: "Мой вопрос" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Отправить" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Текст сохранён",
    );
    expect(screen.getByRole("textbox")).toHaveValue("Мой вопрос");
    fireEvent.click(screen.getByRole("button", { name: "Отправить" }));
    await waitFor(() => expect(screen.getByRole("textbox")).toHaveValue(""));
    expect(api.sendMessage).toHaveBeenCalledTimes(2);
  });

  it("polls incoming messages without skipping an intervening reply or duplicating a sent message", async () => {
    vi.useFakeTimers();
    const reply = message(2, "Да, завтра удобно");
    const own = message(3, "Договорились", 1);
    vi.mocked(api.getMessages)
      .mockResolvedValueOnce({ items: [first], has_more: false })
      .mockResolvedValueOnce({ items: [reply, own], has_more: false });
    vi.mocked(api.sendMessage).mockResolvedValue(own);
    renderChat();
    await act(async () => {
      await Promise.resolve();
    });
    fireEvent.change(screen.getByRole("textbox"), {
      target: { value: own.body },
    });
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Отправить" }));
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(api.getMessages).toHaveBeenLastCalledWith(
      7,
      { after_id: 1 },
      expect.any(AbortSignal),
    );
    expect(screen.getByRole("log")).toHaveTextContent(reply.body);
    expect(screen.getByRole("log").querySelectorAll("time")).toHaveLength(3);
  });

  it("loads previous messages without discarding the recent history", async () => {
    const recent = message(10, "Свежий ответ");
    vi.mocked(api.getMessages)
      .mockResolvedValueOnce({ items: [recent], has_more: true })
      .mockResolvedValueOnce({ items: [first], has_more: false });
    renderChat();
    fireEvent.click(
      await screen.findByRole("button", {
        name: "Загрузить предыдущие сообщения",
      }),
    );
    await waitFor(() =>
      expect(api.getMessages).toHaveBeenLastCalledWith(7, { before_id: 10 }),
    );
    await waitFor(() =>
      expect(screen.getByRole("log")).toHaveTextContent(first.body),
    );
    expect(screen.getByRole("log")).toHaveTextContent(recent.body);
    expect(
      screen.queryByRole("button", { name: "Загрузить предыдущие сообщения" }),
    ).not.toBeInTheDocument();
  });

  it("ignores a delayed history response after switching conversations", async () => {
    let resolveOld!: (page: ChatMessagePage) => void;
    const oldRequest = new Promise<ChatMessagePage>((resolve) => {
      resolveOld = resolve;
    });
    const secondChat = { ...chat, id: 8, peer: { id: 3, name: "Анна" } };
    vi.mocked(api.getChats).mockResolvedValue({
      items: [chat, secondChat],
      total: 2,
      page: 1,
      page_size: 30,
      pages: 1,
    });
    vi.mocked(api.getChat).mockImplementation(async (id) =>
      id === 8 ? secondChat : chat,
    );
    vi.mocked(api.getMessages).mockImplementation((id) =>
      id === 7
        ? oldRequest
        : Promise.resolve({
            items: [message(20, "Новая переписка")],
            has_more: false,
          }),
    );
    renderChat();
    fireEvent.click(await screen.findByRole("link", { name: /Анна/ }));
    await screen.findByText("Новая переписка");
    await act(async () => {
      resolveOld({ items: [message(30, "Старый диалог")], has_more: false });
    });
    expect(screen.queryByText("Старый диалог")).not.toBeInTheDocument();
    expect(screen.getByRole("log")).toHaveTextContent("Новая переписка");
  });

  it("opens the service conversation and navigates to it", async () => {
    vi.mocked(api.openChat).mockResolvedValue(chat);
    render(
      <MemoryRouter initialEntries={["/services/3"]}>
        <Routes>
          <Route
            path="/services/:id"
            element={
              <ChatStartButton context={{ service_id: 3 }}>
                Написать исполнителю
              </ChatStartButton>
            }
          />
          <Route path="/messages/:id" element={<p>Открыт диалог</p>} />
        </Routes>
      </MemoryRouter>,
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Написать исполнителю" }),
    );
    await screen.findByText("Открыт диалог");
    expect(api.openChat).toHaveBeenCalledWith({ service_id: 3 });
  });
});
