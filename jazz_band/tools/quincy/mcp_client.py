#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Minimal MCP-over-HTTP (streamable) client for the Joby gateway.

Quincy uses this to reach Polarion read-only through the same gateway Duke uses.
The bearer token is NEVER hardcoded here or printed: it is read at call time from
the polarion_expert role's .mcp.json (already on disk, the configured credential).

Stdlib only (urllib). Handles both application/json and text/event-stream replies.
"""
import os, json, urllib.request, urllib.error

import config as C

GATEWAY_URL = "https://mcp-gateway.sw.az.joby.aero/mcp"
ROLE_MCP = os.path.join(C.ROLES, "polarion_expert", ".mcp.json")


def _load_token():
    with open(ROLE_MCP, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    auth = cfg["mcpServers"]["gateway"]["headers"]["Authorization"]
    return auth.split(None, 1)[1] if auth.lower().startswith("bearer ") else auth


class Gateway:
    def __init__(self, url=GATEWAY_URL, token=None, timeout=60):
        self.url = url
        self._token = token or _load_token()
        self.timeout = timeout
        self.session_id = None
        self._id = 0

    def _headers(self):
        h = {
            "Authorization": "Bearer %s" % self._token,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.session_id:
            h["Mcp-Session-Id"] = self.session_id
        return h

    def _post(self, payload):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(self.url, data=data, headers=self._headers(), method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            sid = resp.headers.get("Mcp-Session-Id")
            if sid:
                self.session_id = sid
            body = resp.read().decode("utf-8", "replace")
            ctype = resp.headers.get("Content-Type", "")
        return self._parse(body, ctype)

    @staticmethod
    def _parse(body, ctype):
        if "text/event-stream" in ctype:
            # concatenate JSON from data: lines; return the last message with a result/error
            msgs = []
            for line in body.splitlines():
                line = line.strip()
                if line.startswith("data:"):
                    chunk = line[5:].strip()
                    if chunk and chunk != "[DONE]":
                        try:
                            msgs.append(json.loads(chunk))
                        except ValueError:
                            pass
            for m in reversed(msgs):
                if "result" in m or "error" in m:
                    return m
            return msgs[-1] if msgs else {}
        return json.loads(body) if body.strip() else {}

    def _notify(self, method, params=None):
        data = json.dumps({"jsonrpc": "2.0", "method": method, "params": params or {}}).encode("utf-8")
        req = urllib.request.Request(self.url, data=data, headers=self._headers(), method="POST")
        try:
            urllib.request.urlopen(req, timeout=self.timeout).read()
        except urllib.error.HTTPError:
            pass

    def _rpc(self, method, params):
        self._id += 1
        msg = self._parse_result(self._post(
            {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params}))
        return msg

    @staticmethod
    def _parse_result(msg):
        if isinstance(msg, dict) and "error" in msg:
            raise RuntimeError("gateway error: %s" % json.dumps(msg["error"])[:400])
        return msg.get("result", msg) if isinstance(msg, dict) else msg

    def initialize(self):
        res = self._rpc("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "quincy", "version": "1"},
        })
        self._notify("notifications/initialized")
        return res

    def list_tools(self):
        return self._rpc("tools/list", {}).get("tools", [])

    def call_tool(self, name, arguments):
        res = self._rpc("tools/call", {"name": name, "arguments": arguments})
        return res  # {content:[...], structuredContent?, isError?}


def _text_of(call_result):
    """Flatten a tools/call result into text + any structuredContent."""
    if not isinstance(call_result, dict):
        return str(call_result), None
    parts = []
    for c in call_result.get("content", []) or []:
        if c.get("type") == "text":
            parts.append(c.get("text", ""))
    return "\n".join(parts), call_result.get("structuredContent")


if __name__ == "__main__":
    import sys
    g = Gateway()
    g.initialize()
    tools = g.list_tools()
    print("TOOLS (%d):" % len(tools))
    for t in tools:
        if "polarion" in t.get("name", "").lower() or "gateway" in t.get("name", "").lower():
            print("  -", t.get("name"))
    # probe query shape
    q = sys.argv[1] if len(sys.argv) > 1 else "updated:[20261201 TO 20261215]"
    print("\nPROBE polarion_query_work_items query=%r project=S4SYSV limit=5" % q)
    try:
        res = g.call_tool("polarion_query_work_items",
                          {"query": q, "project_id": "S4SYSV", "limit": 5})
        text, struct = _text_of(res)
        print("isError:", res.get("isError"))
        print("text (first 1500):\n", text[:1500])
        if struct is not None:
            print("structuredContent (first 1200):\n", json.dumps(struct, ensure_ascii=False)[:1200])
    except Exception as e:
        print("query failed:", e)
