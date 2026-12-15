import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HelpAssistant } from "../components/HelpAssistant";
import { getHelpAnswer, helpTopics } from "../help/knowledgeBase";

const request = vi.hoisted(() => vi.fn());
vi.mock("../api/client", () => ({ apiRequest: request }));
const auth = vi.hoisted(() => ({ user: null as { id: number } | null }));
vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ user: auth.user }),
}));

beforeEach(() => {
  auth.user = null;
  request.mockReset().mockResolvedValue({ answer: null });
});
afterEach(cleanup);

describe("Exser help answers", () => {
  it.each([
    ["Я забыл пароль от аккаунта, как восстановить?", "password"],
    ["Где зарегистрироваться на Exser?", "register"],
    ["Я не могу войти в свой профиль", "login"],
    ["Как найти исполнителя для уборки?", "find-service"],
    ["Как оформить заказ услуги?", "order"],
    ["Хочу создать задачу на ремонт", "task"],
    ["Я хочу разместить свою услугу", "publish-service"],
    ["Как откликнуться на задание?", "application"],
    ["Как мне принять отклик исполнителя?", "accept-application"],
    ["Где посмотреть мои заказы?", "my-orders"],
    ["Как подтвердить выполнение заказа?", "order-status"],
    ["Отменить заказ услуги", "cancel"],
    ["Здравствуйте! Как отменить заказ?", "cancel"],
    ["Помощник, как написать в чат по заказу?", "chat"],
    ["Исполнитель не выполнил заказ", "dispute"],
    ["Как оставить отзыв об услуге в Exser?", "reviews"],
    ["Как заказчику связаться с исполнителем?", "chat"],
    ["Как связаться с компанией?", "chat"],
    ["Как добавить компанию?", "company"],
    ["Хочу изменить профиль", "profile"],
    ["Хочу пожаловаться на услугу", "report"],
    ["Можно ли оплатить услугу картой?", "payments"],
    ["Нужен возврат денег за заказ", "payments"],
    ["Сколько стоит работа?", "price"],
    ["Как сгенерировать черновик задания?", "task-draft"],
    ["Что умеет помощник Exser?", "about"],
    ["КАК ОСТАВИТЬ ОТЗЫВ?", "reviews"],
  ])("matches a user question: %s", (question, topicId) => {
    expect(getHelpAnswer(question).topicId).toBe(topicId);
  });

  it("offers clarification for unknown questions instead of inventing an answer", () => {
    const answer = getHelpAnswer("Какая сегодня погода в Москве?");
    expect(answer.topicId).toBeNull();
    expect(answer.text).toContain("уточнить вопрос");
    expect(getHelpAnswer(" ").topicId).toBeNull();
  });

  it("does not claim that unavailable payments or password reset work", () => {
    expect(getHelpAnswer("Как оплатить картой?").text).toContain(
      "пока не подключены",
    );
    expect(getHelpAnswer("Забыл пароль").text).toContain(
      "восстановления пароля в Exser пока нет",
    );
    expect(getHelpAnswer("Где мой заказ?").text).toContain(
      "не вижу данные ваших конкретных заказов",
    );
  });

  it("keeps every topic reachable from its question and uses only internal app routes", () => {
    const paths = new Set([
      "/services",
      "/tasks",
      "/tasks/new",
      "/services/new",
      "/dashboard",
      "/messages",
      "/auth/login",
      "/auth/register",
    ]);
    for (const topic of helpTopics) {
      expect(getHelpAnswer(topic.question).topicId, topic.question).toBe(
        topic.id,
      );
      for (const link of topic.links) {
        expect(link.href.startsWith("/") && !link.href.startsWith("//")).toBe(
          true,
        );
        expect(paths.has(link.href.split("?")[0])).toBe(true);
      }
    }
  });
});

function CurrentPath() {
  const location = useLocation();
  return (
    <p data-testid="current-path">
      {location.pathname}
      {location.search}
    </p>
  );
}

function App() {
  return (
    <MemoryRouter>
      <HelpAssistant />
      <CurrentPath />
    </MemoryRouter>
  );
}

function open() {
  fireEvent.click(
    screen.getByRole("button", { name: "Открыть помощника Exser" }),
  );
  return screen.getByRole("dialog", { name: "Помощник Exser" });
}

