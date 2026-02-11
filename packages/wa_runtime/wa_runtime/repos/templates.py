"""Template repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import Template
from wa_runtime.services import audit


def list_templates(session: Session, tenant_id) -> list[Template]:
    result = session.execute(
        select(Template).where(Template.tenant_id == tenant_id)
    ).scalars()
    return list(result.all())


def get_by_meta_id(session: Session, meta_template_id: str) -> Template | None:
    return session.execute(
        select(Template).where(Template.meta_template_id == meta_template_id)
    ).scalar_one_or_none()


def upsert_template(
    session: Session,
    tenant_id,
    name: str,
    language: str,
    status: str,
    category: str | None,
    components: list[dict] | None,
    meta_template_id: str | None,
    payload: dict,
) -> Template:
    template = None
    if meta_template_id:
        template = get_by_meta_id(session, meta_template_id)
    if not template:
        template = Template(
            tenant_id=tenant_id,
            name=name,
            language=language,
            status=status,
            category=category,
            meta_template_id=meta_template_id,
            components_json=components,
            payload_json=payload,
        )
        session.add(template)
        session.flush()
        return template

    template.name = name
    template.language = language
    template.status = status
    template.category = category
    template.components_json = components
    template.payload_json = payload
    session.add(template)
    return template


def audit_template_action(
    session: Session,
    tenant_id,
    actor_id: str | None,
    action: str,
    template_id,
    metadata: dict,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
    payload_hash: str | None = None,
    correlation_id: str | None = None,
) -> None:
    audit.record_audit(
        session=session,
        tenant_id=tenant_id,
        actor_type="api",
        actor_id=actor_id,
        action=action,
        resource_type="template",
        resource_id=str(template_id),
        template_id=template_id,
        metadata=metadata,
        ip_address=ip_address,
        user_agent=user_agent,
        payload_hash=payload_hash,
        correlation_id=correlation_id,
    )
