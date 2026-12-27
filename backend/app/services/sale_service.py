import uuid
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas.common import MAX_MONEY
from app.api.schemas.sale import (
    ProductSaleItemRequest,
    SaleCreateRequest,
    SaleItemResponse,
    SaleResponse,
    ServiceSaleItemRequest,
)
from app.core.errors import (
    FORBIDDEN,
    INACTIVE_REFERENCE,
    INSUFFICIENT_STOCK,
    SALE_ALREADY_CANCELLED,
    SERVICE_ALREADY_SOLD,
    AppError,
    not_found,
    validation_error,
)
from app.core.time import to_local_iso, utc_now
from app.models.appointment import Appointment
from app.models.enums import (
    FinancialEntryType,
    PaymentMethod,
    PetSize,
    SaleItemType,
    SaleStatus,
    StockMovementType,
    UserRole,
)
from app.models.pet import Pet
from app.models.sale import Sale, SaleItem
from app.models.service import Service
from app.models.tutor import Tutor
from app.models.user import User
from app.repositories.appointment_repository import AppointmentRepository
from app.repositories.financial_repository import FinancialRepository
from app.repositories.pet_repository import PetRepository
from app.repositories.product_repository import ProductRepository
from app.repositories.sale_repository import SaleRepository
from app.repositories.service_repository import ServiceRepository
from app.repositories.stock_movement_repository import StockMovementRepository
from app.repositories.tenant_repository import TenantRepository
from app.repositories.tutor_repository import TutorRepository
from app.repositories.user_repository import UserRepository
from app.services.financial_description import build_sale_entry_description

_FORBIDDEN_MESSAGE = "Você não tem permissão para esta operação."


def _tenant_timezone(db: Session, tenant_id: uuid.UUID) -> str:
    tenant = TenantRepository(db, tenant_id).get_by_id()
    if tenant is None:
        raise not_found()
    return tenant.timezone


def _service_price(service: Service, pet: Pet) -> Decimal:
    if pet.size == PetSize.SMALL.value:
        return service.price_small
    if pet.size == PetSize.MEDIUM.value:
        return service.price_medium
    if pet.size == PetSize.LARGE.value:
        return service.price_large
    raise validation_error("Porte do pet inválido para cálculo do preço do serviço.")


def _build_item_response(item: SaleItem) -> SaleItemResponse:
    return SaleItemResponse(
        id=item.id,
        item_type=SaleItemType(item.item_type),
        product_id=item.product_id,
        appointment_id=item.appointment_id,
        description=item.description,
        quantity=item.quantity,
        unit_price=item.unit_price,
        subtotal=item.subtotal,
    )


def _build_sale_response(sale: Sale, items: list[SaleItem], timezone_name: str) -> SaleResponse:
    cancelled_at = (
        to_local_iso(sale.cancelled_at, timezone_name) if sale.cancelled_at is not None else None
    )
    return SaleResponse(
        id=sale.id,
        tutor_id=sale.tutor_id,
        pet_id=sale.pet_id,
        payment_method=PaymentMethod(sale.payment_method),
        total_amount=sale.total_amount,
        status=SaleStatus(sale.status),
        created_by_user_id=sale.created_by_user_id,
        created_at=to_local_iso(sale.created_at, timezone_name),
        cancelled_at=cancelled_at,
        cancelled_by_user_id=sale.cancelled_by_user_id,
        items=[_build_item_response(item) for item in items],
    )


