from urllib.parse import quote

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel

from linli_workbench.services.browser_screenshot_service import (
    get_browser_screenshot_service,
)

router = APIRouter(prefix="/events", tags=["browser-screenshots"])


class BrowserScreenshotUrlResponse(BaseModel):
    path: str
    url: str


@router.get("/{event_id}/browser-screenshots/url", response_model=BrowserScreenshotUrlResponse)
async def get_browser_screenshot_url(
    event_id: str,
    path: str = Query(...),
) -> BrowserScreenshotUrlResponse:
    resolved = await get_browser_screenshot_service().url(event_id, path)
    return BrowserScreenshotUrlResponse(path=resolved.path, url=resolved.url)


@router.get("/{event_id}/browser-screenshots")
async def get_browser_screenshot(event_id: str, path: str = Query(...)) -> Response:
    screenshot = await get_browser_screenshot_service().get(event_id, path)
    encoded_name = quote(screenshot.name)
    return Response(
        content=screenshot.content,
        media_type=screenshot.media_type,
        headers={
            "Cache-Control": "private, max-age=60",
            "Content-Disposition": f"inline; filename*=UTF-8''{encoded_name}",
            "X-Linli-Source-Url": screenshot.source_url,
            "X-Content-Type-Options": "nosniff",
        },
    )
