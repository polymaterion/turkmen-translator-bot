import httpx
import pytest
import respx

from app.services.translator import TranslationError, Translator

URL = "https://websocket.tahrirchi.uz/translate-v2"


def make():
    return Translator("KEY", URL, "sayqalchi", timeout=5, retry_delay=0)


@respx.mock
async def test_success_request_shape_and_parsing():
    route = respx.post(URL).mock(return_value=httpx.Response(200, json={"translated_text": "Hello"}))
    out = await make().translate("Salam", "tuk_Latn", "eng_Latn")
    assert out == "Hello"
    req = route.calls[0].request
    assert req.headers["authorization"] == "KEY"  # без Bearer
    assert req.content == (
        b'{"text":"Salam","source_lang":"tuk_Latn","target_lang":"eng_Latn","model":"sayqalchi"}'
    )


@respx.mock
async def test_one_retry_on_5xx_then_success():
    route = respx.post(URL).mock(side_effect=[
        httpx.Response(503, json={"message": "busy"}),
        httpx.Response(200, json={"translated_text": "ok"}),
    ])
    assert await make().translate("a", "tuk_Latn", "eng_Latn") == "ok"
    assert route.call_count == 2


@respx.mock
async def test_5xx_twice_raises_server_error():
    route = respx.post(URL).mock(return_value=httpx.Response(500))
    with pytest.raises(TranslationError) as e:
        await make().translate("a", "tuk_Latn", "eng_Latn")
    assert e.value.kind == "server"
    assert route.call_count == 2  # ровно один повтор


@respx.mock
async def test_timeout_retried_once_then_network_error():
    route = respx.post(URL).mock(side_effect=httpx.ConnectTimeout("t"))
    with pytest.raises(TranslationError) as e:
        await make().translate("a", "tuk_Latn", "eng_Latn")
    assert e.value.kind == "network"
    assert route.call_count == 2


@respx.mock
async def test_timeout_then_success():
    route = respx.post(URL).mock(side_effect=[
        httpx.ReadTimeout("t"), httpx.Response(200, json={"translated_text": "ok"}),
    ])
    assert await make().translate("a", "tuk_Latn", "eng_Latn") == "ok"
    assert route.call_count == 2


@pytest.mark.parametrize("status,body,kind", [
    (401, {"message": "bad key"}, "auth"),
    (403, {}, "auth"),
    (402, {}, "balance"),
    (400, {"message": "Insufficient balance"}, "balance"),
    (429, {}, "rate"),
    (400, {"message": "text too long"}, "client"),
])
@respx.mock
async def test_4xx_classified_and_not_retried(status, body, kind):
    route = respx.post(URL).mock(return_value=httpx.Response(status, json=body))
    with pytest.raises(TranslationError) as e:
        await make().translate("a", "tuk_Latn", "eng_Latn")
    assert e.value.kind == kind
    assert e.value.status == status
    assert route.call_count == 1


@respx.mock
async def test_bad_response_body():
    respx.post(URL).mock(return_value=httpx.Response(200, json={"oops": 1}))
    with pytest.raises(TranslationError) as e:
        await make().translate("a", "tuk_Latn", "eng_Latn")
    assert e.value.kind == "bad_response"

    respx.post(URL).mock(return_value=httpx.Response(200, content=b"not json"))
    with pytest.raises(TranslationError) as e:
        await make().translate("a", "tuk_Latn", "eng_Latn")
    assert e.value.kind == "bad_response"
