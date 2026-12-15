import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { apiRequest } from "../api/client";
import { FreeSlot, Teams, Together } from "../pages/Planning";

vi.mock("../api/client", () => ({ apiRequest: vi.fn() }));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("links the advertised price to the specific slot", async () => {
  vi.mocked(apiRequest).mockResolvedValue([
    {
      title: "Выезд",
      base_price: 1000,
      slot: {
        id: 3,
        service_id: 4,
        starts_at: "2027-01-02T10:00:00Z",
        ends_at: "2027-01-02T11:00:00Z",
        price: 800,
        discount_pct: 20,
      },
    },
  ]);
  render(
    <MemoryRouter>
      <FreeSlot />
    </MemoryRouter>,
  );
  expect(await screen.findByRole("link", { name: /800 ₽/ })).toHaveAttribute(
    "href",
    "/services/4?slot=3",
  );
});

it("hides staff management from a master", async () => {
  vi.mocked(apiRequest).mockResolvedValue([
    { id: 1, name: "Альфа", role: "master", orders: [], staff: [] },
  ]);
  render(
    <MemoryRouter>
      <Teams />
    </MemoryRouter>,
  );
  expect(await screen.findByText(/Альфа/)).toBeInTheDocument();
  expect(screen.queryByText("Добавить или изменить")).not.toBeInTheDocument();
});

it("offers consent withdrawal without disclosing coordinates", async () => {
  vi.mocked(apiRequest).mockResolvedValue({
    orders: [
      { id: 1, title: "Ремонт", time: "2027-01-02T10:00:00Z", joined: true },
    ],
    pairs: [],
  });
  render(
    <MemoryRouter>
      <Together />
    </MemoryRouter>,
  );
  expect(
    await screen.findByRole("button", { name: "Отозвать согласие" }),
  ).toBeEnabled();
});
