import { api } from "./api";
import type {
  Appointment,
  AppointmentStatus,
  BillingSummary,
  DashboardOverview,
  Doctor,
  Gender,
  Invoice,
  InvoiceStatus,
  ListResponse,
  Patient,
  Payment,
  PaymentMethod,
  TokenResponse,
  UserSummary,
} from "../types";

export const authApi = {
  login: async (email: string, password: string) => {
    const { data } = await api.post<TokenResponse>("/auth/login", { email, password });
    return data;
  },
  register: async (payload: {
    full_name: string;
    email: string;
    password: string;
    age: number;
    gender: Gender;
    phone: string;
    address: string;
  }) => {
    const { data } = await api.post<TokenResponse>("/auth/register", payload);
    return data;
  },
  me: async () => {
    const { data } = await api.get<UserSummary>("/auth/me");
    return data;
  },
  logout: async () => {
    await api.post("/auth/logout");
  },
};

export const dashboardApi = {
  overview: async () => {
    const { data } = await api.get<DashboardOverview>("/dashboard/overview");
    return data;
  },
};

export const patientsApi = {
  list: async (params?: { search?: string; include_inactive?: boolean; skip?: number; limit?: number }) => {
    const { data } = await api.get<ListResponse<Patient>>("/patients", { params });
    return data;
  },
  me: async () => {
    const { data } = await api.get<Patient>("/patients/me");
    return data;
  },
  create: async (payload: {
    full_name: string;
    age: number;
    gender: Gender;
    email: string;
    phone: string;
    address: string;
    password?: string;
  }) => {
    const { data } = await api.post<Patient>("/patients", payload);
    return data;
  },
  update: async (id: number, payload: Partial<Pick<Patient, "full_name" | "age" | "gender" | "phone" | "address" | "is_active">>) => {
    const { data } = await api.put<Patient>(`/patients/${id}`, payload);
    return data;
  },
  deactivate: async (id: number) => {
    const { data } = await api.delete<Patient>(`/patients/${id}`);
    return data;
  },
};

export const doctorsApi = {
  list: async (params?: { search?: string; specialization?: string; include_inactive?: boolean; skip?: number; limit?: number }) => {
    const { data } = await api.get<ListResponse<Doctor>>("/doctors", { params });
    return data;
  },
  create: async (payload: {
    full_name: string;
    specialization: string;
    email: string;
    phone: string;
    consultation_fee: number;
    experience_years: number;
    bio?: string;
  }) => {
    const { data } = await api.post<Doctor>("/doctors", payload);
    return data;
  },
  deactivate: async (id: number) => {
    const { data } = await api.delete<Doctor>(`/doctors/${id}`);
    return data;
  },
};

export const appointmentsApi = {
  list: async (params?: {
    doctor_id?: number;
    patient_id?: number;
    status?: AppointmentStatus;
    appointment_date?: string;
    search?: string;
    skip?: number;
    limit?: number;
  }) => {
    const { data } = await api.get<ListResponse<Appointment>>("/appointments", { params });
    return data;
  },
  book: async (payload: {
    patient_id?: number;
    doctor_id: number;
    appointment_date: string;
    start_time: string;
    duration_minutes?: number;
    reason: string;
    notes?: string;
  }) => {
    const { data } = await api.post<Appointment>("/appointments", payload);
    return data;
  },
  cancel: async (id: number, cancellation_reason = "Cancelled from dashboard") => {
    const { data } = await api.post<Appointment>(`/appointments/${id}/cancel`, { cancellation_reason });
    return data;
  },
  updateStatus: async (id: number, status: AppointmentStatus) => {
    const { data } = await api.patch<Appointment>(`/appointments/${id}/status`, { status });
    return data;
  },
};

export const billingApi = {
  summary: async () => {
    const { data } = await api.get<BillingSummary>("/invoices/summary");
    return data;
  },
  invoices: async (params?: { status?: InvoiceStatus; search?: string; skip?: number; limit?: number }) => {
    const { data } = await api.get<ListResponse<Invoice>>("/invoices", { params });
    return data;
  },
  createInvoice: async (payload: { appointment_id: number; tax_rate?: number; description?: string }) => {
    const { data } = await api.post<Invoice>("/invoices", payload);
    return data;
  },
  updateInvoiceStatus: async (id: number, status: InvoiceStatus) => {
    const { data } = await api.patch<Invoice>(`/invoices/${id}/status`, { status });
    return data;
  },
  payments: async (params?: { invoice_id?: number; skip?: number; limit?: number }) => {
    const { data } = await api.get<ListResponse<Payment>>("/payments", { params });
    return data;
  },
  recordPayment: async (payload: { invoice_id: number; amount_paid?: number; payment_method: PaymentMethod }) => {
    const { data } = await api.post<Payment>("/payments", payload);
    return data;
  },
};

export const mlApi = {
  predictNoShow: async (payload: {
    patient_age: number;
    previous_appointment_count: number;
    previous_no_show_count: number;
    days_between_booking_and_appointment: number;
    appointment_weekday: number;
    appointment_hour: number;
    reminder_sent: boolean;
  }) => {
    const { data } = await api.post<{
      prediction_id: number;
      predicted_label: string;
      no_show_probability: number;
      attended_probability: number;
      risk_band: string;
      top_features: { feature: string; importance: number }[];
      explanation: string;
      disclaimer: string;
    }>("/ml/no-show/predict", payload);
    return data;
  },
  predictPatientRisk: async (payload: {
    age: number;
    missed_appointments_last_year: number;
    pending_invoices_count: number;
    avg_days_since_last_visit: number;
    annual_visits: number;
    reminder_response_rate: number;
  }) => {
    const { data } = await api.post<{
      prediction_id: number;
      predicted_category: string;
      confidence: number;
      class_probabilities: Record<string, number>;
      important_features: { feature: string; importance: number }[];
      disclaimer: string;
    }>("/ml/patient-risk/predict", payload);
    return data;
  },
  metrics: async () => {
    const { data } = await api.get<{
      no_show: {
        accuracy: number;
        precision: number;
        recall: number;
        f1_score: number;
        roc_auc: number;
        confusion_matrix: number[][];
      } | null;
      patient_risk_demo: {
        accuracy: number;
        precision_macro: number;
        recall_macro: number;
        f1_macro: number;
        confusion_matrix: number[][];
      } | null;
    }>("/ml/metrics");
    return data;
  },
};

export interface PendingChatAction {
  tool_name: string;
  summary: string;
  arguments: Record<string, unknown>;
}

export const chatApi = {
  sendMessage: async (payload: {
    message: string;
    session_token?: string | null;
    confirm_action?: boolean;
    pending_action?: PendingChatAction | null;
  }) => {
    const { data } = await api.post<{
      session_token: string;
      reply: string;
      tool_used: string | null;
      requires_confirmation: boolean;
      pending_action: PendingChatAction | null;
      provider: string;
      disclaimer: string;
    }>("/chat/message", payload);
    return data;
  },
  sessions: async () => {
    const { data } = await api.get<
      { session_token: string; title: string; provider: string; updated_at: string }[]
    >("/chat/sessions");
    return data;
  },
};
