from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "admin"
    ATTENDANT = "attendant"
    PROFESSIONAL = "professional"


class PetSize(StrEnum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


class AppointmentStatus(StrEnum):
    AGENDADO = "agendado"
    EM_ATENDIMENTO = "em_atendimento"
    CONCLUIDO = "concluido"
    CANCELADO = "cancelado"


class StockMovementType(StrEnum):
    ENTRY = "entry"
    ADJUSTMENT = "adjustment"
    SALE_OUT = "sale_out"
    SALE_RETURN = "sale_return"


class SaleStatus(StrEnum):
    FINALIZADA = "finalizada"
    CANCELADA = "cancelada"


class PaymentMethod(StrEnum):
    CASH = "cash"
    PIX = "pix"
    DEBIT_CARD = "debit_card"
    CREDIT_CARD = "credit_card"


class SaleItemType(StrEnum):
    PRODUCT = "product"
    SERVICE = "service"


class FinancialEntryType(StrEnum):
    REVENUE = "revenue"
    REVERSAL = "reversal"
    EXPENSE = "expense"
