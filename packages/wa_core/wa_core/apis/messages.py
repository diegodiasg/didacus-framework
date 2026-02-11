"""Messages API client."""

from __future__ import annotations

from wa_core.http import HttpClient
from wa_core.models.messages import (
    AudioContent,
    AudioMessageRequest,
    Contact,
    ContactsMessageRequest,
    DocumentContent,
    DocumentMessageRequest,
    ImageContent,
    ImageMessageRequest,
    InteractiveMessageRequest,
    LocationContent,
    LocationMessageRequest,
    MessageContext,
    MessageResponse,
    ReactionContent,
    ReactionMessageRequest,
    ReadStatusRequest,
    ReadStatusResponse,
    StickerContent,
    StickerMessageRequest,
    TemplateComponent,
    TemplateContent,
    TemplateLanguage,
    TemplateMessageRequest,
    TextContent,
    TextMessageRequest,
    TypingIndicator,
    VideoContent,
    VideoMessageRequest,
)


class MessagesAPI:
    def __init__(self, client: HttpClient) -> None:
        self._client = client

    async def send_text(
        self,
        phone_number_id: str,
        to: str,
        body: str,
        *,
        reply_to_message_id: str | None = None,
        preview_url: bool | None = None,
    ) -> MessageResponse:
        payload = TextMessageRequest(
            to=to,
            context=MessageContext(message_id=reply_to_message_id) if reply_to_message_id else None,
            text=TextContent(body=body, preview_url=preview_url),
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def send_location(
        self,
        phone_number_id: str,
        to: str,
        *,
        latitude: float,
        longitude: float,
        name: str | None = None,
        address: str | None = None,
        reply_to_message_id: str | None = None,
    ) -> MessageResponse:
        payload = LocationMessageRequest(
            to=to,
            context=MessageContext(message_id=reply_to_message_id) if reply_to_message_id else None,
            location=LocationContent(
                latitude=latitude,
                longitude=longitude,
                name=name,
                address=address,
            ),
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def send_image(
        self,
        phone_number_id: str,
        to: str,
        *,
        media_id: str | None = None,
        link: str | None = None,
        caption: str | None = None,
        reply_to_message_id: str | None = None,
    ) -> MessageResponse:
        payload = ImageMessageRequest(
            to=to,
            context=MessageContext(message_id=reply_to_message_id) if reply_to_message_id else None,
            image=ImageContent(id=media_id, link=link, caption=caption),
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def send_video(
        self,
        phone_number_id: str,
        to: str,
        *,
        media_id: str | None = None,
        link: str | None = None,
        caption: str | None = None,
        reply_to_message_id: str | None = None,
    ) -> MessageResponse:
        payload = VideoMessageRequest(
            to=to,
            context=MessageContext(message_id=reply_to_message_id) if reply_to_message_id else None,
            video=VideoContent(id=media_id, link=link, caption=caption),
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def send_document(
        self,
        phone_number_id: str,
        to: str,
        *,
        media_id: str | None = None,
        link: str | None = None,
        caption: str | None = None,
        filename: str | None = None,
        reply_to_message_id: str | None = None,
    ) -> MessageResponse:
        payload = DocumentMessageRequest(
            to=to,
            context=MessageContext(message_id=reply_to_message_id) if reply_to_message_id else None,
            document=DocumentContent(
                id=media_id,
                link=link,
                caption=caption,
                filename=filename,
            ),
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def send_sticker(
        self,
        phone_number_id: str,
        to: str,
        *,
        media_id: str | None = None,
        link: str | None = None,
        reply_to_message_id: str | None = None,
    ) -> MessageResponse:
        payload = StickerMessageRequest(
            to=to,
            context=MessageContext(message_id=reply_to_message_id) if reply_to_message_id else None,
            sticker=StickerContent(id=media_id, link=link),
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def send_audio(
        self,
        phone_number_id: str,
        to: str,
        *,
        media_id: str | None = None,
        link: str | None = None,
        voice: bool | None = None,
        reply_to_message_id: str | None = None,
    ) -> MessageResponse:
        payload = AudioMessageRequest(
            to=to,
            context=MessageContext(message_id=reply_to_message_id) if reply_to_message_id else None,
            audio=AudioContent(id=media_id, link=link, voice=voice),
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def send_contacts(
        self,
        phone_number_id: str,
        to: str,
        contacts: list[dict],
        *,
        reply_to_message_id: str | None = None,
    ) -> MessageResponse:
        contact_models = [Contact.model_validate(c) for c in contacts]
        payload = ContactsMessageRequest(
            to=to,
            context=MessageContext(message_id=reply_to_message_id) if reply_to_message_id else None,
            contacts=contact_models,
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def send_reaction(
        self,
        phone_number_id: str,
        to: str,
        *,
        message_id: str,
        emoji: str,
    ) -> MessageResponse:
        payload = ReactionMessageRequest(
            to=to,
            reaction=ReactionContent(message_id=message_id, emoji=emoji),
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def send_interactive(
        self,
        phone_number_id: str,
        to: str,
        interactive: dict,
        *,
        reply_to_message_id: str | None = None,
    ) -> MessageResponse:
        payload = InteractiveMessageRequest(
            to=to,
            context=MessageContext(message_id=reply_to_message_id) if reply_to_message_id else None,
            interactive=interactive,
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def send_template(
        self,
        phone_number_id: str,
        to: str,
        template_name: str,
        language_code: str,
        components: list[dict] | None = None,
        *,
        reply_to_message_id: str | None = None,
    ) -> MessageResponse:
        component_models = (
            [TemplateComponent(**component) for component in components] if components else None
        )
        payload = TemplateMessageRequest(
            to=to,
            context=MessageContext(message_id=reply_to_message_id) if reply_to_message_id else None,
            template=TemplateContent(
                name=template_name,
                language=TemplateLanguage(code=language_code),
                components=component_models,
            ),
        )
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return MessageResponse.model_validate(data)

    async def mark_read(
        self,
        phone_number_id: str,
        message_id: str,
        *,
        typing_indicator_type: str | None = None,
    ) -> ReadStatusResponse:
        typing_indicator = TypingIndicator() if typing_indicator_type == "text" else None
        payload = ReadStatusRequest(message_id=message_id, typing_indicator=typing_indicator)
        data = await self._client.request_json(
            "POST", f"/{phone_number_id}/messages", json=payload.model_dump(exclude_none=True)
        )
        return ReadStatusResponse.model_validate(data)
