import json

import httpx
import pytest
import respx
from wa_core.apis.messages import MessagesAPI
from wa_core.config import CoreSettings
from wa_core.http import HttpClient


@pytest.mark.asyncio
@respx.mock
async def test_send_text_request_builds_payload_and_headers() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    response = await api.send_text("123", "5511999999999", "hello")
    assert response.messages[0].id == "mid"
    assert route.called

    request = route.calls[0].request
    assert request.headers["Authorization"] == "Bearer token123"
    payload = json.loads(request.content)
    assert payload["to"] == "5511999999999"
    assert payload["text"]["body"] == "hello"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_text_with_reply_context() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    response = await api.send_text(
        "123",
        "5511999999999",
        "hello",
        reply_to_message_id="wamid.abc",
    )
    assert response.messages[0].id == "mid"

    payload = json.loads(route.calls[0].request.content)
    assert payload["context"]["message_id"] == "wamid.abc"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_location_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    await api.send_location(
        "123",
        "5511999999999",
        latitude=-23.55052,
        longitude=-46.633308,
        name="SP",
        address="Sao Paulo",
    )

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "location"
    assert payload["location"]["latitude"] == -23.55052
    assert payload["location"]["longitude"] == -46.633308
    assert payload["location"]["name"] == "SP"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_image_by_id_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    await api.send_image(
        "123",
        "5511999999999",
        media_id="media123",
        caption="caption",
    )

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "image"
    assert payload["image"]["id"] == "media123"
    assert payload["image"]["caption"] == "caption"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_document_by_link_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    await api.send_document(
        "123",
        "5511999999999",
        link="https://example.com/doc.pdf",
        filename="doc.pdf",
        caption="here",
    )

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "document"
    assert payload["document"]["link"] == "https://example.com/doc.pdf"
    assert payload["document"]["filename"] == "doc.pdf"
    assert payload["document"]["caption"] == "here"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_interactive_payload_passthrough() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    interactive = {"type": "button", "body": {"text": "Choose"}, "action": {"buttons": []}}
    await api.send_interactive("123", "5511999999999", interactive)

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "interactive"
    assert payload["interactive"]["type"] == "button"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_mark_read_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(200, json={"success": True})
    )

    response = await api.mark_read("123", "wamid.abc")
    assert response.success is True

    payload = json.loads(route.calls[0].request.content)
    assert payload == {
        "messaging_product": "whatsapp",
        "status": "read",
        "message_id": "wamid.abc",
    }

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_mark_read_with_typing_indicator_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(200, json={"success": True})
    )

    response = await api.mark_read("123", "wamid.abc", typing_indicator_type="text")
    assert response.success is True

    payload = json.loads(route.calls[0].request.content)
    assert payload == {
        "messaging_product": "whatsapp",
        "status": "read",
        "message_id": "wamid.abc",
        "typing_indicator": {"type": "text"},
    }

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_template_with_reply_context() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    await api.send_template(
        "123",
        "5511999999999",
        "hello_world",
        "en_US",
        reply_to_message_id="wamid.abc",
    )

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "template"
    assert payload["context"]["message_id"] == "wamid.abc"
    assert payload["template"]["name"] == "hello_world"
    assert payload["template"]["language"]["code"] == "en_US"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_video_by_link_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    await api.send_video(
        "123",
        "5511999999999",
        link="https://example.com/video.mp4",
        caption="vid",
    )

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "video"
    assert payload["video"]["link"] == "https://example.com/video.mp4"
    assert payload["video"]["caption"] == "vid"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_sticker_by_id_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    await api.send_sticker(
        "123",
        "5511999999999",
        media_id="media123",
    )

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "sticker"
    assert payload["sticker"]["id"] == "media123"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_audio_by_id_voice_true_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    await api.send_audio(
        "123",
        "5511999999999",
        media_id="media123",
        voice=True,
    )

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "audio"
    assert payload["audio"]["id"] == "media123"
    assert payload["audio"]["voice"] is True

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_audio_by_link_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    await api.send_audio(
        "123",
        "5511999999999",
        link="https://example.com/audio.mp3",
    )

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "audio"
    assert payload["audio"]["link"] == "https://example.com/audio.mp3"
    assert "voice" not in payload["audio"]

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_contacts_minimal_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    contacts = [
        {
            "name": {"formatted_name": "Barbara J. Johnson", "first_name": "Barbara"},
            "phones": [{"phone": "+5511999999999", "type": "Mobile"}],
        }
    ]
    await api.send_contacts("123", "5511999999999", contacts)

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "contacts"
    assert payload["contacts"][0]["name"]["formatted_name"] == "Barbara J. Johnson"
    assert payload["contacts"][0]["phones"][0]["phone"] == "+5511999999999"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_send_reaction_payload() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages").mock(
        return_value=httpx.Response(
            200,
            json={"messaging_product": "whatsapp", "messages": [{"id": "mid"}]},
        )
    )

    await api.send_reaction(
        "123",
        "5511999999999",
        message_id="wamid.target",
        emoji="😀",
    )

    payload = json.loads(route.calls[0].request.content)
    assert payload["type"] == "reaction"
    assert payload["reaction"]["message_id"] == "wamid.target"
    assert payload["reaction"]["emoji"] == "😀"

    await client.close()


@pytest.mark.asyncio
@respx.mock
async def test_retry_on_5xx() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=1,
        backoff_seconds=0,
    )
    client = HttpClient(settings)
    api = MessagesAPI(client)

    route = respx.post("https://graph.example/123/messages")
    route.side_effect = [
        httpx.Response(500, json={"error": "fail"}),
        httpx.Response(200, json={"messaging_product": "whatsapp", "messages": [{"id": "m2"}]}),
    ]

    response = await api.send_text("123", "5511999999999", "hello")
    assert response.messages[0].id == "m2"
    assert route.call_count == 2

    await client.close()
