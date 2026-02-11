"""Public multi-type message sending API."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from wa_core.errors import WaApiError, WaCoreError
from wa_core.models.interactive import (
    InteractiveButton,
    InteractiveCarouselBase,
    InteractiveCarouselProduct,
    InteractiveCtaUrl,
    InteractiveList,
    InteractiveLocationRequestMessage,
)
from wa_runtime.services import audit, message_send_any, metrics
from wa_runtime.services.conversation_window import WindowClosedError

from apps.api.settings import ApiSettings

from .deps import enforce_role, get_db, get_request_meta, require_actor_id, verify_api_key

router = APIRouter(prefix="/v1/messages", tags=["messages"])
settings = ApiSettings()


class _SendAnyBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str
    phone_number_id: str
    to_wa_id: str
    reply_to_message_id: str | None = None
    type: str


class _TextPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str
    preview_url: bool | None = None


class SendAnyTextRequest(_SendAnyBase):
    type: Literal["text"] = "text"
    text: _TextPayload


class _LocationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    latitude: float
    longitude: float
    name: str | None = None
    address: str | None = None


class SendAnyLocationRequest(_SendAnyBase):
    type: Literal["location"] = "location"
    location: _LocationPayload


class _MediaIdOrLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    link: str | None = None

    @model_validator(mode="after")
    def _validate_source(self) -> _MediaIdOrLink:
        if self.id is not None and not self.id.strip():
            raise ValueError("'id' must not be blank")
        if self.link is not None and not self.link.strip():
            raise ValueError("'link' must not be blank")
        if (self.id is None) == (self.link is None):
            raise ValueError("Provide exactly one of 'id' or 'link'")
        return self


class _ImagePayload(_MediaIdOrLink):
    caption: str | None = None


class SendAnyImageRequest(_SendAnyBase):
    type: Literal["image"] = "image"
    image: _ImagePayload


class _DocumentPayload(_MediaIdOrLink):
    filename: str | None = None
    caption: str | None = None


class SendAnyDocumentRequest(_SendAnyBase):
    type: Literal["document"] = "document"
    document: _DocumentPayload


class _VideoPayload(_MediaIdOrLink):
    caption: str | None = None


class SendAnyVideoRequest(_SendAnyBase):
    type: Literal["video"] = "video"
    video: _VideoPayload


class SendAnyStickerRequest(_SendAnyBase):
    type: Literal["sticker"] = "sticker"
    sticker: _MediaIdOrLink


class _AudioPayload(_MediaIdOrLink):
    voice: bool | None = None


class SendAnyAudioRequest(_SendAnyBase):
    type: Literal["audio"] = "audio"
    audio: _AudioPayload


class _ContactName(BaseModel):
    model_config = ConfigDict(extra="allow")

    formatted_name: str
    first_name: str | None = None
    last_name: str | None = None
    middle_name: str | None = None
    suffix: str | None = None
    prefix: str | None = None

    @model_validator(mode="after")
    def _validate_name(self) -> _ContactName:
        if not self.formatted_name.strip():
            raise ValueError("'formatted_name' must not be blank")
        if not any(
            isinstance(value, str) and value.strip()
            for value in (
                self.first_name,
                self.last_name,
                self.middle_name,
                self.suffix,
                self.prefix,
            )
        ):
            raise ValueError(
                "Contact name must include at least one of: "
                "first_name, last_name, middle_name, suffix, prefix"
            )
        return self


class _Contact(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: _ContactName


class SendAnyContactsRequest(_SendAnyBase):
    type: Literal["contacts"] = "contacts"
    contacts: list[_Contact] = Field(min_length=1, max_length=257)


class _ReactionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: str
    emoji: str

    @model_validator(mode="after")
    def _validate_non_blank(self) -> _ReactionPayload:
        if not self.message_id.strip():
            raise ValueError("'message_id' must not be blank")
        if not self.emoji.strip():
            raise ValueError("'emoji' must not be blank")
        return self


class SendAnyReactionRequest(_SendAnyBase):
    type: Literal["reaction"] = "reaction"
    reaction: _ReactionPayload
    reply_to_message_id: None = None


class SendAnyInteractiveRequest(_SendAnyBase):
    type: Literal["interactive"] = "interactive"
    interactive: dict[str, Any]

    @model_validator(mode="after")
    def _validate_known_interactive_types(self) -> SendAnyInteractiveRequest:
        itype = self.interactive.get("type")
        if not isinstance(itype, str) or not itype.strip():
            raise ValueError("interactive.type must be provided")

        try:
            if itype == "cta_url":
                InteractiveCtaUrl.model_validate(self.interactive)
            elif itype == "list":
                InteractiveList.model_validate(self.interactive)
            elif itype == "button":
                InteractiveButton.model_validate(self.interactive)
            elif itype == "location_request_message":
                InteractiveLocationRequestMessage.model_validate(self.interactive)
            elif itype == "carousel":
                action = self.interactive.get("action") or {}
                cards = action.get("cards") if isinstance(action, dict) else None
                if isinstance(cards, list) and any(
                    isinstance(c, dict) and c.get("type") == "product" for c in cards
                ):
                    InteractiveCarouselProduct.model_validate(self.interactive)
                else:
                    InteractiveCarouselBase.model_validate(self.interactive)
            else:
                # Unknown interactive type: pass-through.
                return self
        except ValidationError as exc:
            errors = exc.errors()
            if errors:
                first = errors[0]
                loc = ".".join(str(p) for p in first["loc"])
                msg = first["msg"]
            else:
                loc = ""
                msg = "Invalid interactive payload"
            raise ValueError(f"interactive.{itype}: {loc}: {msg}") from None

        return self


SendAnyRequest = Annotated[
    SendAnyTextRequest
    | SendAnyLocationRequest
    | SendAnyImageRequest
    | SendAnyDocumentRequest
    | SendAnyVideoRequest
    | SendAnyStickerRequest
    | SendAnyAudioRequest
    | SendAnyContactsRequest
    | SendAnyReactionRequest
    | SendAnyInteractiveRequest,
    Field(discriminator="type"),
]


@router.post("/send_any")
async def send_any(
    body: SendAnyRequest,
    session=Depends(get_db),
    api_key: str | None = Header(default=None, alias=settings.api_key_header),
    actor_id: str = Depends(require_actor_id),
    request_meta=Depends(get_request_meta),
) -> dict[str, Any]:
    verify_api_key(body.tenant_id, api_key, session)
    enforce_role(session, body.tenant_id, actor_id, ("operator", "admin"))

    try:
        # Keep runtime decoupled from FastAPI/Pydantic union types.
        payload = body.model_dump(
            exclude={"tenant_id", "phone_number_id", "to_wa_id", "reply_to_message_id"},
            exclude_none=True,
        )
        response = await message_send_any.send_any_async(
            session,
            tenant_id=body.tenant_id,
            phone_number_id=body.phone_number_id,
            to_wa_id=body.to_wa_id,
            payload=payload,
            reply_to_message_id=body.reply_to_message_id,
            graph_base_url=settings.meta_graph_base_url,
        )
        audit.record_audit(
            session=session,
            tenant_id=body.tenant_id,
            actor_type="api",
            actor_id=actor_id,
            action="message.send_any",
            resource_type="message",
            resource_id=None,
            phone_number_id=body.phone_number_id,
            metadata={
                "to_hash": audit.fingerprint(body.to_wa_id, salt=body.tenant_id),
                "type": body.type,
            },
            ip_address=request_meta.ip_address,
            user_agent=request_meta.user_agent,
            payload_hash=audit.hash_payload(body.model_dump()),
            correlation_id=request_meta.correlation_id,
        )
        return response
    except WindowClosedError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except message_send_any.MessageSendAnyError as exc:
        status = 403 if "tenant" in str(exc).lower() else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    except WaApiError as exc:
        metrics.inc_meta_api_error(operation="messages.send_any", status_code=exc.status_code)
        raise HTTPException(
            status_code=502,
            detail={
                "message": "Meta API error",
                "meta_status_code": exc.status_code,
                "meta_error": exc.payload.get("error") or exc.payload,
            },
        ) from exc
    except WaCoreError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
