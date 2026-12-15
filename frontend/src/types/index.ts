export type UserRole = "USER" | "ADMIN";
export type ProviderType = "user" | "company";
export type ServiceSortBy = "price_asc" | "price_desc" | "rating_desc" | "newest";
export type TaskStatus = "OPEN" | "ASSIGNED" | "COMPLETED" | "CANCELLED";
export type ApplicationStatus = "PENDING" | "ACCEPTED" | "REJECTED";
export type OrderStatus =
  | "CREATED"
  | "CONFIRMED"
  | "IN_PROGRESS"
  | "COMPLETED"
  | "CANCELLED"
  | "DISPUTED";
export type ReportTargetType = "USER" | "COMPANY" | "SERVICE" | "TASK";
export type ReportStatus = "OPEN" | "REVIEWED" | "RESOLVED" | "DISMISSED";

export interface ApiErrorPayload {
  detail: string;
  code: string;
}

export interface ProfilePrivate {
  id: number;
  user_id: number;
  full_name: string;
  bio: string | null;
  district: string | null;
  skills: string[];
  phone: string | null;
  is_provider: boolean;
  is_available: boolean;
  rating: number;
  reviews_count: number;
  latitude: number | null;
  longitude: number | null;
}

export interface UserMe {
  can_moderate_disputes?: boolean;
  id: number;
  email: string;
  role: UserRole;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
  profile: ProfilePrivate;
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: UserMe;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface Category {
  id: number;
  slug: string;
  name: string;
  description: string | null;
}

export interface ServiceSummary {
  id: number;
  category_id: number;
  title: string;
  description: string;
  price_min: number;
  price_max: number | null;
  duration_minutes: number | null;
  district: string | null;
  is_available: boolean;
  created_at: string;
}

export interface PublicUserProfile {
  id: number;
  full_name: string;
  bio: string | null;
  district: string | null;
  skills: string[];
  is_provider: boolean;
  is_available: boolean;
  rating: number;
  reviews_count: number;
  is_verified: boolean;
  created_at: string;
  services: ServiceSummary[];
}

export interface Company {
  id: number;
  owner_id: number;
  name: string;
  description: string | null;
  district: string | null;
  inn_or_requisites?: string | null;
  is_verified: boolean;
  rating: number;
  reviews_count: number;
  created_at: string;
}

export interface CompanyDetail extends Company {
  services: ServiceSummary[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ServiceProviderSummary {
  type: ProviderType;
  id: number;
  name: string;
  district: string | null;
  rating: number;
  reviews_count: number;
  is_verified: boolean;
}

export interface ServiceItem {
  distance_km?: number | null;
  id: number;
  category_id: number;
  category: Category;
  provider_user_id: number | null;
  company_id: number | null;
  provider: ServiceProviderSummary;
  title: string;
  description: string;
  price_min: number;
  price_max: number | null;
  duration_minutes: number | null;
  district: string | null;
  latitude: number | null;
  longitude: number | null;
  is_available: boolean;
  created_at: string;
  updated_at: string;
}

export interface TaskCustomerSummary {
  id: number;
  full_name: string;
  district: string | null;
  is_verified: boolean;
}

export interface TaskItem {
  photo_ids?: number[];
  id: number;
  customer_id: number;
  customer: TaskCustomerSummary;
  category_id: number;
  category: Category;
  title: string;
  description: string;
  budget: number | null;
  district: string | null;
  scheduled_date: string | null;
  status: TaskStatus;
  applications_count: number;
  created_at: string;
  updated_at: string;
}

export interface ApplicantSummary {
  type: ProviderType;
  id: number;
  name: string;
  district: string | null;
  rating: number;
  reviews_count: number;
  is_verified: boolean;
}

export interface ApplicationItem {
  id: number;
  task_id: number;
  applicant_user_id: number | null;
  company_id: number | null;
  applicant: ApplicantSummary;
  proposed_price: number;
  message: string;
  status: ApplicationStatus;
  created_at: string;
}

export interface OrderPartySummary {
  type: ProviderType;
  id: number;
  name: string;
  district: string | null;
}

export interface OrderItem {
  base_price?:number;
  discount_pct?:number;
  assigned_id?:number;
  work_submitted_at?: string | null;
  dispute_id?: number | null;
  provider_actor_id?: number | null;
  id: number;
  customer_id: number;
  customer: OrderPartySummary;
  provider_user_id: number | null;
  company_id: number | null;
  provider: OrderPartySummary;
  service_id: number | null;
  task_id: number | null;
  title: string;
  description: string;
  price: number;
  scheduled_at: string | null;
  status: OrderStatus;
  created_at: string;
  updated_at: string;
}

export interface AcceptApplicationResponse {
  application: ApplicationItem;
  order: OrderItem;
}

export interface ReviewItem {
  id: number;
  order_id: number;
  author_id: number;
  author_name: string;
  target_user_id: number | null;
  target_company_id: number | null;
  rating: number;
  comment: string | null;
  created_at: string;
}

export interface ReportItem {
  id: number;
  reporter_id: number;
  target_type: ReportTargetType;
  target_id: number;
  reason: string;
  status: ReportStatus;
  created_at: string;
}

export interface AITaskDraftResponse {
  title: string;
  description: string;
  category_slug: string;
  category_id: number | null;
  estimated_budget: number;
  checklist: string[];
  provider: string;
}

export type ChatContext =
  | { service_id: number }
  | { order_id: number }
  | { application_id: number };

export interface ChatMessage {
  has_photo?: boolean;
  id: number;
  chat_id: number;
  sender_id: number;
  body: string;
  created_at: string;
}

export interface ChatItem {
  unread_count?: number;
  id: number;
  title: string;
  peer: { id: number; name: string };
  service_id: number | null;
  order_id: number | null;
  application_id: number | null;
  last_message: ChatMessage | null;
  updated_at: string;
}

export interface ChatMessagePage {
  items: ChatMessage[];
  has_more: boolean;
}


export type FavoriteKind = "service" | "provider" | "company";

export interface FavoriteItem {
  kind: FavoriteKind;
  target_id: number;
  title: string;
}

export interface AvailabilitySlot {
  price?:number;
  company_id?:number|null;
  service_id?:number|null;
  expires_at?:string|null;
  discount_pct?:number;
  id: number;
  starts_at: string;
  ends_at: string;
  booked: boolean;
}


export type DisputeStatus = "OPEN" | "NEEDS_INFO" | "RESOLVED";
export type DisputeOutcome = "FULL" | "PARTIAL" | "REJECTED";
export type DisputeActor = "customer" | "provider" | "moderator";

export interface DisputeSummary {
  id: number;
  order_id: number;
  title: string;
  status: DisputeStatus;
  created_at: string;
  updated_at: string;
}

export interface DisputeDetail extends DisputeSummary {
  order: OrderItem;
  viewer: DisputeActor;
  entries: {
    id: number;
    author_kind: DisputeActor;
    body: string;
    created_at: string;
    photo_ids: number[];
  }[];
  outcome: DisputeOutcome | null;
  recommended_amount: number | null;
  decision_reason: string | null;
  decided_at: string | null;
}
