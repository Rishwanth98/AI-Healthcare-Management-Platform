"""Idempotent synthetic seed script for demonstration and development.

Run from backend/:
    python -m app.database.seed

All records use synthetic demonstration data only.
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import SessionLocal
from app.models import (
    Appointment,
    AppointmentStatus,
    AuditLog,
    Doctor,
    DoctorAvailability,
    Gender,
    Invoice,
    InvoiceStatus,
    Patient,
    Payment,
    PaymentMethod,
    PaymentStatus,
    User,
    UserRole,
    build_active_slot_key,
)

password_hash = PasswordHash.recommended()
DEMO_DOCTOR_PASSWORD = "DoctorDemo!123"
DEMO_PATIENT_PASSWORD = "PatientDemo!123"


def get_or_create_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    role: UserRole,
) -> tuple[User, bool]:
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        return existing, False
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=password_hash.hash(password),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user, True


def seed_database(db: Session) -> dict[str, int]:
    """Populate database with synthetic demo records without duplicating existing rows."""
    settings = get_settings()
    counts = {
        "users": 0,
        "doctors": 0,
        "availability": 0,
        "patients": 0,
        "appointments": 0,
        "invoices": 0,
        "payments": 0,
    }

    # 1. Admin account
    admin_user, created = get_or_create_user(
        db,
        email=settings.seed_admin_email,
        full_name=settings.seed_admin_name,
        password=settings.seed_admin_password,
        role=UserRole.ADMIN,
    )
    if created:
        counts["users"] += 1

    # 2. Synthetic doctors
    doctor_specs = [
        {
            "doctor_code": "DOC-1001",
            "full_name": "Dr. Aanya Sharma",
            "specialization": "Cardiology",
            "email": "aanya.sharma@healthcare.demo",
            "phone": "+91-90000-10001",
            "consultation_fee": Decimal("1200.00"),
            "experience_years": 12,
            "bio": "Synthetic cardiology specialist profile for platform demonstration.",
            "days": [0, 1, 2, 3, 4],
        },
        {
            "doctor_code": "DOC-1002",
            "full_name": "Dr. Rohan Mehta",
            "specialization": "General Medicine",
            "email": "rohan.mehta@healthcare.demo",
            "phone": "+91-90000-10002",
            "consultation_fee": Decimal("600.00"),
            "experience_years": 8,
            "bio": "Synthetic general medicine profile for routine outpatient scheduling.",
            "days": [0, 1, 2, 3, 4, 5],
        },
        {
            "doctor_code": "DOC-1003",
            "full_name": "Dr. Priya Nair",
            "specialization": "Pediatrics",
            "email": "priya.nair@healthcare.demo",
            "phone": "+91-90000-10003",
            "consultation_fee": Decimal("800.00"),
            "experience_years": 10,
            "bio": "Synthetic pediatrics profile for demonstration workflows.",
            "days": [0, 2, 4, 5],
        },
        {
            "doctor_code": "DOC-1004",
            "full_name": "Dr. Vikram Rao",
            "specialization": "Orthopedics",
            "email": "vikram.rao@healthcare.demo",
            "phone": "+91-90000-10004",
            "consultation_fee": Decimal("1000.00"),
            "experience_years": 14,
            "bio": "Synthetic orthopedics profile for demonstration workflows.",
            "days": [1, 3, 4],
        },
        {
            "doctor_code": "DOC-1005",
            "full_name": "Dr. Meera Iyer",
            "specialization": "Dermatology",
            "email": "meera.iyer@healthcare.demo",
            "phone": "+91-90000-10005",
            "consultation_fee": Decimal("900.00"),
            "experience_years": 7,
            "bio": "Synthetic dermatology profile for demonstration workflows.",
            "days": [0, 1, 3, 5],
        },
    ]

    doctors: list[Doctor] = []
    for spec in doctor_specs:
        user, user_created = get_or_create_user(
            db,
            email=spec["email"],
            full_name=spec["full_name"],
            password=DEMO_DOCTOR_PASSWORD,
            role=UserRole.DOCTOR,
        )
        if user_created:
            counts["users"] += 1

        doctor = db.scalar(select(Doctor).where(Doctor.doctor_code == spec["doctor_code"]))
        if not doctor:
            doctor = Doctor(
                doctor_code=spec["doctor_code"],
                user_id=user.id,
                full_name=spec["full_name"],
                specialization=spec["specialization"],
                email=spec["email"],
                phone=spec["phone"],
                consultation_fee=spec["consultation_fee"],
                experience_years=spec["experience_years"],
                bio=spec["bio"],
                is_active=True,
            )
            db.add(doctor)
            db.flush()
            counts["doctors"] += 1
        doctors.append(doctor)

        for day in spec["days"]:
            exists_slot = db.scalar(
                select(DoctorAvailability).where(
                    DoctorAvailability.doctor_id == doctor.id,
                    DoctorAvailability.day_of_week == day,
                    DoctorAvailability.start_time == time(9, 0),
                )
            )
            if not exists_slot:
                db.add(
                    DoctorAvailability(
                        doctor_id=doctor.id,
                        day_of_week=day,
                        start_time=time(9, 0),
                        end_time=time(17, 0),
                        slot_duration_minutes=30,
                        is_available=True,
                    )
                )
                counts["availability"] += 1

    # 3. Synthetic patients
    patient_specs = [
        ("PAT-2001", "Arjun Verma", 29, Gender.MALE, "arjun.verma@example.demo", "+91-91000-20001", "12 MG Road, Bengaluru"),
        ("PAT-2002", "Kavya Reddy", 34, Gender.FEMALE, "kavya.reddy@example.demo", "+91-91000-20002", "45 Jubilee Hills, Hyderabad"),
        ("PAT-2003", "Siddharth Joshi", 46, Gender.MALE, "siddharth.joshi@example.demo", "+91-91000-20003", "8 FC Road, Pune"),
        ("PAT-2004", "Ananya Kulkarni", 24, Gender.FEMALE, "ananya.kulkarni@example.demo", "+91-91000-20004", "19 Park Street, Kolkata"),
        ("PAT-2005", "Rahul Kapoor", 52, Gender.MALE, "rahul.kapoor@example.demo", "+91-91000-20005", "77 Connaught Place, New Delhi"),
        ("PAT-2006", "Sneha Menon", 38, Gender.FEMALE, "sneha.menon@example.demo", "+91-91000-20006", "34 Anna Nagar, Chennai"),
        ("PAT-2007", "Karan Malhotra", 61, Gender.MALE, "karan.malhotra@example.demo", "+91-91000-20007", "21 Bandra West, Mumbai"),
        ("PAT-2008", "Neha Gupta", 31, Gender.FEMALE, "neha.gupta@example.demo", "+91-91000-20008", "14 Civil Lines, Jaipur"),
        ("PAT-2009", "Dev Patel", 41, Gender.MALE, "dev.patel@example.demo", "+91-91000-20009", "63 Navrangpura, Ahmedabad"),
        ("PAT-2010", "Ishita Das", 27, Gender.FEMALE, "ishita.das@example.demo", "+91-91000-20010", "55 Marine Drive, Kochi"),
        ("PAT-2011", "Aman Singh", 55, Gender.MALE, "aman.singh@example.demo", "+91-91000-20011", "90 Gomti Nagar, Lucknow"),
        ("PAT-2012", "Pooja Bhat", 33, Gender.OTHER, "pooja.bhat@example.demo", "+91-91000-20012", "29 Indiranagar, Bengaluru"),
    ]

    patients: list[Patient] = []
    today = date.today()
    for idx, (code, name, age, gender, email, phone, address) in enumerate(patient_specs):
        user, user_created = get_or_create_user(
            db,
            email=email,
            full_name=name,
            password=DEMO_PATIENT_PASSWORD,
            role=UserRole.PATIENT,
        )
        if user_created:
            counts["users"] += 1

        patient = db.scalar(select(Patient).where(Patient.patient_code == code))
        if not patient:
            patient = Patient(
                patient_code=code,
                user_id=user.id,
                full_name=name,
                age=age,
                gender=gender,
                email=email,
                phone=phone,
                address=address,
                registration_date=today - timedelta(days=150 - idx * 8),
                is_active=True,
            )
            db.add(patient)
            db.flush()
            counts["patients"] += 1
        patients.append(patient)

    # 4. Synthetic appointments across past 5 months and next 2 weeks
    appointment_plan = [
        # (days_offset_from_today, hour, minute, patient_idx, doctor_idx, status, reason, reminder_sent, pay_invoice)
        (-135, 9, 30, 0, 0, AppointmentStatus.COMPLETED, "Routine checkup", True, True),
        (-128, 10, 0, 1, 1, AppointmentStatus.COMPLETED, "Annual wellness visit", True, True),
        (-120, 11, 30, 2, 2, AppointmentStatus.NO_SHOW, "Follow-up consultation", False, False),
        (-105, 14, 0, 3, 3, AppointmentStatus.COMPLETED, "Joint mobility review", True, True),
        (-98, 15, 30, 4, 4, AppointmentStatus.COMPLETED, "Skin care consultation", True, True),
        (-92, 9, 0, 5, 0, AppointmentStatus.CANCELLED, "Schedule conflict", False, False),
        (-85, 10, 30, 6, 1, AppointmentStatus.COMPLETED, "General fatigue check", True, True),
        (-78, 11, 0, 7, 2, AppointmentStatus.COMPLETED, "General pediatric review", True, True),
        (-70, 13, 30, 8, 3, AppointmentStatus.NO_SHOW, "Knee checkup", False, False),
        (-62, 16, 0, 9, 4, AppointmentStatus.COMPLETED, "Routine screening", True, True),
        (-55, 9, 30, 10, 0, AppointmentStatus.COMPLETED, "Blood pressure review", True, True),
        (-48, 10, 0, 11, 1, AppointmentStatus.COMPLETED, "Seasonal consultation", True, True),
        (-42, 11, 30, 0, 1, AppointmentStatus.CANCELLED, "Patient rescheduled", True, False),
        (-36, 14, 30, 1, 0, AppointmentStatus.COMPLETED, "Follow-up consultation", True, True),
        (-30, 15, 0, 2, 3, AppointmentStatus.COMPLETED, "Shoulder checkup", True, True),
        (-25, 9, 0, 3, 4, AppointmentStatus.NO_SHOW, "Consultation", False, False),
        (-20, 10, 30, 4, 0, AppointmentStatus.COMPLETED, "Annual review", True, False),
        (-14, 11, 0, 5, 2, AppointmentStatus.COMPLETED, "Routine visit", True, True),
        (-10, 14, 0, 6, 3, AppointmentStatus.COMPLETED, "Back pain consultation", True, False),
        (-7, 15, 30, 7, 1, AppointmentStatus.NO_SHOW, "Follow-up check", False, False),
        (-4, 9, 30, 8, 4, AppointmentStatus.COMPLETED, "Consultation", True, True),
        (-2, 10, 0, 9, 0, AppointmentStatus.CANCELLED, "Personal emergency", True, False),
        (1, 9, 30, 0, 0, AppointmentStatus.SCHEDULED, "Upcoming follow-up", True, False),
        (2, 11, 0, 1, 1, AppointmentStatus.SCHEDULED, "Routine checkup", True, False),
        (3, 14, 0, 2, 2, AppointmentStatus.SCHEDULED, "Scheduled consultation", False, False),
        (5, 10, 30, 3, 3, AppointmentStatus.SCHEDULED, "Posture review", True, False),
        (7, 15, 0, 4, 4, AppointmentStatus.SCHEDULED, "Consultation", False, False),
        (10, 9, 0, 5, 1, AppointmentStatus.SCHEDULED, "Annual checkup", False, False),
    ]

    for idx, (offset, hour, minute, p_idx, d_idx, status, reason, reminder, pay_now) in enumerate(
        appointment_plan, start=1
    ):
        appt_code = f"APT-{3000 + idx}"
        existing_appt = db.scalar(
            select(Appointment).where(Appointment.appointment_code == appt_code)
        )
        if existing_appt:
            continue

        appt_date = today + timedelta(days=offset)
        start_t = time(hour, minute)
        end_dt = datetime.combine(appt_date, start_t) + timedelta(minutes=30)
        end_t = end_dt.time()
        patient = patients[p_idx]
        doctor = doctors[d_idx]
        slot_key = (
            None
            if status == AppointmentStatus.CANCELLED
            else build_active_slot_key(doctor.id, appt_date, start_t)
        )

        appt = Appointment(
            appointment_code=appt_code,
            patient_id=patient.id,
            doctor_id=doctor.id,
            appointment_date=appt_date,
            start_time=start_t,
            end_time=end_t,
            status=status,
            active_slot_key=slot_key,
            reason=reason,
            reminder_sent=reminder,
            cancellation_reason=reason if status == AppointmentStatus.CANCELLED else None,
        )
        db.add(appt)
        db.flush()
        counts["appointments"] += 1

        # Create invoices for completed and upcoming scheduled appointments (and cancelled for history)
        if status in (
            AppointmentStatus.COMPLETED,
            AppointmentStatus.SCHEDULED,
            AppointmentStatus.CANCELLED,
        ):
            inv_number = f"INV-{2026}-{3000 + idx}"
            amount = doctor.consultation_fee
            tax = (amount * Decimal("0.05")).quantize(Decimal("0.01"))
            total = amount + tax

            if status == AppointmentStatus.CANCELLED:
                inv_status = InvoiceStatus.CANCELLED
            elif pay_now:
                inv_status = InvoiceStatus.PAID
            else:
                inv_status = InvoiceStatus.PENDING

            invoice = Invoice(
                invoice_number=inv_number,
                appointment_id=appt.id,
                patient_id=patient.id,
                amount=amount,
                tax_amount=tax,
                total_amount=total,
                status=inv_status,
                issued_date=min(appt_date, today),
                due_date=min(appt_date, today) + timedelta(days=14),
                description=f"Consultation with {doctor.full_name} ({doctor.specialization})",
            )
            db.add(invoice)
            db.flush()
            counts["invoices"] += 1

            if pay_now:
                payment = Payment(
                    payment_reference=f"PAY-SIM-{3000 + idx}",
                    invoice_id=invoice.id,
                    amount_paid=total,
                    payment_method=(
                        PaymentMethod.SIMULATED_CARD
                        if idx % 2 == 0
                        else PaymentMethod.SIMULATED_UPI
                    ),
                    status=PaymentStatus.PAID,
                    paid_at=datetime.combine(min(appt_date, today), time(12, 0)).replace(
                        tzinfo=timezone.utc
                    ),
                    notes="Simulated demonstration payment.",
                )
                db.add(payment)
                counts["payments"] += 1

    # 5. Initial audit log entry
    existing_seed_log = db.scalar(
        select(AuditLog).where(AuditLog.action == "DATABASE_SEEDED")
    )
    if not existing_seed_log:
        db.add(
            AuditLog(
                user_id=admin_user.id,
                action="DATABASE_SEEDED",
                resource_type="database",
                resource_id="initial",
                source="seed_script",
                details={"synthetic_data": True, "inserted": counts},
            )
        )

    db.commit()
    return counts


def main() -> None:
    db = SessionLocal()
    try:
        counts = seed_database(db)
        print("Synthetic seed completed:", counts)
    finally:
        db.close()


if __name__ == "__main__":
    main()
