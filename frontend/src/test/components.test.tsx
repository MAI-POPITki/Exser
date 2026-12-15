import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { authStorage } from "../api/authStorage";
import { Rating } from "../components/Rating";
import { ServiceCard } from "../components/ServiceCard";
import { TaskCard } from "../components/TaskCard";
import type { ServiceItem, TaskItem } from "../types";

describe("UI Components & AuthStorage", () => {
  it("renders Rating with numeric score or 'Новый'", () => {
    const { rerender } = render(<Rating value={4.85} reviewsCount={12} />);
    expect(screen.getByText("4.8")).toBeInTheDocument();
    expect(screen.getByText("(12)")).toBeInTheDocument();

    rerender(<Rating value={0} />);
    expect(screen.getByText("Новый")).toBeInTheDocument();
  });

  it("renders ServiceCard with category, title, price, and company link", () => {
    const mockService: ServiceItem = {
      id: 7,
      category_id: 2,
      category: { id: 2, slug: "cleaning", name: "Клининг", description: null },
      provider_user_id: null,
      company_id: 3,
      provider: {
        type: "company",
        id: 3,
        name: "Чистый Дом Про",
        district: "Северный",
        rating: 4.9,
        reviews_count: 34,
        is_verified: true,
      },
      title: "Генеральная уборка",
      description: "Профессиональная уборка квартиры под ключ",
      price_min: 5500,
      price_max: 9000,
      duration_minutes: 300,
      district: "Северный",
      latitude: null,
      longitude: null,
      is_available: true,
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
    };

    render(
      <MemoryRouter>
        <ServiceCard service={mockService} />
      </MemoryRouter>
    );

    expect(screen.getByText("Клининг")).toBeInTheDocument();
    expect(screen.getByText("Генеральная уборка")).toBeInTheDocument();
    expect(screen.getByText(/Чистый Дом Про/)).toBeInTheDocument();
    expect(screen.getByText("Доступно")).toBeInTheDocument();
  });

  it("renders TaskCard with status badge and applications count", () => {
    const mockTask: TaskItem = {
      id: 4,
      customer_id: 2,
      customer: { id: 2, full_name: "Мария Соколова", district: "Центральный", is_verified: true },
      category_id: 1,
      category: { id: 1, slug: "plumbing", name: "Сантехника", description: null },
      title: "Починить кран на кухне",
      description: "Капает смеситель на кухне",
      budget: 2000,
      district: "Центральный",
      scheduled_date: null,
      status: "OPEN",
      applications_count: 3,
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
    };

    render(
      <MemoryRouter>
        <TaskCard task={mockTask} />
      </MemoryRouter>
    );

    expect(screen.getByText("Починить кран на кухне")).toBeInTheDocument();
    expect(screen.getByText("Открыто")).toBeInTheDocument();
    expect(screen.getByText("Откликов: 3")).toBeInTheDocument();
  });

  it("stores, reads, and clears tokens in authStorage", () => {
    authStorage.clear();
    expect(authStorage.getAccessToken()).toBeNull();
    expect(localStorage.getItem("exser_refresh_token")).toBeNull();

    authStorage.setTokens("access-123");
    expect(authStorage.getAccessToken()).toBe("access-123");
    expect(localStorage.getItem("exser_refresh_token")).toBeNull();

    authStorage.clear();
    expect(authStorage.getAccessToken()).toBeNull();
  });
});
