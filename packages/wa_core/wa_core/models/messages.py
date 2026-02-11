"""Pydantic models for message API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TextContent(BaseModel):
    body: str
    preview_url: bool | None = None


class MessageContext(BaseModel):
    message_id: str


class TemplateLanguage(BaseModel):
    code: str


class TemplateComponent(BaseModel):
    type: str
    parameters: list[dict] | None = None


class TemplateContent(BaseModel):
    name: str
    language: TemplateLanguage
    components: list[TemplateComponent] | None = None


class MessageRequestBase(BaseModel):
    messaging_product: Literal["whatsapp"] = "whatsapp"
    to: str
    type: str
    context: MessageContext | None = None


class TextMessageRequest(MessageRequestBase):
    type: Literal["text"] = "text"
    text: TextContent


class TemplateMessageRequest(MessageRequestBase):
    type: Literal["template"] = "template"
    template: TemplateContent


class LocationContent(BaseModel):
    latitude: float
    longitude: float
    name: str | None = None
    address: str | None = None


class LocationMessageRequest(MessageRequestBase):
    type: Literal["location"] = "location"
    location: LocationContent


class MediaIdOrLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    link: str | None = None

    @model_validator(mode="after")
    def _validate_source(self) -> MediaIdOrLink:
        # WhatsApp allows either uploaded media id or link, but not both.
        if self.id is not None and not self.id.strip():
            raise ValueError("'id' must not be blank")
        if self.link is not None and not self.link.strip():
            raise ValueError("'link' must not be blank")
        if (self.id is None) == (self.link is None):
            raise ValueError("Provide exactly one of 'id' or 'link'")
        return self


class ImageContent(MediaIdOrLink):
    caption: str | None = None


class ImageMessageRequest(MessageRequestBase):
    type: Literal["image"] = "image"
    image: ImageContent


class VideoContent(MediaIdOrLink):
    caption: str | None = None


class VideoMessageRequest(MessageRequestBase):
    type: Literal["video"] = "video"
    video: VideoContent


class DocumentContent(MediaIdOrLink):
    caption: str | None = None
    filename: str | None = None


class DocumentMessageRequest(MessageRequestBase):
    type: Literal["document"] = "document"
    document: DocumentContent


class StickerContent(MediaIdOrLink):
    pass


class StickerMessageRequest(MessageRequestBase):
    type: Literal["sticker"] = "sticker"
    sticker: StickerContent


class AudioContent(MediaIdOrLink):
    voice: bool | None = None


class AudioMessageRequest(MessageRequestBase):
    type: Literal["audio"] = "audio"
    audio: AudioContent


class ReactionContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: str
    emoji: str

    @model_validator(mode="after")
    def _validate_non_blank(self) -> ReactionContent:
        if not self.message_id.strip():
            raise ValueError("'message_id' must not be blank")
        if not self.emoji.strip():
            raise ValueError("'emoji' must not be blank")
        return self


class ReactionMessageRequest(MessageRequestBase):
    type: Literal["reaction"] = "reaction"
    reaction: ReactionContent


class ContactName(BaseModel):
    model_config = ConfigDict(extra="allow")

    formatted_name: str
    first_name: str | None = None
    last_name: str | None = None
    middle_name: str | None = None
    suffix: str | None = None
    prefix: str | None = None

    @model_validator(mode="after")
    def _validate_name(self) -> ContactName:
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


class Contact(BaseModel):
    # Allow additional contact fields to pass through for API compatibility.
    model_config = ConfigDict(extra="allow")

    name: ContactName
    addresses: list[dict[str, Any]] | None = None
    birthday: str | None = None
    emails: list[dict[str, Any]] | None = None
    org: dict[str, Any] | None = None
    phones: list[dict[str, Any]] | None = None
    urls: list[dict[str, Any]] | None = None


class ContactsMessageRequest(MessageRequestBase):
    type: Literal["contacts"] = "contacts"
    contacts: list[Contact]


class InteractiveMessageRequest(MessageRequestBase):
    type: Literal["interactive"] = "interactive"
    interactive: dict[str, Any]


class TypingIndicator(BaseModel):
    type: Literal["text"] = "text"


class ReadStatusRequest(BaseModel):
    messaging_product: Literal["whatsapp"] = "whatsapp"
    status: Literal["read"] = "read"
    message_id: str
    typing_indicator: TypingIndicator | None = None


class ReadStatusResponse(BaseModel):
    success: bool


class MessageResponseItem(BaseModel):
    id: str


class MessageResponse(BaseModel):
    messaging_product: str
    contacts: list[dict] | None = None
    messages: list[MessageResponseItem] = Field(default_factory=list)
