import uuid

from sqlalchemy import and_, select

from app.models.appointment import Appointment
from app.models.pet import Pet
from app.models.sale import Sale, SaleItem
from app.models.service import Service
from app.models.tutor import Tutor


def _truncate(value: str) -> str:
    if len(value) <= 255:
        return value
    return f"{value[:252].rstrip()}..."


def build_sale_entry_description(
    db,
    tenant_id: uuid.UUID,
    sale_id: uuid.UUID,
    entry_type: str,
) -> str | None:
    """Monta descrição legível de lançamento financeiro a partir da venda e itens."""
    sale = db.scalars(
        select(Sale).where(Sale.tenant_id == tenant_id, Sale.id == sale_id)
    ).first()
    if sale is None:
        return None

    items = list(
        db.scalars(
            select(SaleItem)
            .where(SaleItem.tenant_id == tenant_id, SaleItem.sale_id == sale_id)
            .order_by(SaleItem.id.asc())
        ).all()
    )
    header_tutor_name: str | None = None
    if sale.tutor_id is not None:
        header_tutor_name = db.scalar(
            select(Tutor.name).where(
                Tutor.tenant_id == tenant_id, Tutor.id == sale.tutor_id
            )
        )

    service_parts: list[str] = []
    product_parts: list[str] = []
    service_tutor_name: str | None = None

    for item in items:
        if item.item_type == "service" and item.appointment_id is not None:
            row = db.execute(
                select(Service.name, Pet.name, Tutor.name)
                .select_from(Appointment)
                .join(
                    Service,
                    and_(
                        Service.tenant_id == Appointment.tenant_id,
                        Service.id == Appointment.service_id,
                    ),
                )
                .join(
                    Pet,
                    and_(
                        Pet.tenant_id == Appointment.tenant_id,
                        Pet.id == Appointment.pet_id,
                    ),
                )
                .join(
                    Tutor,
                    and_(
                        Tutor.tenant_id == Appointment.tenant_id,
                        Tutor.id == Appointment.tutor_id,
                    ),
                )
                .where(
                    Appointment.tenant_id == tenant_id,
                    Appointment.id == item.appointment_id,
                )
            ).first()
            if row is not None:
                service_name, pet_name, tutor_name = row
                service_tutor_name = service_tutor_name or tutor_name
                service_parts.append(f"{service_name} — {pet_name} (tutor: {tutor_name})")
        elif item.item_type == "product":
            product_parts.append(f"{item.description} ({item.quantity}x)")

    parts: list[str] = []
    if service_parts:
        parts.append("; ".join(service_parts))
    if product_parts:
        client_name = header_tutor_name or service_tutor_name
        product_text = ", ".join(product_parts)
        if client_name:
            parts.append(f"{product_text} — cliente: {client_name}")
        else:
            parts.append(f"{product_text} — cliente não informado")

    if not parts:
        description = "Venda sem itens"
        if entry_type == "reversal":
            description = f"Estorno: {description}"
        return description
    description = " | ".join(parts)
    if entry_type == "reversal":
        description = f"Estorno: {description}"
    return _truncate(description)
