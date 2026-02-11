import httpx
import pytest
import respx
from wa_core.apis.media import MediaAPI
from wa_core.config import CoreSettings
from wa_core.http import HttpClient


@pytest.mark.asyncio
@respx.mock
async def test_upload_media_uses_multipart_form() -> None:
    settings = CoreSettings(
        graph_base_url="https://graph.example",
        access_token="token123",
        max_retries=0,
    )
    client = HttpClient(settings)
    api = MediaAPI(client)

    route = respx.post("https://graph.example/123/media").mock(
        return_value=httpx.Response(200, json={"id": "media_1"})
    )

    resp = await api.upload_media(
        "123",
        file_bytes=b"hello",
        mime_type="image/jpeg",
        filename="photo.jpg",
    )
    assert resp.id == "media_1"
    assert route.called

    request = route.calls[0].request
    assert request.headers["Authorization"] == "Bearer token123"
    assert request.headers["Content-Type"].startswith("multipart/form-data")
    # Basic signal that form fields and file were sent.
    assert b'name=\"messaging_product\"' in request.content
    assert b"whatsapp" in request.content
    assert b'name=\"type\"' in request.content
    assert b"image/jpeg" in request.content
    assert b'filename=\"photo.jpg\"' in request.content

    await client.close()

