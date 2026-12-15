"""Reducto r-1 parser. The SDK (pip package `reductoai`, module `reducto`) is optional and imported lazily.

Call shape, ported from the preflight adapter (reductoai SDK 0.28):
    client.upload(file=Path) -> Upload(file_id)
    client.parse.run(input=file_id, settings=..., formatting=...) -> ParseResponse
    result.type == "full": result.chunks[].blocks[] {type, content, bbox{left, top, width, height, page}}
    result.type == "url":  the same result JSON lives at result.url (large documents)
"""
import importlib.util
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from pydantic import BaseModel

from backend.parsers.base import BBox, PageText, ParsedDocument, ParserUnavailable

PARSE_SETTINGS = {"model": "r-1"}
PARSE_FORMATTING = {"table_output_format": "html"}
_TAG = re.compile(r"<[^>]+>")


class _BlockBox(BBox):
    page: int


class _Block(BaseModel):
    type: str = "Text"
    content: str = ""
    bbox: _BlockBox


class _Chunk(BaseModel):
    blocks: list[_Block] = []


class _Result(BaseModel):
    chunks: list[_Chunk] = []


class _Payload(BaseModel):
    result: _Result
    usage: dict = {}


def payload_to_document(payload: dict, name: str) -> ParsedDocument:
    """Map a Reducto ParseResponse (as a dict) onto ParsedDocument. Table text also goes into the page
    text so that quotes from tables can be checked, matching what pypdf returns for the local parser."""
    parsed = _Payload.model_validate(payload)
    pages: dict[int, PageText] = {}
    for block in (b for chunk in parsed.result.chunks for b in chunk.blocks):
        box = block.bbox
        page = pages.setdefault(box.page, PageText(page=box.page, text=""))
        text = block.content
        if block.type == "Table":
            page.tables_html.append(block.content)
            text = " ".join(_TAG.sub(" ", block.content).split())
        page.text = f"{page.text}\n{text}" if page.text else text
        page.boxes.append((block.content, BBox(left=box.left, top=box.top, width=box.width, height=box.height)))
    count = max([int(parsed.usage.get("num_pages") or 0), *pages])
    return ParsedDocument(
        name=name, parser="reducto",
        pages=[pages.get(n, PageText(page=n, text="")) for n in range(1, count + 1)],
    )


class ReductoParser:
    name = "reducto"

    def available(self) -> bool:
        return bool(os.getenv("REDUCTO_API_KEY")) and importlib.util.find_spec("reducto") is not None

    def parse(self, path: Path, name: str) -> ParsedDocument:
        if not self.available():
            raise ParserUnavailable("REDUCTO_API_KEY is not set or the reductoai SDK is not installed")
        import httpx
        from reducto import Reducto

        client = Reducto(api_key=os.environ["REDUCTO_API_KEY"])
        upload = client.upload(file=Path(path))
        response = client.parse.run(input=upload.file_id, settings=PARSE_SETTINGS, formatting=PARSE_FORMATTING)
        payload = response.model_dump(mode="json")
        if payload["result"].get("type") == "url":
            url = payload["result"]["url"]
            if urlparse(url).scheme != "https":
                raise ValueError("refusing a non-HTTPS Reducto result URL")
            fetched = httpx.get(url, timeout=60, follow_redirects=False)
            fetched.raise_for_status()
            payload["result"] = fetched.json()
        return payload_to_document(payload, name)
