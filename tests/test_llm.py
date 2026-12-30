"""T-138 to T-149: optional plain-language explanation (FG-05, FG-14, FOG-06..08).

A small local server plays the language model, so no key or internet is needed. These tests
check the safeguards; they say nothing about the quality of a real model's answers.
"""

from __future__ import annotations

import json
import threading
import urllib.request
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from deadline_engine import llm
from deadline_engine.web import create_server

pytest.importorskip("pdfplumber")
SAMPLES = Path(__file__).resolve().parent.parent / "docs" / "ornek-belgeler"
LINE = "Borca itirazınızı 7 gün içinde bildirebilirsiniz."
GOOD = {"explanation": "Bu belge, borca 7 gün içinde itiraz edebileceğinizi bildiriyor.",
        "source_sentence": LINE}


class FakeModel:
    """Records requests and returns a prepared answer."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.headers: list[dict[str, str]] = []
        self.answer: str = json.dumps(GOOD, ensure_ascii=False)
        self.status = 200


@pytest.fixture()
def model() -> Iterator[tuple[FakeModel, llm.Config]]:
    """A fake OpenAI-compatible service on a random local port."""
    fake = FakeModel()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            pass

        def do_POST(self) -> None:  # noqa: N802
            fake.requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            fake.headers.append(dict(self.headers))
            body = json.dumps({"choices": [{"message": {"content": fake.answer}}]}).encode()
            self.send_response(fake.status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield fake, llm.Config(f"http://127.0.0.1:{server.server_address[1]}/v1", "test-model", "key-1")
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


def upload(config: llm.Config | None, sample: str, query: str) -> dict[str, Any]:
    """Send a fictional sample to a real server and return the JSON answer."""
    server = create_server(None, port=0, llm_config=config)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/api/extract?{query}"
        request = urllib.request.Request(url, (SAMPLES / sample).read_bytes())
        with urllib.request.urlopen(request) as res:
            return json.loads(res.read().decode("utf-8"))
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_t138_off_by_default_and_https_required() -> None:
    """T-138: off without settings; an online service must use HTTPS."""
    assert llm.load_config({}) is None
    assert llm.load_config({"LLM_BASE_URL": "https://example.com/v1"}) is None
    local = llm.load_config({"LLM_BASE_URL": "http://localhost:11434/v1/", "LLM_MODEL": "m"})
    assert local is not None and local.is_local
    with pytest.raises(ValueError):
        llm.load_config({"LLM_BASE_URL": "http://example.com/v1", "LLM_MODEL": "m"})


def test_t139_only_needed_lines_are_sent_and_masked() -> None:
    """T-139: names, addresses and file numbers are dropped; dates and amounts are masked."""
    sent = llm.select_lines([
        "ÖDEME EMRİ", "Borçlu: Ayşe ÖRNEK", "Adres: Örnek Mah. No: 5", "Dosya No: 2026/48213 Esas",
        "T.C. Kimlik No: 12345678901", "Tebliğ tarihi: 07.12.2026",
        "12.500,00 TL borca 07.12.2026 tarihinden itibaren 7 gün içinde itiraz edebilirsiniz."])
    text = "\n".join(sent)
    for private in ("Ayşe", "Örnek Mah", "48213", "12345678901", "07.12.2026", "12.500"):
        assert private not in text
    assert sent == ["ÖDEME EMRİ",
                    "[TUTAR] borca [TARİH] tarihinden itibaren 7 gün içinde itiraz edebilirsiniz."]


def test_t140_good_answer_accepted() -> None:
    """T-140: an answer that quotes the document and keeps its period is shown."""
    result = llm.check_answer("```json\n" + json.dumps(GOOD) + "\n```", ["ÖDEME EMRİ", LINE])
    assert result.status == "ok"
    assert result.source_sentence == LINE


@pytest.mark.parametrize(("change", "reason"), [
    ({"source_sentence": "Bu cümle belgede yok, model uydurdu."}, "NO_SOURCE"),
    ({"explanation": "Bu belgeye göre itiraz için son gününüz 14.12.2026."}, "DATE"),
    ({"explanation": "Bu belgeye göre itiraz için son gününüz 14 Aralık."}, "DATE"),
    ({"explanation": "Bu belge 10 gün içinde itiraz edebileceğinizi bildiriyor."}, "PERIOD_MISMATCH"),
    ({"explanation": "Bu belge on gün içinde itiraz edebileceğinizi bildiriyor."}, "PERIOD_MISMATCH"),
    ({"explanation": "Bu ödeme emrine 7 gün içinde itiraz etmelisiniz."}, "ADVICE"),
    ({"explanation": "Tebligatınız usulsüz görünüyor, 7 gün içinde itiraz edin."}, "ADVICE"),
    ({"explanation": "Kısa."}, "LENGTH"),
    ({"explanation": 7}, "INVALID_FORMAT"),
])
def test_t141_unsafe_answer_rejected(change: dict[str, Any], reason: str) -> None:
    """T-141: invented source, date, changed period or advice -> nothing is shown."""
    result = llm.check_answer(json.dumps({**GOOD, **change}), ["ÖDEME EMRİ", LINE])
    assert (result.status, result.reason, result.explanation) == ("rejected", reason, "")


def test_t142_not_json_rejected() -> None:
    """T-142: free text instead of JSON is rejected."""
    assert llm.check_answer("Merhaba, size yardımcı olayım.", [LINE]).reason == "INVALID_FORMAT"


def test_t143_upload_with_consent_gets_explanation(model: tuple[FakeModel, llm.Config]) -> None:
    """T-143: with the second consent the explanation is added and no date leaves the server."""
    fake, config = model
    data = upload(config, "6-genel-haciz.pdf", "consent=1&ai=1")
    assert data["ai"]["status"] == "ok"
    assert "lines" not in data
    sent = json.dumps(fake.requests[0], ensure_ascii=False)
    assert LINE in sent and "2026" not in sent and "Teslim alan" not in sent
    assert fake.headers[0]["Authorization"] == "Bearer key-1"


def test_t144_no_second_consent_no_request(model: tuple[FakeModel, llm.Config]) -> None:
    """T-144: without ai=1 nothing is sent to the model (FG-14)."""
    fake, config = model
    assert "ai" not in upload(config, "6-genel-haciz.pdf", "consent=1")
    assert fake.requests == []


def test_t145_conflicting_document_not_sent(model: tuple[FakeModel, llm.Config]) -> None:
    """T-145: a contradictory document is not explained."""
    fake, config = model
    data = upload(config, "8-celiski.pdf", "consent=1&ai=1")
    assert data["document_period_days"] == 5  # form no. 7 with the period of form no. 10
    assert "ai" not in data
    assert fake.requests == []


def test_t146_service_error_keeps_fields(model: tuple[FakeModel, llm.Config]) -> None:
    """T-146: if the service fails, the fields read from the document are unchanged."""
    fake, config = model
    plain = upload(None, "6-genel-haciz.pdf", "consent=1&ai=1")
    fake.status = 500
    data = upload(config, "6-genel-haciz.pdf", "consent=1&ai=1")
    assert data.pop("ai")["status"] == "error"
    assert data == plain


def test_t147_model_cannot_change_fields(model: tuple[FakeModel, llm.Config]) -> None:
    """T-147: extra fields in the answer never reach the form or the calculation."""
    fake, config = model
    fake.answer = json.dumps({**GOOD, "event_date": "2020-01-01", "document_type": "UNKNOWN"})
    data = upload(config, "6-genel-haciz.pdf", "consent=1&ai=1")
    assert data["event_date"]["value"] == "2026-12-01"
    assert set(data["ai"]) == {"status", "reason", "explanation", "source_sentence"}


def test_t148_effort_is_sent_only_if_set(model: tuple[FakeModel, llm.Config]) -> None:
    """T-148: LLM_EFFORT is validated and passed on; without it the field is left out."""
    fake, config = model
    env = {"LLM_BASE_URL": config.base_url, "LLM_MODEL": "m"}
    for effort in ("", "low"):
        settings = llm.load_config({**env, "LLM_EFFORT": effort})
        assert settings is not None and llm.explain([LINE], settings).status == "ok"
    assert "reasoning_effort" not in fake.requests[0]
    assert fake.requests[1]["reasoning_effort"] == "low"
    with pytest.raises(ValueError):
        llm.load_config({**env, "LLM_EFFORT": "maximum"})


def test_t149_error_names_the_http_status(model: tuple[FakeModel, llm.Config]) -> None:
    """T-149: a refused request says why (429 = quota), so the team can fix it."""
    fake, config = model
    fake.status = 429
    assert llm.explain([LINE], config) == llm.Explanation("error", "HTTP_429")
