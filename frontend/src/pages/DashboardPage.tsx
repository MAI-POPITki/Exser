import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { apiRequest } from "../api/client";
import { api } from "../api/endpoints";
import { ChatStartButton } from "../components/ChatStartButton";
import { EmptyState } from "../components/EmptyState";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { ServiceLocationEditor } from "../components/ServiceLocationEditor";
import { Modal } from "../components/Modal";
import { useAuth } from "../context/AuthContext";
import type { Company, OrderItem, OrderStatus, ReportItem, ReportStatus, ServiceItem } from "../types";

type TabId = "profile" | "orders" | "services" | "moderation";

const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  CREATED: "Создан",
  CONFIRMED: "Подтверждён",
  IN_PROGRESS: "В работе",
  COMPLETED: "Завершён",
  CANCELLED: "Отменён",
  DISPUTED: "Спор",
};

export function DashboardPage() {
  const { user, refreshUser } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = (searchParams.get("tab") as TabId) || "profile";

  // Profile form state
  const [fullName, setFullName] = useState(user?.profile.full_name || "");
  const [bio, setBio] = useState(user?.profile.bio || "");
  const [district, setDistrict] = useState(user?.profile.district || "");
  const [skillsText, setSkillsText] = useState((user?.profile.skills || []).join(", "));
  const [phone, setPhone] = useState(user?.profile.phone || "");
  const [isProvider, setIsProvider] = useState(user?.profile.is_provider || false);
  const [isAvailable, setIsAvailable] = useState(user?.profile.is_available ?? true);
  const [profileMsg, setProfileMsg] = useState<string | null>(null);

  // Orders state
  const [offset,setOffset]=useState(0);
  const [ordersRole, setOrdersRole] = useState<"all" | "customer" | "provider">("all");
  const [orders, setOrders] = useState<OrderItem[]>([]);
  const [ordersLoading, setOrdersLoading] = useState(false);
  const [ordersError, setOrdersError] = useState<string | null>(null);

  // Review modal state
  const [reviewOrder, setReviewOrder] = useState<OrderItem | null>(null);
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewComment, setReviewComment] = useState("");
  const [reviewError, setReviewError] = useState<string | null>(null);

  // My companies & services state
  const [companies, setCompanies] = useState<Company[]>([]);
  const [myServices, setMyServices] = useState<ServiceItem[]>([]);
  const [compName, setCompName] = useState("");
  const [compDesc, setCompDesc] = useState("");
  const [compDistrict, setCompDistrict] = useState("");
  const [compInn, setCompInn] = useState("");
  const [compMsg, setCompMsg] = useState<string | null>(null);

  // Admin moderation state
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [reportsLoading, setReportsLoading] = useState(false);

  const setTab = (next: TabId) => setSearchParams({ tab: next });

  useEffect(() => {
    if (user) {
      setFullName(user.profile.full_name);
      setBio(user.profile.bio || "");
      setDistrict(user.profile.district || "");
      setSkillsText((user.profile.skills || []).join(", "));
      setPhone(user.profile.phone || "");
      setIsProvider(user.profile.is_provider);
      setIsAvailable(user.profile.is_available);
    }
  }, [user]);

  const loadOrders = async () => {
    setOrdersLoading(true);
    setOrdersError(null);
    try {
      const data = await api.getMyOrders(ordersRole,offset);
      setOrders(data);
    } catch (err) {
      setOrdersError(err instanceof Error ? err.message : "Не удалось загрузить заказы");
    } finally {
      setOrdersLoading(false);
    }
  };

  const loadMyBusiness = async () => {
    if (!user) return;
    const [compsRes, userSvcsRes] = await Promise.all([
      api.getCompanies({ owner_id: user.id, page_size: 50 }),
      apiRequest<ServiceItem[]>("/team/owned",{auth:true}),
    ]);
    setCompanies(compsRes.items);
    setMyServices(userSvcsRes);
  };

  const loadReports = async () => {
    if (user?.role !== "ADMIN") return;
    setReportsLoading(true);
    try {
      const data = await api.getReports();
      setReports(data);
    } finally {
      setReportsLoading(false);
    }
  };

  useEffect(() => {
    if (tab === "orders") void loadOrders();
    if (tab === "services") void loadMyBusiness();
    if (tab === "moderation") void loadReports();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, ordersRole, user?.id,offset]);

  const handleProfileSave = async (e: FormEvent) => {
    e.preventDefault();
    setProfileMsg(null);
    try {
      const skills = skillsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      await api.updateMe({
        full_name: fullName,
        bio: bio.trim() || null,
        district: district.trim() || null,
        skills,
        phone: phone.trim() || null,
        is_provider: isProvider,
        is_available: isAvailable,
      });
      await refreshUser();
      setProfileMsg("Профиль успешно сохранён.");
    } catch (err) {
      setProfileMsg(err instanceof Error ? err.message : "Ошибка сохранения профиля");
    }
  };

  const handleStatusChange = async (orderId: number, status: OrderStatus) => {
    setOrdersError(null);
    try {
      await api.updateOrderStatus(orderId, status);
      await loadOrders();
    } catch (err) {
      setOrdersError(err instanceof Error ? err.message : "Не удалось сменить статус");
    }
  };

  const handleSubmitWork = async (orderId: number) => {
    setOrdersError(null);
    try {
      await api.submitWork(orderId);
      await loadOrders();
    } catch (err) {
      setOrdersError(err instanceof Error ? err.message : "Не удалось передать работу на проверку");
    }
  };

  const handleReviewSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!reviewOrder) return;
    setReviewError(null);
    try {
      await api.createReview({
        order_id: reviewOrder.id,
        rating: reviewRating,
        comment: reviewComment.trim() || undefined,
      });
      setReviewOrder(null);
      setReviewComment("");
      setReviewRating(5);
    } catch (err) {
      setReviewError(err instanceof Error ? err.message : "Не удалось сохранить отзыв");
    }
  };

  const handleCreateCompany = async (e: FormEvent) => {
    e.preventDefault();
    setCompMsg(null);
    try {
      await api.createCompany({
        name: compName,
        description: compDesc.trim() || undefined,
        district: compDistrict.trim() || undefined,
        inn_or_requisites: compInn.trim() || undefined,
      });
      setCompName("");
      setCompDesc("");
      setCompDistrict("");
      setCompInn("");
      setCompMsg("Компания создана!");
      await loadMyBusiness();
    } catch (err) {
      setCompMsg(err instanceof Error ? err.message : "Ошибка создания компании");
    }
  };

  const handleDeleteService = async (serviceId: number) => {
    await api.deleteService(serviceId);
    await loadMyBusiness();
  };

  const handleReportStatus = async (reportId: number, status: ReportStatus) => {
    await api.updateReportStatus(reportId, status);
    await loadReports();
  };

  if (!user) return null;

  const isOrderProvider = (order: OrderItem) => (order.provider_actor_id ?? order.provider_user_id) === user.id;

  const getAllowedActions = (order: OrderItem): { label: string; next: OrderStatus; style: string }[] => {
    const isCustomer = order.customer_id === user.id;
    const isProvider = isOrderProvider(order);
    const isAdmin = user.role === "ADMIN";
    const actions: { label: string; next: OrderStatus; style: string }[] = [];

    if (order.status === "CREATED") {
      if (isProvider) actions.push({ label: "Подтвердить", next: "CONFIRMED", style: "bg-brand-600 text-white" });
      if (isCustomer || isProvider) actions.push({ label: "Отменить", next: "CANCELLED", style: "border border-slate-300 text-slate-700" });
    } else if (order.status === "CONFIRMED") {
      if (isProvider) actions.push({ label: "Начать работу", next: "IN_PROGRESS", style: "bg-brand-600 text-white" });
      if (isCustomer || isProvider) actions.push({ label: "Отменить", next: "CANCELLED", style: "border border-slate-300 text-slate-700" });
    } else if (order.status === "IN_PROGRESS") {
      if (isCustomer && order.work_submitted_at) actions.push({ label: "Принять работу", next: "COMPLETED", style: "bg-emerald-600 text-white" });
    } else if (order.status === "DISPUTED" && isAdmin && !order.dispute_id) {
      actions.push({ label: "Завершить (Админ)", next: "COMPLETED", style: "bg-emerald-600 text-white" });
      actions.push({ label: "Отменить (Админ)", next: "CANCELLED", style: "bg-red-600 text-white" });
    }
    return actions;
  };

  const tabBtn = (id: TabId, label: string) => (
    <button
      type="button"
      onClick={() => setTab(id)}
      className={`rounded-xl px-4 py-2.5 text-sm font-semibold transition ${
        tab === id
          ? "bg-brand-600 text-white"
          : "bg-white text-slate-700 hover:bg-slate-100 border border-slate-200"
      }`}
    >
      {label}
    </button>
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">Личный кабинет</h1>
        <p className="mt-1 text-sm text-slate-600">
          {user.profile.full_name} · ID {user.id} ({user.email})
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {tabBtn("profile", "Профиль")}
        <Link className="px-3 py-2 text-sm text-brand-700" to="/team">Команда</Link>
        <Link className="px-3 py-2 text-sm text-brand-700" to="/deals?tab=move">Предложения переноса</Link>
        <Link className="px-3 py-2 text-sm text-brand-700" to="/together">Together</Link>
        {tabBtn("orders", "Мои заказы")}
        {tabBtn("services", "Мои услуги и компания")}
        <Link to="/availability" className="rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-100">
          Календарь исполнителя
        </Link>
        {user.role === "ADMIN" && tabBtn("moderation", "Модерация")}
        {user.can_moderate_disputes && (
          <Link to="/moderation/disputes" className="rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-100">
            Разбор споров
          </Link>
        )}
      </div>

      {/* TAB 1: Profile */}
      {tab === "profile" && (
        <form
          onSubmit={handleProfileSave}
          className="max-w-2xl space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <h2 className="text-xl font-bold text-slate-900">Редактирование профиля</h2>

          <div>
            <label className="block text-sm font-medium text-slate-700">Имя и фамилия</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700">О себе</label>
            <textarea
              rows={3}
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-slate-700">Район</label>
              <input
                type="text"
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700">
                Телефон (приватный, не виден в каталоге)
              </label>
              <input
                type="text"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700">
              Навыки (через запятую)
            </label>
            <input
              type="text"
              value={skillsText}
              onChange={(e) => setSkillsText(e.target.value)}
              placeholder="сантехника, клининг, сборка мебели"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex flex-wrap gap-6 pt-1">
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={isProvider}
                onChange={(e) => setIsProvider(e.target.checked)}
                className="h-4 w-4"
              />
              Статус исполнителя
            </label>
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={isAvailable}
                onChange={(e) => setIsAvailable(e.target.checked)}
                className="h-4 w-4"
              />
              Доступен для новых заказов
            </label>
          </div>

          {profileMsg && <p className="text-sm font-medium text-brand-700">{profileMsg}</p>}

          <button
            type="submit"
            className="rounded-xl bg-brand-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"
          >
            Сохранить профиль
          </button>
        </form>
      )}

      {/* TAB 2: Orders */}
      {tab === "orders" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            {(["all", "customer", "provider"] as const).map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => {setOffset(0);setOrdersRole(r)}}
                className={`rounded-lg px-3.5 py-1.5 text-sm font-medium ${
                  ordersRole === r
                    ? "bg-slate-900 text-white"
                    : "border border-slate-300 bg-white text-slate-700"
                }`}
              >
                {r === "all" ? "Все заказы" : r === "customer" ? "Как заказчик" : "Как исполнитель"}
              </button>
            ))}
          </div>

          {ordersError && (
            <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{ordersError}</p>
          )}

          {ordersLoading ? (
            <LoadingSpinner />
          ) : orders.length === 0 ? (
            <EmptyState
              title="Заказов пока нет"
              description="Закажите услугу в каталоге или откликнитесь на открытое задание."
            />
          ) : (
            <div className="space-y-4">
              <div className="flex gap-4 text-sm text-brand-700">
                {offset>0 && <button onClick={()=>setOffset(offset-20)}>← Назад</button>}
                {orders.length>20 && <button onClick={()=>setOffset(offset+20)}>Далее →</button>}
              </div>
              {orders.slice(0,20).map((order) => {
                const actions = getAllowedActions(order);
                const canOpenDispute = order.customer_id === user.id && ["IN_PROGRESS", "COMPLETED", "DISPUTED"].includes(order.status);
                return (
                  <div
                    key={order.id}
                    className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <span className="rounded-full bg-brand-50 px-2.5 py-1 text-xs font-semibold text-brand-700">
                          {order.work_submitted_at && order.status === "IN_PROGRESS"
                            ? "Ожидает приёмки"
                            : ORDER_STATUS_LABELS[order.status]}
                        </span>
                        <h3 className="mt-2 text-lg font-bold text-slate-900">№{order.id} · {order.title}</h3>
                        {order.scheduled_at && <time dateTime={order.scheduled_at} className="text-sm text-brand-700">{new Date(order.scheduled_at).toLocaleString("ru-RU")}</time>}
                        {order.assigned_id && <span className="ml-2 text-sm">Мастер №{order.assigned_id}</span>}
                        <p className="mt-1 text-sm text-slate-600">
                          Заказчик: {order.customer.name} • Исполнитель: {order.provider.name}
                        </p>
                      </div>
                      <p className="text-lg font-bold text-slate-900">
                        {!!order.discount_pct && <small className="block text-emerald-700">FreeSlot −{order.discount_pct}% · было {order.base_price} ₽</small>}
                        {order.price.toLocaleString("ru-RU")} ₽
                      </p>
                    </div>

                    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
                      <ChatStartButton context={{ order_id: order.id }} />
                      {isOrderProvider(order) && order.status === "IN_PROGRESS" && !order.work_submitted_at && (
                        <button type="button" onClick={() => void handleSubmitWork(order.id)}
                          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white">
                          Работа выполнена
                        </button>
                      )}
                      {(order.dispute_id || canOpenDispute) && (
                        <Link to={`/orders/${order.id}/dispute`} className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-900">
                          {order.dispute_id ? "Открыть обращение" : "Сообщить о проблеме"}
                        </Link>
                      )}
                      {actions.map((act) => (
                        <button
                          key={act.next}
                          type="button"
                          onClick={() => handleStatusChange(order.id, act.next)}
                          className={`rounded-lg px-4 py-2 text-xs font-semibold ${act.style}`}
                        >
                          {act.label}
                        </button>
                      ))}
                      {order.status === "COMPLETED" && (
                        <button
                          type="button"
                          onClick={() => {
                            setReviewError(null);
                            setReviewOrder(order);
                          }}
                          className="rounded-lg bg-amber-500 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-600"
                        >
                          Оставить отзыв
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* TAB 3: My Services & Company */}
      {tab === "services" && (
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold text-slate-900">Мои услуги ({myServices.length})</h2>
              <Link
                to="/services/new"
                className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
              >
                + Новая услуга
              </Link>
            </div>
            {myServices.length === 0 ? (
              <EmptyState title="У вас пока нет услуг" />
            ) : (
              <div className="space-y-3">
                {myServices.map((svc) => (
                  <div
                    key={svc.id}
                    className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
                  >
                    <div className="flex items-start justify-between gap-4">
                    <div>
                      <Link
                        to={`/services/${svc.id}`}
                        className="font-semibold text-slate-900 hover:text-brand-600"
                      >
                        {svc.title}
                      </Link>
                      <p className="text-xs text-slate-500">
                        {svc.price_min.toLocaleString("ru-RU")} ₽ • {svc.provider.name}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleDeleteService(svc.id)}
                      className="rounded-lg border border-red-200 px-3 py-1.5 text-xs font-medium text-red-700 hover:bg-red-50"
                    >
                      Удалить
                    </button>
                    </div>
                    <ServiceLocationEditor service={svc}
                      onSaved={(saved) => setMyServices((current) => current.map((item) => item.id === saved.id ? saved : item))} />
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="space-y-4">
            <h2 className="text-xl font-bold text-slate-900">Мои компании ({companies.length})</h2>
            {companies.map((c) => (
              <div
                key={c.id}
                className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <Link
                  to={`/companies/${c.id}`}
                  className="text-base font-bold text-slate-900 hover:text-brand-600"
                >
                  {c.name}
                </Link>
                {c.district && <p className="text-xs text-slate-500">Район: {c.district}</p>}
                {c.description && <p className="mt-1 text-sm text-slate-600">{c.description}</p>}
              </div>
            ))}

            <form
              onSubmit={handleCreateCompany}
              className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <h3 className="text-base font-bold text-slate-900">Создать новую компанию</h3>
              <input
                type="text"
                required
                minLength={2}
                value={compName}
                onChange={(e) => setCompName(e.target.value)}
                placeholder="Название компании"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <textarea
                rows={2}
                value={compDesc}
                onChange={(e) => setCompDesc(e.target.value)}
                placeholder="Описание деятельности"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="grid grid-cols-2 gap-3">
                <input
                  type="text"
                  value={compDistrict}
                  onChange={(e) => setCompDistrict(e.target.value)}
                  placeholder="Район"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  type="text"
                  value={compInn}
                  onChange={(e) => setCompInn(e.target.value)}
                  placeholder="ИНН / реквизиты"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              {compMsg && <p className="text-sm text-brand-700">{compMsg}</p>}
              <button
                type="submit"
                className="rounded-xl bg-slate-900 px-5 py-2 text-sm font-semibold text-white hover:bg-slate-800"
              >
                Создать компанию
              </button>
            </form>
          </div>
        </div>
      )}

      {/* TAB 4: Admin Moderation */}
      {tab === "moderation" && user.role === "ADMIN" && (
        <div className="space-y-4">
          <h2 className="text-xl font-bold text-slate-900">Жалобы и модерация</h2>
          {reportsLoading ? (
            <LoadingSpinner />
          ) : reports.length === 0 ? (
            <EmptyState title="Жалоб нет" />
          ) : (
            <div className="space-y-3">
              {reports.map((rep) => (
                <div
                  key={rep.id}
                  className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center"
                >
                  <div>
                    <p className="text-xs font-semibold text-slate-500">
                      #{rep.id} • {rep.target_type} #{rep.target_id} • Статус: {rep.status}
                    </p>
                    <p className="mt-1 text-sm text-slate-800">{rep.reason}</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {(["REVIEWED", "RESOLVED", "DISMISSED"] as ReportStatus[]).map((st) => (
                      <button
                        key={st}
                        type="button"
                        onClick={() => handleReportStatus(rep.id, st)}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        {st}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Review Modal */}
      <Modal
        open={reviewOrder !== null}
        title="Оставить отзыв по заказу"
        onClose={() => setReviewOrder(null)}
      >
        <form onSubmit={handleReviewSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-700">Оценка (1–5)</label>
            <select
              value={reviewRating}
              onChange={(e) => setReviewRating(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              {[5, 4, 3, 2, 1].map((n) => (
                <option key={n} value={n}>
                  {n} ★
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Комментарий</label>
            <textarea
              rows={3}
              value={reviewComment}
              onChange={(e) => setReviewComment(e.target.value)}
              placeholder="Поделитесь впечатлениями о работе..."
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          {reviewError && <p className="text-sm text-red-700">{reviewError}</p>}
          <div className="flex justify-end gap-3">
            <button
              type="button"
              onClick={() => setReviewOrder(null)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm"
            >
              Отмена
            </button>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-5 py-2 text-sm font-semibold text-white"
            >
              Отправить отзыв
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
