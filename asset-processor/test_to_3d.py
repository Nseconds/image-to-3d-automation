"""Tests for /to-3d with a fake TRELLIS client (no network, no GPU)."""
import os
import sys
import tempfile

import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from services import to_3d  # noqa: E402


class FakeClient:
    def __init__(self, fail_at=None):
        self.calls, self.fail_at = [], fail_at

    def predict(self, *a, api_name=None, **kw):
        self.calls.append(api_name)
        if api_name == self.fail_at:
            raise RuntimeError("queue full")
        if api_name == "/extract_glb":
            p = os.path.join(tempfile.mkdtemp(), "x.glb")
            open(p, "wb").write(b"glTF\x02\x00\x00\x00")
            return ("preview", p)
        return {}


def png():
    p = os.path.join(tempfile.mkdtemp(), "in.png")
    Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(p)
    return p


def test_calls_trellis_in_order_and_returns_glb():
    c = FakeClient()
    out = to_3d.image_to_glb(png(), client=c)
    assert c.calls == ["/start_session", "/image_to_3d", "/extract_glb"]
    assert open(out, "rb").read(4) == b"glTF"


def test_busy_space_gives_clear_error():
    with pytest.raises(to_3d.To3DError, match="free GPU queue"):
        to_3d.image_to_glb(png(), client=FakeClient(fail_at="/image_to_3d"))


def test_endpoint_returns_502_on_failure(monkeypatch):
    from fastapi.testclient import TestClient
    import main
    monkeypatch.setattr(main, "image_to_glb", lambda *a, **k: (_ for _ in ()).throw(to_3d.To3DError("busy")))
    r = TestClient(main.app).post("/to-3d", files={"image": ("a.png", open(png(), "rb"), "image/png")})
    assert r.status_code == 502 and "busy" in r.json()["detail"]
