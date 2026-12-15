#!/usr/bin/env python3

"""Minimal TeamCity REST client for the scitl2 analytics POC (stdlib only).

Handles the S3 pre-signed redirect quirk: artifact content 302-redirects to an
S3 URL that carries its own auth in the query string, so our Bearer header must
be dropped on the redirect hop or S3 returns 400 InvalidArgument.
"""
import io
import json
import ssl
import urllib.error
import urllib.request
import zipfile

from env import load_env


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class TeamCity:
    def __init__(self, base=None, token=None):
        env = load_env()
        self.base = (base or env["TEAMCITY_URL"]).rstrip("/")
        self.token = token or env["TEAMCITY_TOKEN"]
        ctx = ssl.create_default_context()
        self._opener = urllib.request.build_opener(
            _NoRedirect, urllib.request.HTTPSHandler(context=ctx)
        )

    def _open(self, url, headers, timeout):
        req = urllib.request.Request(url, headers=headers)
        return self._opener.open(req, timeout=timeout)

    def get_json(self, path):
        url = path if path.startswith("http") else f"{self.base}{path}"
        hdr = {"Authorization": f"Bearer {self.token}", "Accept": "application/json"}
        with self._open(url, hdr, 60) as resp:
            return json.loads(resp.read())

    def get_bytes(self, path):
        """GET following redirects, dropping our auth header on the S3 hop."""
        url = path if path.startswith("http") else f"{self.base}{path}"
        hdr = {"Authorization": f"Bearer {self.token}"}
        for _ in range(5):
            try:
                with self._open(url, hdr, 120) as resp:
                    return resp.read()
            except urllib.error.HTTPError as e:
                if e.code in (301, 302, 303, 307, 308):
                    url = e.headers["Location"]
                    hdr = {}  # redirect target carries its own auth
                    continue
                raise
        raise RuntimeError("too many redirects")

    def artifact_zip(self, build_id, artifact_path):
        """Download a .zip artifact and return an open ZipFile."""
        raw = self.get_bytes(
            f"/app/rest/builds/id:{build_id}/artifacts/content/{artifact_path}"
        )
        return zipfile.ZipFile(io.BytesIO(raw))

    def artifact_children(self, build_id, path=""):
        """List one artifact directory's immediate children."""
        data = self.get_json(f"/app/rest/builds/id:{build_id}/artifacts/children/{path}")
        return data.get("file", [])