class SaleService:
    def get_sale(self, db: Session, tenant_id: uuid.UUID, sale_id: uuid.UUID) -> SaleResponse:
        repo = SaleRepository(db, tenant_id)
        sale = repo.get_by_id(sale_id)
        if sale is None:
            raise not_found()
        items = repo.list_items(sale_id)
        timezone_name = _tenant_timezone(db, tenant_id)
        return _build_sale_response(sale, items, timezone_name)

    def create_sale(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        payload: SaleCreateRequest,
        current_user: User,
    ) -> SaleResponse:
        if current_user.role not in {
            UserRole.ADMIN.value,
            UserRole.ATTENDANT.value,
        }:
            raise AppError(403, FORBIDDEN, _FORBIDDEN_MESSAGE)

        sale_repo = SaleRepository(db, tenant_id)
        product_repo = ProductRepository(db, tenant_id)
        appointment_repo = AppointmentRepository(db, tenant_id)
        tutor_repo = TutorRepository(db, tenant_id)
        pet_repo = PetRepository(db, tenant_id)
        service_repo = ServiceRepository(db, tenant_id)
        user_repo = UserRepository(db, tenant_id)

        try:
            if payload.pet_id is not None and payload.tutor_id is None:
                raise validation_error("Pet exige que o tutor seja informado.")

            product_items = [
                item for item in payload.items if isinstance(item, ProductSaleItemRequest)
            ]
            service_items = [
                item for item in payload.items if isinstance(item, ServiceSaleItemRequest)
            ]
            product_ids = sorted({item.product_id for item in product_items})
            appointment_ids = sorted({item.appointment_id for item in service_items})

            locked_products = product_repo.lock_by_ids(product_ids)
            locked_appointments = appointment_repo.lock_by_ids(appointment_ids)
            if len(locked_products) != len(product_ids) or len(locked_appointments) != len(
                appointment_ids
            ):
                raise not_found()
            products_by_id = {product.id: product for product in locked_products}
            appointments_by_id = {
                appointment.id: appointment for appointment in locked_appointments
            }

            header_tutor: Tutor | None = None
            header_pet: Pet | None = None
            if payload.tutor_id is not None:
                header_tutor = tutor_repo.get_by_id(payload.tutor_id)
                if header_tutor is None:
                    raise not_found()
            if payload.pet_id is not None:
                header_pet = pet_repo.get_by_id(payload.pet_id)
                if header_pet is None:
                    raise not_found()

            if header_tutor is not None and not header_tutor.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Tutor inativo não pode ser usado em venda.",
                )
            if header_pet is not None and not header_pet.is_active:
                raise AppError(
                    422,
                    INACTIVE_REFERENCE,
                    "Pet inativo não pode ser usado em venda.",
                )
            if (
                header_tutor is not None
                and header_pet is not None
                and header_pet.tutor_id != header_tutor.id
            ):
                raise validation_error("Pet informado não pertence ao tutor informado.")

            for product_item in product_items:
                product = products_by_id[product_item.product_id]
                if not product.is_active:
                    raise AppError(
                        422,
                        INACTIVE_REFERENCE,
                        "Produto inativo não pode ser usado em venda.",
                    )
                if product.stock_quantity < product_item.quantity:
                    raise AppError(
                        422,
                        INSUFFICIENT_STOCK,
                        f"Estoque insuficiente para o produto {product.name}.",
                    )

            resolved_services: dict[uuid.UUID, tuple[Appointment, Service, Pet, Decimal]] = {}
            for service_item in service_items:
                appointment = appointments_by_id[service_item.appointment_id]
                if appointment.status != "concluido":
                    raise validation_error("Agendamento informado não está concluído para venda.")
                service = service_repo.get_by_id(appointment.service_id)
                appointment_pet = pet_repo.get_by_id(appointment.pet_id)
                appointment_tutor = tutor_repo.get_by_id(appointment.tutor_id)
                professional = user_repo.get_by_id(appointment.professional_id)
                if (
                    service is None
                    or appointment_pet is None
                    or appointment_tutor is None
                    or professional is None
                ):
                    raise not_found()
                if not service.is_active:
                    raise AppError(
                        422,
                        INACTIVE_REFERENCE,
                        "Serviço inativo não pode ser usado em venda.",
                    )
                if not appointment_tutor.is_active:
                    raise AppError(
                        422,
                        INACTIVE_REFERENCE,
                        "Tutor do agendamento está inativo para venda.",
                    )
                if not appointment_pet.is_active:
                    raise AppError(
                        422,
                        INACTIVE_REFERENCE,
                        "Pet do agendamento está inativo para venda.",
                    )
                if not professional.is_active:
                    raise AppError(
                        422,
                        INACTIVE_REFERENCE,
                        "Profissional do agendamento está inativo para venda.",
                    )
                if payload.tutor_id is not None and appointment.tutor_id != payload.tutor_id:
                    raise validation_error(
                        "Agendamento de serviço não pertence ao tutor informado."
                    )
                if payload.pet_id is not None and appointment.pet_id != payload.pet_id:
                    raise validation_error("Agendamento de serviço não pertence ao pet informado.")
                if sale_repo.appointment_has_finalized_sale(appointment.id):
                    raise AppError(
                        422,
                        SERVICE_ALREADY_SOLD,
                        "Agendamento já foi vendido em outra venda finalizada.",
                    )
                resolved_services[appointment.id] = (
                    appointment,
                    service,
                    appointment_pet,
                    _service_price(service, appointment_pet),
                )

            sale_tutor_id = payload.tutor_id
            sale_pet_id = payload.pet_id
            if payload.tutor_id is None and resolved_services:
                tutor_ids = {
                    appointment.tutor_id
                    for appointment, _service, _pet, _price in resolved_services.values()
                }
                pet_ids = {
                    appointment.pet_id
                    for appointment, _service, _pet, _price in resolved_services.values()
                }
                if len(tutor_ids) == 1:
                    sale_tutor_id = next(iter(tutor_ids))
                    if len(pet_ids) == 1:
                        sale_pet_id = next(iter(pet_ids))

            total = Decimal("0.00")
            line_specs: list[
                tuple[str, uuid.UUID | None, uuid.UUID | None, str, int, Decimal, Decimal]
            ] = []
            for sale_item in payload.items:
                if isinstance(sale_item, ProductSaleItemRequest):
                    product = products_by_id[sale_item.product_id]
                    unit_price = product.price
                    quantity = sale_item.quantity
                    description = product.name
                    item_type = SaleItemType.PRODUCT.value
                    product_id: uuid.UUID | None = product.id
                    appointment_id: uuid.UUID | None = None
                else:
                    appointment, service, _appointment_pet, unit_price = resolved_services[
                        sale_item.appointment_id
                    ]
                    quantity = 1
                    description = service.name
                    item_type = SaleItemType.SERVICE.value
                    product_id = None
                    appointment_id = appointment.id
                subtotal = (unit_price * quantity).quantize(Decimal("0.01"))
                total += subtotal
                line_specs.append(
                    (
                        item_type,
                        product_id,
                        appointment_id,
                        description,
                        quantity,
                        unit_price,
                        subtotal,
                    )
                )
            total = total.quantize(Decimal("0.01"))
            if total > MAX_MONEY:
                raise validation_error("Valor total da venda excede o limite permitido.")

            created_at = utc_now()
            timezone_name = _tenant_timezone(db, tenant_id)
            sale = sale_repo.create_sale(
                tutor_id=sale_tutor_id,
                pet_id=sale_pet_id,
                payment_method=payload.payment_method.value,
                total_amount=total,
                status=SaleStatus.FINALIZADA.value,
                created_by_user_id=current_user.id,
                created_at=created_at,
            )
            for (
                item_type,
                product_id,
                appointment_id,
                description,
                quantity,
                unit_price,
                subtotal,
            ) in line_specs:
                sale_repo.create_item(
                    sale_id=sale.id,
                    item_type=item_type,
                    product_id=product_id,
                    appointment_id=appointment_id,
                    description=description,
                    quantity=quantity,
                    unit_price=unit_price,
                    subtotal=subtotal,
                )

            movement_repo = StockMovementRepository(db, tenant_id)
            for product_item in product_items:
                product = products_by_id[product_item.product_id]
                new_balance = product.stock_quantity - product_item.quantity
                product_repo.set_stock_quantity(product, new_balance)
                movement_repo.create(
                    product_id=product.id,
                    movement_type=StockMovementType.SALE_OUT.value,
                    quantity_delta=-product_item.quantity,
                    balance_after=new_balance,
                    reason=f"Venda {sale.id}",
                    sale_id=sale.id,
                    created_by_user_id=current_user.id,
                    created_at=created_at,
                )

            FinancialRepository(db, tenant_id).create_entry(
                entry_type=FinancialEntryType.REVENUE.value,
                description=(
                    build_sale_entry_description(
                        db,
                        tenant_id,
                        sale.id,
                        FinancialEntryType.REVENUE.value,
                    )
                    or "Venda"
                ),
                category=None,
                amount=total,
                occurred_at=sale.created_at,
                source_sale_id=sale.id,
                created_by_user_id=current_user.id,
                created_at=created_at,
            )

            persisted_items = sale_repo.list_items(sale.id)
            response = _build_sale_response(sale, persisted_items, timezone_name)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise
        return response

    def cancel_sale(
        self,
        db: Session,
        tenant_id: uuid.UUID,
        sale_id: uuid.UUID,
        current_user: User,
    ) -> SaleResponse:
        if current_user.role != UserRole.ADMIN.value:
            raise AppError(403, FORBIDDEN, _FORBIDDEN_MESSAGE)

        sale_repo = SaleRepository(db, tenant_id)
        product_repo = ProductRepository(db, tenant_id)
        movement_repo = StockMovementRepository(db, tenant_id)
        financial_repo = FinancialRepository(db, tenant_id)
        try:
            sale = sale_repo.get_by_id(sale_id, for_update=True)
            if sale is None:
                raise not_found()
            if sale.status == SaleStatus.CANCELADA.value:
                raise AppError(
                    409,
                    SALE_ALREADY_CANCELLED,
                    "Venda já está cancelada.",
                )
            items = sale_repo.list_items(sale.id)
            product_ids = sorted({item.product_id for item in items if item.product_id is not None})
            locked_products = product_repo.lock_by_ids(product_ids)
            if len(locked_products) != len(product_ids):
                raise not_found()
            products_by_id = {product.id: product for product in locked_products}

            cancelled_at = utc_now()
            for item in items:
                if item.product_id is None:
                    continue
                product = products_by_id[item.product_id]
                new_balance = product.stock_quantity + item.quantity
                product_repo.set_stock_quantity(product, new_balance)
                movement_repo.create(
                    product_id=product.id,
                    movement_type=StockMovementType.SALE_RETURN.value,
                    quantity_delta=item.quantity,
                    balance_after=new_balance,
                    reason=f"Cancelamento da venda {sale.id}",
                    sale_id=sale.id,
                    created_by_user_id=current_user.id,
                    created_at=cancelled_at,
                )

            sale_repo.mark_cancelled(
                sale,
                cancelled_at=cancelled_at,
                cancelled_by_user_id=current_user.id,
            )
            financial_repo.create_entry(
                entry_type=FinancialEntryType.REVERSAL.value,
                description=(
                    build_sale_entry_description(
                        db,
                        tenant_id,
                        sale.id,
                        FinancialEntryType.REVERSAL.value,
                    )
                    or "Estorno"
                ),
                category=None,
                amount=sale.total_amount,
                occurred_at=cancelled_at,
                source_sale_id=sale.id,
                created_by_user_id=current_user.id,
                created_at=cancelled_at,
            )

            persisted_items = sale_repo.list_items(sale.id)
            timezone_name = _tenant_timezone(db, tenant_id)
            response = _build_sale_response(sale, persisted_items, timezone_name)
            db.commit()
        except AppError:
            db.rollback()
            raise
        except IntegrityError as exc:
            db.rollback()
            diag = getattr(getattr(exc, "orig", None), "diag", None)
            constraint = getattr(diag, "constraint_name", "") or ""
            if "financial_entries" in constraint and "sale" in constraint:
                raise AppError(
                    409,
                    SALE_ALREADY_CANCELLED,
                    "Venda já está cancelada.",
                ) from None
            raise
        except Exception:
            db.rollback()
            raise
        return response
