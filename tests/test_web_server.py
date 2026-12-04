"""Tests for the local variable-first Web UI server."""

import json
from pathlib import Path
import threading
from urllib.request import ProxyHandler, Request, build_opener

from chat_analyzer.models import AnalysisKey
from chat_analyzer.reporting import DOCX_AVAILABLE
from chat_analyzer.web import create_server


def test_web_server_variables_analyze_and_exports():
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base_url = f"http://127.0.0.1:{port}"
        opener = build_opener(ProxyHandler({}))

        with opener.open(f"{base_url}/api/variables") as resp:
            assert resp.status == 200
            vars_data = json.loads(resp.read().decode("utf-8"))
            keys = {v["key"] for v in vars_data["variables"]}
            assert AnalysisKey.CONFLICT_REPAIR_RATIO in keys
            assert AnalysisKey.LINGUISTIC_STYLE_MATCHING in keys
            assert AnalysisKey.RESPONSIVENESS_CLOSENESS in keys

        sample_text = Path("chat_analyzer/sample_chat.txt").read_text(encoding="utf-8")
        payload = json.dumps(
            {
                "filename": "sample_chat.txt",
                "content": sample_text,
                "selected_variables": [
                    AnalysisKey.CONFLICT_REPAIR_RATIO,
                    AnalysisKey.LINGUISTIC_STYLE_MATCHING,
                ],
                "anonymize": True,
            }
        ).encode("utf-8")

        req = Request(
            f"{base_url}/api/analyze",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert len(data["results"]) == 2
            assert data["summary"]["variables_count"] == 2
            assert data["summary"]["participants"] == ["A", "B"]
            report_id = data["report_id"]

        with opener.open(f"{base_url}/api/export/html?id={report_id}") as resp:
            assert resp.status == 200
            html_bytes = resp.read().decode("utf-8")
            assert "<!DOCTYPE html>" in html_bytes

        if DOCX_AVAILABLE:
            with opener.open(f"{base_url}/api/export/docx?id={report_id}") as resp:
                assert resp.status == 200
                docx_bytes = resp.read()
                assert docx_bytes[:2] == b"PK"  # Valid ZIP/DOCX header
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
