"""MCP client bridge connecting the FastAPI chatbot to MCPServer tools."""

import json
from typing import Any

from fastapi import HTTPException, status

from mcp_server.server import mcp_server


async def invoke_mcp_tool(
    tool_name: str,
    auth_token: str,
    arguments: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Call an authorized tool through the MCP SDK v2 MCPServer interface."""
    call_args = dict(arguments or {})
    call_args["auth_token"] = auth_token

    result = await mcp_server.call_tool(tool_name, call_args)

    # Parse structured JSON returned by MCPServer CallToolResult
    payload: dict[str, Any]
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict):
        # FastMCP / MCPServer wraps non-object returns under 'result'
        payload = structured.get("result", structured) if "ok" not in structured else structured
    else:
        content_blocks = getattr(result, "content", [])
        text_data = content_blocks[0].text if content_blocks else "{}"
        payload = json.loads(text_data)

    if not payload.get("ok", False):
        err = payload.get("error", {})
        code = err.get("code", "mcp_error")
        msg = err.get("message", "MCP tool call failed.")
        if code == "unauthorized":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=msg)
        if code == "http_403":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=msg)
        if code == "http_404":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=msg)
        if code == "http_409":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)
        if code == "http_503":
            return {"available": False, "message": msg}
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    return payload.get("data", {})
