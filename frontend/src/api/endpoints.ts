import { apiRequest } from "./client";
import type {
  AITaskDraftResponse,
  AcceptApplicationResponse,
  ApplicationItem,
  AuthResponse,
  AvailabilitySlot,
  Category,
  ChatContext,
  ChatItem,
  ChatMessage,
  ChatMessagePage,
  Company,
  CompanyDetail,
  DisputeDetail,
  DisputeOutcome,
  DisputeSummary,
  FavoriteItem,
  FavoriteKind,
  OrderItem,
  OrderStatus,
  PaginatedResponse,
  ProviderType,
  PublicUserProfile,
  ReportItem,
  ReportStatus,
  ReportTargetType,
  ReviewItem,
  ServiceItem,
  ServiceSortBy,
  TaskItem,
  TaskStatus,
  UserMe,
} from "../types";

export const api = {
  // Private conversations. The server resolves the participants from the context.
  openChat: (context: ChatContext) =>
    apiRequest<ChatItem>("/chats", { method: "POST", body: context, auth: true }),

  getChats: (page = 1, signal?: AbortSignal) =>
    apiRequest<PaginatedResponse<ChatItem>>("/chats", { params: { page }, auth: true, signal }),

  getChat: (chatId: number, signal?: AbortSignal) =>
    apiRequest<ChatItem>(`/chats/${chatId}`, { auth: true, signal }),

  getMessages: (
    chatId: number,
    params?: { before_id?: number; after_id?: number },
    signal?: AbortSignal
  ) => apiRequest<ChatMessagePage>(`/chats/${chatId}/messages`, { params, auth: true, signal }),

  getUnreadCount: (signal?: AbortSignal) =>
    apiRequest<{ unread_count: number }>("/chats/unread", { auth: true, signal }),

  markChatRead: (chatId: number, messageId: number, signal?: AbortSignal) =>
    apiRequest<void>(`/chats/${chatId}/read`, {
      method: "PUT", auth: true, body: { message_id: messageId }, signal,
    }),

  sendMessage: (chatId: number, body: string, photo?: string) =>
    apiRequest<ChatMessage>(`/chats/${chatId}/messages`, {
      method: "POST",
      body: { body, photo },
      auth: true,
    }),

  getFavorites: (signal?: AbortSignal) =>
    apiRequest<FavoriteItem[]>("/favorites", { auth: true, signal }),

  setFavorite: (kind: FavoriteKind, id: number, saved: boolean) =>
    apiRequest<void>(`/favorites/${kind}/${id}`, { method: saved ? "PUT" : "DELETE", auth: true }),

  getServiceSlots: (serviceId: number, signal?: AbortSignal) =>
    apiRequest<AvailabilitySlot[]>(`/availability/services/${serviceId}`, { signal }),

  getMySlots: (signal?: AbortSignal) =>
    apiRequest<AvailabilitySlot[]>("/availability/me", { auth: true, signal }),

  addSlot: (starts_at: string, ends_at: string, extra:Partial<AvailabilitySlot>={}) =>
    apiRequest<AvailabilitySlot>("/availability/me", { method: "POST", auth: true, body: { starts_at, ends_at,...extra } }),

  removeSlot: (id: number) =>
    apiRequest<void>(`/availability/me/${id}`, { method: "DELETE", auth: true }),

  activateDisputeModerator: (code: string) =>
    apiRequest<void>("/disputes/activate-moderator", { method: "POST", auth: true, body: { code } }),

  // Order disputes
  getOrder: (id: number, signal?: AbortSignal) =>
    apiRequest<OrderItem>(`/orders/${id}`, { auth: true, signal }),

  submitWork: (id: number) =>
    apiRequest<OrderItem>(`/orders/${id}/submit-work`, { method: "POST", auth: true }),

  getDispute: (orderId: number, signal?: AbortSignal) =>
    apiRequest<DisputeDetail | null>(`/disputes/${orderId}`, { auth: true, signal }),

  getDisputes: (resolved: boolean, page: number, signal?: AbortSignal) =>
    apiRequest<DisputeSummary[]>("/disputes", { auth: true, params: { resolved, page }, signal }),

  openDispute: (orderId: number, body: string, photos: string[]) =>
    apiRequest<DisputeDetail>(`/disputes/${orderId}`, {
      method: "POST", auth: true, body: { body, photos },
    }),

  replyToDispute: (orderId: number, body: string, photos: string[]) =>
    apiRequest<DisputeDetail>(`/disputes/${orderId}/reply`, {
      method: "POST", auth: true, body: { body, photos },
    }),

  requestDisputeInfo: (orderId: number, reason: string) =>
    apiRequest<DisputeDetail>(`/disputes/${orderId}/request-info`, {
      method: "POST", auth: true, body: { reason },
    }),

  decideDispute: (orderId: number, payload: { outcome: DisputeOutcome; reason: string; amount?: number }) =>
    apiRequest<DisputeDetail>(`/disputes/${orderId}/decision`, {
      method: "POST", auth: true, body: payload,
    }),

  // Auth
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    district?: string;
    is_provider?: boolean;
  }) => apiRequest<AuthResponse>("/auth/register", { method: "POST", body: payload }),

  login: (payload: { email: string; password: string }) =>
    apiRequest<AuthResponse>("/auth/login", { method: "POST", body: payload }),

  // Users
  getMe: () => apiRequest<UserMe>("/users/me", { auth: true }),

  updateMe: (payload: {
    full_name?: string;
    bio?: string | null;
    district?: string | null;
    skills?: string[];
    phone?: string | null;
    is_provider?: boolean;
    is_available?: boolean;
  }) => apiRequest<UserMe>("/users/me", { method: "PATCH", body: payload, auth: true }),

  getPublicUser: (userId: number) => apiRequest<PublicUserProfile>(`/users/${userId}`),

  // Categories
  getCategories: () => apiRequest<Category[]>("/categories"),

  // Companies
  getCompanies: (params?: { q?: string; district?: string; owner_id?: number; page?: number; page_size?: number }) =>
    apiRequest<PaginatedResponse<Company>>("/companies", { params }),

  getCompany: (companyId: number) => apiRequest<CompanyDetail>(`/companies/${companyId}`),

  createCompany: (payload: {
    name: string;
    description?: string;
    district?: string;
    inn_or_requisites?: string;
  }) => apiRequest<Company>("/companies", { method: "POST", body: payload, auth: true }),

  updateCompany: (
    companyId: number,
    payload: {
      name?: string;
      description?: string;
      district?: string;
      inn_or_requisites?: string;
    }
  ) => apiRequest<Company>(`/companies/${companyId}`, { method: "PATCH", body: payload, auth: true }),

  // Services
  getServices: (params?: {
    q?: string;
    category_id?: number;
    min_price?: number;
    max_price?: number;
    min_rating?: number;
    provider_type?: ProviderType;
    district?: string;
    is_available?: boolean;
    provider_user_id?: number;
    company_id?: number;
    sort_by?: ServiceSortBy;
    near_lat?: number;
    near_lon?: number;
    radius_km?: number;
    page?: number;
    page_size?: number;
  }, signal?: AbortSignal) => apiRequest<PaginatedResponse<ServiceItem>>("/services", { params, signal }),

  getService: (serviceId: number) => apiRequest<ServiceItem>(`/services/${serviceId}`),

  createService: (payload: {
    category_id: number;
    company_id?: number | null;
    title: string;
    description: string;
    price_min: number;
    price_max?: number | null;
    duration_minutes?: number | null;
    district?: string | null;
    latitude?: number | null;
    longitude?: number | null;
    is_available?: boolean;
  }) => apiRequest<ServiceItem>("/services", { method: "POST", body: payload, auth: true }),

  updateServiceLocation: (id: number, latitude: number | null, longitude: number | null) =>
    apiRequest<ServiceItem>(`/services/${id}`, { method: "PATCH", auth: true, body: { latitude, longitude } }),

  deleteService: (serviceId: number) =>
    apiRequest<void>(`/services/${serviceId}`, { method: "DELETE", auth: true }),

  // Tasks
  getTasks: (params?: {
    q?: string;
    category_id?: number;
    district?: string;
    status?: TaskStatus;
    customer_id?: number;
    page?: number;
    page_size?: number;
  }) => apiRequest<PaginatedResponse<TaskItem>>("/tasks", { params }),

  getTask: (taskId: number) => apiRequest<TaskItem>(`/tasks/${taskId}`),

  createTask: (payload: {
    category_id: number;
    title: string;
    description: string;
    budget?: number | null;
    district?: string | null;
    scheduled_date?: string | null;
    photos?: string[];
  }) => apiRequest<TaskItem>("/tasks", { method: "POST", body: payload, auth: true }),

  deleteTask: (taskId: number) =>
    apiRequest<void>(`/tasks/${taskId}`, { method: "DELETE", auth: true }),

  // Applications
  getTaskApplications: (taskId: number) =>
    apiRequest<ApplicationItem[]>(`/tasks/${taskId}/applications`, { auth: true }),

  createApplication: (
    taskId: number,
    payload: { company_id?: number | null; proposed_price: number; message: string }
  ) =>
    apiRequest<ApplicationItem>(`/tasks/${taskId}/applications`, {
      method: "POST",
      body: payload,
      auth: true,
    }),

  acceptApplication: (applicationId: number) =>
    apiRequest<AcceptApplicationResponse>(`/applications/${applicationId}/accept`, {
      method: "POST",
      auth: true,
    }),

  // Orders
  createOrder: (payload: { service_id: number; scheduled_at?: string | null; expected_price?:number; availability_slot_id?: number; comment?: string }) =>
    apiRequest<OrderItem>("/orders", { method: "POST", body: payload, auth: true }),

  getMyOrders: (role: "customer" | "provider" | "all" = "all",offset=0) =>
    apiRequest<OrderItem[]>("/orders/me", { params: { role,offset,limit:21 }, auth: true }),

  updateOrderStatus: (orderId: number, status: OrderStatus) =>
    apiRequest<OrderItem>(`/orders/${orderId}/status`, {
      method: "PATCH",
      body: { status },
      auth: true,
    }),

  // Reviews
  getReviews: (params?: { target_user_id?: number; target_company_id?: number; order_id?: number }) =>
    apiRequest<ReviewItem[]>("/reviews", { params }),

  createReview: (payload: { order_id: number; rating: number; comment?: string }) =>
    apiRequest<ReviewItem>("/reviews", { method: "POST", body: payload, auth: true }),

  // Reports
  createReport: (payload: { target_type: ReportTargetType; target_id: number; reason: string }) =>
    apiRequest<ReportItem>("/reports", { method: "POST", body: payload, auth: true }),

  getReports: (status?: ReportStatus) =>
    apiRequest<ReportItem[]>("/reports", { params: { status }, auth: true }),

  updateReportStatus: (reportId: number, status: ReportStatus) =>
    apiRequest<ReportItem>(`/reports/${reportId}`, {
      method: "PATCH",
      body: { status },
      auth: true,
    }),

  // AI
  generateTaskDraft: (prompt: string) =>
    apiRequest<AITaskDraftResponse>("/ai/generate-task", {
      method: "POST",
      body: { prompt },
      auth: true,
    }),
};
