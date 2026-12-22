export type UserRole = "admin" | "doctor" | "patient";
export type Gender = "male" | "female" | "other" | "prefer_not_to_say";
export type AppointmentStatus = "scheduled" | "completed" | "cancelled" | "no_show";
export type InvoiceStatus = "pending" | "paid" | "cancelled";
export type PaymentMethod = "simulated_card" | "simulated_upi" | "simulated_bank" | "cash";
export type PaymentStatus = "pending" | "paid" | "cancelled";

export interface UserSummary {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  patient_id: number | null;
  doctor_id: number | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserSummary;
}

export interface Patient {
  id: number;
  patient_code: string;
  user_id: number | null;
  full_name: string;
  age: number;
  gender: Gender;
  email: string;
  phone: string;
  address: string;
  registration_date: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface DoctorAvailability {
  id: number;
  day_of_week: number;
  start_time: string;
  end_time: string;
  slot_duration_minutes: number;
  is_available: boolean;
}

export interface Doctor {
  id: number;
  doctor_code: string;
  user_id: number | null;
  full_name: string;
  specialization: string;
  email: string;
  phone: string;
  consultation_fee: string;
  experience_years: number;
  bio: string | null;
  is_active: boolean;
  availability_slots: DoctorAvailability[];
  created_at: string;
  updated_at: string;
}

export interface Appointment {
  id: number;
  appointment_code: string;
  patient_id: number;
  patient_name: string;
  doctor_id: number;
  doctor_name: string;
  doctor_specialization: string;
  appointment_date: string;
  start_time: string;
  end_time: string;
  status: AppointmentStatus;
  reason: string;
  notes: string | null;
  reminder_sent: boolean;
  cancellation_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface Payment {
  id: number;
  payment_reference: string;
  invoice_id: number;
  invoice_number: string;
  patient_name: string;
  amount_paid: string;
  payment_method: PaymentMethod;
  status: PaymentStatus;
  paid_at: string | null;
  notes: string | null;
  created_at: string;
}

export interface Invoice {
  id: number;
  invoice_number: string;
  appointment_id: number;
  appointment_code: string;
  patient_id: number;
  patient_name: string;
  doctor_name: string;
  amount: string;
  tax_amount: string;
  total_amount: string;
  paid_amount: string;
  status: InvoiceStatus;
  issued_date: string;
  due_date: string | null;
  description: string | null;
  payments: Payment[];
  created_at: string;
  updated_at: string;
}

export interface BillingSummary {
  total_billed: string;
  paid_amount: string;
  pending_amount: string;
  cancelled_amount: string;
  total_invoices: number;
  paid_count: number;
  pending_count: number;
  cancelled_count: number;
}

export interface ListResponse<T> {
  items: T[];
  total: number;
  skip: number;
  limit: number;
}

export interface DashboardKPIs {
  total_patients: number;
  total_doctors: number;
  total_appointments: number;
  scheduled_appointments: number;
  completed_appointments: number;
  cancelled_appointments: number;
  no_show_appointments: number;
  pending_payments_amount: string;
  pending_invoices_count: number;
  paid_revenue_amount: string;
}

export interface DashboardOverview {
  scope: string;
  kpis: DashboardKPIs;
  monthly_appointments: {
    month: string;
    total: number;
    completed: number;
    cancelled: number;
    no_show: number;
    scheduled: number;
  }[];
  status_distribution: { status: string; count: number }[];
  monthly_revenue: { month: string; paid: string; pending: string }[];
  no_show_trends: {
    month: string;
    total: number;
    no_show_count: number;
    no_show_rate: number;
  }[];
}
