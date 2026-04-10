"""D2 rendering endpoint."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from typing import Annotated
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims

router = APIRouter(prefix="/d2", tags=["d2"])


class D2RenderRequest(BaseModel):
    source: str = Field(min_length=1)


class D2RenderResponse(BaseModel):
    svg: str


def _require_d2_installed() -> str:
    d2_binary = shutil.which("d2")
    if d2_binary is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="D2 CLI is not installed on the server",
        )
    return d2_binary


@router.post("/render", response_model=D2RenderResponse)
def render_d2_diagram(
    payload: D2RenderRequest,
    _current_user: Annotated[BackendTokenClaims, Depends(get_current_user)],
) -> D2RenderResponse:
    d2_binary = _require_d2_installed()

    with tempfile.TemporaryDirectory(prefix="aiweave-d2-") as temp_dir:
        input_path = Path(temp_dir) / "diagram.d2"
        output_path = Path(temp_dir) / "diagram.svg"

        _written_chars = input_path.write_text(payload.source, encoding="utf-8")

        completed = subprocess.run(
            [d2_binary, str(input_path), str(output_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            error_output = (completed.stderr or completed.stdout or "D2 render failed").strip()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Failed to render D2 diagram: {error_output}",
            )

        if not output_path.exists():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="D2 render completed but no SVG output was produced",
            )

        return D2RenderResponse(svg=output_path.read_text(encoding="utf-8"))
