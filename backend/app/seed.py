"""Idempotent seed script for permissions, roles, departments, and synthetic dev users.

Run with: python -m app.seed
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.modules.admin_config.models import (
    Department,
    Permission,
    Role,
    RolePermission,
    User,
    UserRole,
)

PERMISSIONS: list[tuple[str, str]] = [
    ("admin:departments:read", "View clinic departments"),
    ("admin:departments:write", "Create, update, and delete clinic departments"),
    ("admin:roles:read", "View roles and permissions"),
    ("admin:roles:write", "Manage roles and permission assignments"),
    ("admin:schedules:read", "View doctor schedules"),
    ("admin:schedules:write", "Manage doctor schedules"),
    ("patients:read", "View patient profiles"),
    ("patients:write", "Register and update patients"),
    ("scheduling:read", "View appointments and queue"),
    ("scheduling:write", "Book, check in, and manage queue"),
    ("triage:read", "View triage assessments"),
    ("triage:write", "Submit triage answers and vitals"),
    ("triage:override", "Override triage urgency or department"),
    ("clinical:read", "View visits, notes, and diagnoses"),
    ("clinical:write", "Record diagnoses, notes, and close visits"),
    ("lab:read", "View lab orders and results"),
    ("lab:write", "Collect samples and enter lab results"),
    ("pharmacy:read", "View prescriptions and drug stock"),
    ("pharmacy:dispense", "Dispense prescriptions and adjust stock"),
    ("analytics:read", "View clinic analytics dashboards"),
    ("audit:read", "View audit logs"),
]

ROLE_DEFINITIONS: dict[str, dict] = {
    "patient": {
        "name_i18n": {"en": "Patient", "am": "ታካሚ", "om": "Dhukkubsataa"},
        "description": "Self-service patient portal user",
        "permissions": [
            "admin:departments:read",
            "patients:read",
            "scheduling:read",
            "triage:write",
        ],
    },
    "receptionist": {
        "name_i18n": {"en": "Receptionist", "am": "ተቀባይ", "om": "Simannaa"},
        "description": "Handles registration, walk-ins, check-in, and queue",
        "permissions": [
            "admin:departments:read",
            "admin:schedules:read",
            "patients:read",
            "patients:write",
            "scheduling:read",
            "scheduling:write",
        ],
    },
    "nurse": {
        "name_i18n": {"en": "Nurse", "am": "ነርስ", "om": "Narsii"},
        "description": "Records vitals and reviews/overrides triage",
        "permissions": [
            "admin:departments:read",
            "patients:read",
            "scheduling:read",
            "triage:read",
            "triage:write",
            "triage:override",
        ],
    },
    "doctor": {
        "name_i18n": {"en": "Doctor", "am": "ዶክተር", "om": "Doktora"},
        "description": "Consults patients, orders labs/prescriptions, closes visits",
        "permissions": [
            "admin:departments:read",
            "patients:read",
            "scheduling:read",
            "triage:read",
            "triage:override",
            "clinical:read",
            "clinical:write",
            "lab:read",
            "pharmacy:read",
        ],
    },
    "lab_technician": {
        "name_i18n": {"en": "Lab Technician", "am": "የላብራቶሪ ባለሙያ", "om": "Ogeessa Laabooraatoorii"},
        "description": "Processes lab orders and enters results",
        "permissions": ["admin:departments:read", "patients:read", "lab:read", "lab:write"],
    },
    "pharmacist": {
        "name_i18n": {"en": "Pharmacist", "am": "ፋርማሲስት", "om": "Farmaasistii"},
        "description": "Dispenses prescriptions and manages drug stock",
        "permissions": [
            "admin:departments:read",
            "patients:read",
            "pharmacy:read",
            "pharmacy:dispense",
        ],
    },
    "administrator": {
        "name_i18n": {"en": "Administrator", "am": "አስተዳዳሪ", "om": "Bulchaa"},
        "description": "Full clinic configuration, user management, analytics, and audit access",
        "permissions": [key for key, _ in PERMISSIONS],
    },
}

DEPARTMENTS: list[dict] = [
    {
        "code": "GEN",
        "name_i18n": {"en": "General Medicine", "am": "አጠቃላይ ህክምና", "om": "Yaala Waliigalaa"},
        "description_i18n": {"en": "Primary adult outpatient consultations"},
    },
    {
        "code": "EMER",
        "name_i18n": {"en": "Emergency", "am": "ድንገተኛ ህክምና", "om": "Gargaarsa Tasaa"},
        "description_i18n": {"en": "Immediate life-threatening and urgent care"},
    },
    {
        "code": "PED",
        "name_i18n": {"en": "Pediatrics", "am": "የህፃናት ህክምና", "om": "Yaala Daa'immanii"},
        "description_i18n": {"en": "Infants, children, and adolescents"},
    },
    {
        "code": "MAT",
        "name_i18n": {
            "en": "Maternity & OB/GYN",
            "am": "የእናቶች እና የማህፀን ህክምና",
            "om": "Yaala Haadholii",
        },
        "description_i18n": {"en": "Antenatal, postnatal, and gynecology care"},
    },
    {
        "code": "LAB",
        "name_i18n": {"en": "Laboratory", "am": "ላብራቶሪ", "om": "Laabooraatoorii"},
        "description_i18n": {"en": "Diagnostic blood, urine, and microbiology testing"},
    },
    {
        "code": "PHARM",
        "name_i18n": {"en": "Pharmacy", "am": "ፋርማሲ", "om": "Farmaasii"},
        "description_i18n": {"en": "Medication dispensing and inventory"},
    },
]

SYNTHETIC_USERS: list[dict] = [
    {
        "auth_user_id": "dev-admin-1",
        "email": "admin@clinic.synthetic.local",
        "full_name": "Abebe Bikila (Synthetic Admin)",
        "role": "administrator",
    },
    {
        "auth_user_id": "dev-receptionist-1",
        "email": "reception@clinic.synthetic.local",
        "full_name": "Tigist Haile (Synthetic Receptionist)",
        "role": "receptionist",
    },
    {
        "auth_user_id": "dev-nurse-1",
        "email": "nurse@clinic.synthetic.local",
        "full_name": "Chaltu Gemechu (Synthetic Nurse)",
        "role": "nurse",
    },
    {
        "auth_user_id": "dev-doctor-1",
        "email": "doctor@clinic.synthetic.local",
        "full_name": "Dr. Dawit Tadesse (Synthetic Doctor)",
        "role": "doctor",
    },
    {
        "auth_user_id": "dev-lab-1",
        "email": "lab@clinic.synthetic.local",
        "full_name": "Kebede Alemu (Synthetic Lab Tech)",
        "role": "lab_technician",
    },
    {
        "auth_user_id": "dev-pharmacist-1",
        "email": "pharmacy@clinic.synthetic.local",
        "full_name": "Meron Tesfaye (Synthetic Pharmacist)",
        "role": "pharmacist",
    },
    {
        "auth_user_id": "dev-patient-1",
        "email": "patient@clinic.synthetic.local",
        "full_name": "Bona Bekele (Synthetic Patient)",
        "role": "patient",
    },
]


def seed_all(db: Session) -> None:
    perm_by_key: dict[str, Permission] = {}
    for key, desc in PERMISSIONS:
        perm = db.scalar(select(Permission).where(Permission.key == key))
        if perm is None:
            perm = Permission(key=key, description=desc)
            db.add(perm)
        else:
            perm.description = desc
        db.flush()
        perm_by_key[key] = perm

    role_by_code: dict[str, Role] = {}
    for code, data in ROLE_DEFINITIONS.items():
        role = db.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(
                code=code,
                name_i18n=data["name_i18n"],
                description=data["description"],
                is_system=True,
            )
            db.add(role)
        else:
            role.name_i18n = data["name_i18n"]
            role.description = data["description"]
        db.flush()
        role_by_code[code] = role

        for perm_key in data["permissions"]:
            perm = perm_by_key[perm_key]
            existing_rp = db.scalar(
                select(RolePermission).where(
                    RolePermission.role_id == role.id,
                    RolePermission.permission_id == perm.id,
                )
            )
            if existing_rp is None:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    for dept_data in DEPARTMENTS:
        dept = db.scalar(select(Department).where(Department.code == dept_data["code"]))
        if dept is None:
            db.add(Department(**dept_data, is_active=True))
        else:
            dept.name_i18n = dept_data["name_i18n"]
            dept.description_i18n = dept_data["description_i18n"]

    for user_data in SYNTHETIC_USERS:
        user = db.scalar(select(User).where(User.auth_user_id == user_data["auth_user_id"]))
        if user is None:
            user = User(
                auth_user_id=user_data["auth_user_id"],
                email=user_data["email"],
                full_name=user_data["full_name"],
                is_active=True,
            )
            db.add(user)
            db.flush()
        role = role_by_code[user_data["role"]]
        existing_ur = db.scalar(
            select(UserRole).where(UserRole.user_id == user.id, UserRole.role_id == role.id)
        )
        if existing_ur is None:
            db.add(UserRole(user_id=user.id, role_id=role.id))

    db.commit()


if __name__ == "__main__":
    with SessionLocal() as session:
        seed_all(session)
        print("Seed completed successfully.")
