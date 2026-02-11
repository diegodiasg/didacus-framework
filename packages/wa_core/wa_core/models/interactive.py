"""Pydantic models for WhatsApp interactive message payloads.

These models are used for validation at the API edge (apps/api) before forwarding
payloads to Meta. They intentionally focus on required fields and invariants,
while allowing extra fields to keep forward-compatibility.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from wa_core.models.messages import MediaIdOrLink


class FooterText(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=60)


class HeaderText(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["text"] = "text"
    text: str = Field(min_length=1, max_length=60)


class HeaderImage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["image"] = "image"
    image: MediaIdOrLink


class HeaderVideo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["video"] = "video"
    video: MediaIdOrLink


class HeaderDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["document"] = "document"
    document: MediaIdOrLink


class CtaUrlParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_text: str = Field(min_length=1, max_length=20)
    url: str = Field(min_length=1)


class CtaUrlAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Literal["cta_url"] = "cta_url"
    parameters: CtaUrlParameters


class CtaUrlBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=1024)


class InteractiveCtaUrl(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["cta_url"] = "cta_url"
    header: HeaderText | HeaderImage | HeaderVideo | HeaderDocument | None = None
    body: CtaUrlBody
    action: CtaUrlAction
    footer: FooterText | None = None


class ListRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=24)
    description: str | None = Field(default=None, max_length=72)


class ListSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=24)
    rows: list[ListRow] = Field(min_length=1, max_length=10)


class ListAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    button: str = Field(min_length=1, max_length=20)
    sections: list[ListSection] = Field(min_length=1, max_length=10)


class ListBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=4096)


class InteractiveList(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["list"] = "list"
    header: HeaderText | None = None
    body: ListBody
    footer: FooterText | None = None
    action: ListAction

    @model_validator(mode="after")
    def _validate_row_limits(self) -> InteractiveList:
        total_rows = sum(len(section.rows) for section in self.action.sections)
        if total_rows > 10:
            raise ValueError("Total rows across all sections must be <= 10")
        return self


class ReplyButtonPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=256)
    title: str = Field(min_length=1, max_length=20)


class ReplyButton(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["reply"] = "reply"
    reply: ReplyButtonPayload


class ButtonAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    buttons: list[ReplyButton] = Field(min_length=1, max_length=3)


class ButtonBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=1024)


class InteractiveButton(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["button"] = "button"
    header: HeaderText | HeaderImage | HeaderVideo | HeaderDocument | None = None
    body: ButtonBody
    footer: FooterText | None = None
    action: ButtonAction

    @model_validator(mode="after")
    def _validate_unique_button_ids(self) -> InteractiveButton:
        ids = [b.reply.id for b in self.action.buttons]
        if len(set(ids)) != len(ids):
            raise ValueError("Button reply ids must be unique")
        return self


class LocationRequestAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Literal["send_location"] = "send_location"


class LocationRequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=1024)


class InteractiveLocationRequestMessage(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["location_request_message"] = "location_request_message"
    body: LocationRequestBody
    action: LocationRequestAction


class CarouselBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=1024)


class CarouselCardBase(BaseModel):
    model_config = ConfigDict(extra="allow")

    card_index: int = Field(ge=0, le=9)
    type: str
    action: dict[str, Any]


class CarouselActionBase(BaseModel):
    model_config = ConfigDict(extra="allow")

    cards: list[CarouselCardBase] = Field(min_length=2, max_length=10)


class InteractiveCarouselBase(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["carousel"] = "carousel"
    body: CarouselBody
    action: CarouselActionBase

    @model_validator(mode="after")
    def _validate_unique_card_indexes(self) -> InteractiveCarouselBase:
        indexes = [c.card_index for c in self.action.cards]
        if len(set(indexes)) != len(indexes):
            raise ValueError("card_index must be unique across cards")
        return self


class CarouselProductCardAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_retailer_id: str = Field(min_length=1)
    catalog_id: str = Field(min_length=1)


class CarouselProductCard(BaseModel):
    model_config = ConfigDict(extra="allow")

    card_index: int = Field(ge=0, le=9)
    type: Literal["product"] = "product"
    action: CarouselProductCardAction


class CarouselProductAction(BaseModel):
    model_config = ConfigDict(extra="allow")

    cards: list[CarouselProductCard] = Field(min_length=2, max_length=10)


class InteractiveCarouselProduct(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Literal["carousel"] = "carousel"
    body: CarouselBody
    action: CarouselProductAction

    @model_validator(mode="after")
    def _validate_unique_card_indexes(self) -> InteractiveCarouselProduct:
        indexes = [c.card_index for c in self.action.cards]
        if len(set(indexes)) != len(indexes):
            raise ValueError("card_index must be unique across cards")
        return self

