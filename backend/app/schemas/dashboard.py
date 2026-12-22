"""Pydantic schemas for live database dashboard KPIs and charts."""

from decimal import Decimal

from pydantic import BaseModel


class DashboardKPIs(BaseModel):
    total_patients: int
    total_doctors: int
    total_appointments: int
    scheduled_appointments: int
    completed_appointments: int
    cancelled_appointments: int
    no_show_appointments: int
    pending_payments_amount: Decimal
    pending_invoices_count: int
    paid_revenue_amount: Decimal


class MonthlyAppointmentPoint(BaseModel):
    month: str
    total: int
    completed: int
    cancelled: int
    no_show: int
    scheduled: int


class StatusDistributionPoint(BaseModel):
    status: str
    count: int


class MonthlyRevenuePoint(BaseModel):
    month: str
    paid: Decimal
    pending: Decimal


class NoShowTrendPoint(BaseModel):
    month: str
    total: int
    no_show_count: int
    no_show_rate: float


class DashboardOverviewResponse(BaseModel):
    scope: str
    kpis: DashboardKPIs
    monthly_appointments: list[MonthlyAppointmentPoint]
    status_distribution: list[StatusDistributionPoint]
    monthly_revenue: list[MonthlyRevenuePoint]
    no_show_trends: list[NoShowTrendPoint]
