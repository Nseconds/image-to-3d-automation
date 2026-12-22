"""Image -> 3D model (GLB) with Microsoft TRELLIS, run on a free Hugging Face Space.

TRELLIS (https://github.com/microsoft/TRELLIS) is MIT-licensed. The call sequence below
(start_session -> image_to_3d -> extract_glb) follows the public Gradio API of the official
Space JeffreyXiang/TRELLIS. Spaces change their APIs, so the Space id and the endpoint
names are settings, and every step fails with a clear message.

Settings (environment variables):
  TRELLIS_SPACE   default "JeffreyXiang/TRELLIS"
  HF_TOKEN        optional; your own Hugging Face token uses your free GPU quota
"""
from __future__ import annotations

import os
import shutil
import tempfile

DEFAULT_SPACE = "JeffreyXiang/TRELLIS"


class To3DError(RuntimeError):
    pass


def _client(space: str | None = None):
    try:
        from gradio_client import Client
    except ImportError as e:  # optional dependency
        raise To3DError("gradio_client is not installed: pip install gradio_client") from e
    space = space or os.getenv("TRELLIS_SPACE", DEFAULT_SPACE)
    token = os.getenv("HF_TOKEN") or None
    try:
        return Client(space, hf_token=token) if token else Client(space)
    except Exception as e:
        raise To3DError(f"Could not reach the Hugging Face Space '{space}': {e}") from e


def image_to_glb(png_path: str, seed: int = 0, mesh_simplify: float = 0.95, texture_size: int = 1024,
                 client=None) -> str:
    """Send a clean, square, transparent PNG (the output of /process) and return a local .glb path."""
    from gradio_client import handle_file  # noqa: F401  (imported here so tests can inject a client)

    c = client or _client()
    try:
        c.predict(api_name="/start_session")
    except Exception:
        pass  # older Space versions have no session endpoint
    try:
        c.predict(
            image=handle_file(png_path), multiimages=[], seed=seed,
            ss_guidance_strength=7.5, ss_sampling_steps=12,
            slat_guidance_strength=3.0, slat_sampling_steps=12,
            multiimage_algo="stochastic", api_name="/image_to_3d",
        )
        result = c.predict(mesh_simplify=mesh_simplify, texture_size=texture_size, api_name="/extract_glb")
    except Exception as e:
        raise To3DError(f"TRELLIS generation failed (the free GPU queue may be busy; try again or set HF_TOKEN): {e}") from e
    glb = result[1] if isinstance(result, (list, tuple)) else result
    if isinstance(glb, dict):  # some gradio versions return file dicts
        glb = glb.get("path") or glb.get("value")
    if not glb or not os.path.exists(str(glb)):
        raise To3DError(f"TRELLIS returned no GLB file: {result!r}")
    out = os.path.join(tempfile.mkdtemp(prefix="glb_"), "model.glb")
    shutil.copy(str(glb), out)
    return out