describe("Help assistant widget", () => {
  it("works for guests, focuses the input, and closes with Escape", () => {
    render(<App />);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    const dialog = open();
    expect(
      within(dialog).getByRole("textbox", { name: "Вопрос помощнику" }),
    ).toHaveFocus();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Открыть помощника Exser" }),
    ).toHaveFocus();
  });

  it("answers a free-text question, preserves it on close, and clears on request", async () => {
    render(<App />);
    let dialog = open();
    const input = within(dialog).getByRole("textbox");
    expect(
      within(dialog).getByRole("button", { name: "Задать вопрос" }),
    ).toBeDisabled();
    fireEvent.change(input, { target: { value: "Как отменить заказ?" } });
    fireEvent.submit(input.closest("form")!);
    await within(dialog).findByText(/ИИ недоступен/);
    expect(within(dialog).getByRole("log")).toHaveTextContent(
      "Если работа уже началась",
    );
    expect(input).toHaveValue("");
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Закрыть помощника" }),
    );
    dialog = open();
    expect(within(dialog).getByRole("log")).toHaveTextContent(
      "Как отменить заказ?",
    );
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Очистить диалог" }),
    );
    expect(within(dialog).getByRole("log")).not.toHaveTextContent(
      "Как отменить заказ?",
    );
    expect(
      within(dialog).getByRole("button", { name: "Очистить диалог" }),
    ).toBeDisabled();
  });

  it("offers quick topics and navigates to the matching section", () => {
    render(<App />);
    const dialog = open();
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Как заказать услугу?" }),
    );
    expect(within(dialog).getByRole("log")).toHaveTextContent(
      "Заказать услугу",
    );
    fireEvent.click(within(dialog).getByRole("link", { name: "Мои заказы →" }));
    expect(screen.getByTestId("current-path")).toHaveTextContent(
      "/dashboard?tab=orders",
    );
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("allows choosing from all topics", () => {
    render(<App />);
    const dialog = open();
    fireEvent.click(within(dialog).getByRole("button", { name: "Все темы" }));
    fireEvent.click(
      within(dialog).getByRole("button", {
        name: "Что делать, если забыл пароль?",
      }),
    );
    expect(within(dialog).getByRole("log")).toHaveTextContent(
      "восстановления пароля в Exser пока нет",
    );
    expect(
      within(dialog).getByRole("button", { name: "Все темы" }),
    ).toHaveAttribute("aria-expanded", "false");
  });

  it("resets the dialog when the account changes", () => {
    const view = render(<App />);
    let dialog = open();
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Как отменить заказ?" }),
    );
    auth.user = { id: 2 };
    view.rerender(<App />);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    dialog = open();
    expect(within(dialog).getByRole("log")).not.toHaveTextContent(
      "Как отменить заказ?",
    );
    auth.user = null;
    view.rerender(<App />);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("renders user text safely and gives an honest answer to an unknown question", async () => {
    render(<App />);
    const dialog = open();
    const input = within(dialog).getByRole("textbox");
    fireEvent.change(input, {
      target: { value: '<img src=x onerror="alert(1)"> какая погода?' },
    });
    fireEvent.submit(input.closest("form")!);
    await within(dialog).findByText(/ИИ недоступен/);
    expect(within(dialog).getByRole("log")).toHaveTextContent("Пока не нашёл");
    expect(dialog.querySelector("img")).toBeNull();
  });
});

it("uses the AI endpoint and sends context on follow-up", async () => {
  request.mockResolvedValue({ answer: "Добрый день!", provider: "groq" });
  render(<App />);
  const dialog = open();
  const input = within(dialog).getByRole("textbox");
  for (const value of ["Привет", "Как заказать?"]) {
    fireEvent.change(input, { target: { value } });
    fireEvent.submit(input.closest("form")!);
    await within(dialog).findAllByText("Добрый день!");
  }
  expect(request).toHaveBeenLastCalledWith(
    "/ai/help",
    expect.objectContaining({
      body: {
        question: "Как заказать?",
        history: [
          { role: "user", text: "Привет" },
          { role: "assistant", text: "Добрый день!" },
        ],
      },
    }),
  );
});
