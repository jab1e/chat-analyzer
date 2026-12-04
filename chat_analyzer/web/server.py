"""Zero-dependency local web server for variable-first chat analysis."""

from collections import OrderedDict
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse
import uuid
import webbrowser

from ..analysis import ChatAnalyzer
from ..models import VARIABLE_CATALOG
from ..parsers import ChatParser
from ..privacy import PrivacyWrapper
from ..reporting import DOCX_AVAILABLE, HtmlReportGenerator, ReportGenerator, markdown_to_docx
from ..research import RESEARCH_STACK_AVAILABLE, enrich_results_with_research

_STATIC_DIR = Path(__file__).resolve().parent / "static"
_MAX_CACHE = 10
_CACHE_LOCK = threading.Lock()
_REPORT_CACHE: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()


def _cache_report(report_id: str, payload: Dict[str, Any]) -> None:
    with _CACHE_LOCK:
        _REPORT_CACHE[report_id] = payload
        _REPORT_CACHE.move_to_end(report_id)
        while len(_REPORT_CACHE) > _MAX_CACHE:
            _REPORT_CACHE.popitem(last=False)


def _get_cached_report(report_id: str) -> Optional[Dict[str, Any]]:
    with _CACHE_LOCK:
        return _REPORT_CACHE.get(report_id)


def run_analysis_pipeline(
    *,
    filename: str,
    content: str,
    selected_variables: List[str],
    anonymize: bool = True,
) -> Dict[str, Any]:
    """Parse chat text, run selected variables, and prepare HTML + Markdown for DOCX."""
    if not content or not content.strip():
        raise ValueError("Isi file chat kosong.")
    if not selected_variables:
        raise ValueError("Pilih minimal satu variabel analisis terlebih dahulu.")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir) / (Path(filename).name or "chat.txt")
        tmp_path.write_text(content, encoding="utf-8")

        parser = ChatParser()
        if anonymize:
            wrapper = PrivacyWrapper(tmp_path)
            anon_path = wrapper.anonymize()
            messages = parser.parse_file(anon_path)
            parser.source_file = "[ANONYMIZED_SOURCE]"
        else:
            messages = parser.parse_file(tmp_path)
            parser.source_file = Path(filename).name or "chat.txt"

    analyzer = ChatAnalyzer(messages, parser.participants, all_messages=parser.all_messages)
    results = analyzer.run_selected(selected_variables)
    if RESEARCH_STACK_AVAILABLE:
        results = enrich_results_with_research(results)

    html_report = HtmlReportGenerator(results, parser).generate()
    md_report = ReportGenerator(results, parser).generate()

    report_id = uuid.uuid4().hex[:12]
    stem = Path(filename).stem or "chat_analysis"
    _cache_report(
        report_id,
        {
            "stem": stem,
            "html": html_report,
            "markdown": md_report,
        },
    )

    period_str = "N/A"
    if parser.messages:
        period_str = f"{parser.messages[0].timestamp.strftime('%d %b %Y')} – {parser.messages[-1].timestamp.strftime('%d %b %Y')}"

    return {
        "report_id": report_id,
        "docx_available": DOCX_AVAILABLE,
        "summary": {
            "filename": "[ANONYMIZED_SOURCE]" if anonymize else (Path(filename).name or "chat.txt"),
            "period": period_str,
            "total_messages": len(parser.messages),
            "participants": sorted(parser.participants),
            "format_detected": parser.format_detected,
            "variables_count": len(results),
        },
        "results": [
            {
                "key": r.key,
                "name": r.name,
                "description": r.description,
                "insight": r.insight,
                "recommendation": r.recommendation,
                "findings": r.findings,
                "research_evidence": r.research_evidence,
            }
            for r in results
        ],
    }


class ChatAnalyzerHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the local Chat Analyzer Web UI."""

    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep console clean

    def _send_json(self, status: int, data: Any) -> None:
        raw = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(self, status: int, content_type: str, data: bytes, filename: Optional[str] = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            index_file = _STATIC_DIR / "index.html"
            if not index_file.exists():
                self._send_json(404, {"error": "UI not found"})
                return
            self._send_bytes(200, "text/html; charset=utf-8", index_file.read_bytes())
            return

        if parsed.path == "/api/variables":
            self._send_json(
                200,
                {
                    "docx_available": DOCX_AVAILABLE,
                    "variables": [asdict(v) for v in VARIABLE_CATALOG],
                },
            )
            return

        if parsed.path == "/api/export/html":
            qs = parse_qs(parsed.query)
            report_id = (qs.get("id") or [""])[0]
            cached = _get_cached_report(report_id)
            if not cached:
                self._send_json(404, {"error": "Laporan tidak ditemukan atau sudah kedaluwarsa."})
                return
            self._send_bytes(
                200,
                "text/html; charset=utf-8",
                cached["html"].encode("utf-8"),
                filename=f"{cached['stem']}_report.html",
            )
            return

        if parsed.path == "/api/export/docx":
            qs = parse_qs(parsed.query)
            report_id = (qs.get("id") or [""])[0]
            cached = _get_cached_report(report_id)
            if not cached:
                self._send_json(404, {"error": "Laporan tidak ditemukan atau sudah kedaluwarsa."})
                return
            if not DOCX_AVAILABLE:
                self._send_json(400, {"error": "python-docx belum terpasang di environment Python."})
                return
            with tempfile.TemporaryDirectory() as tmpdir:
                out_path = Path(tmpdir) / "report.docx"
                markdown_to_docx(cached["markdown"], out_path)
                docx_bytes = out_path.read_bytes()
            self._send_bytes(
                200,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                docx_bytes,
                filename=f"{cached['stem']}_report.docx",
            )
            return

        self._send_json(404, {"error": "Endpoint tidak ditemukan"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/analyze":
            self._send_json(404, {"error": "Endpoint tidak ditemukan"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(raw_body)
            result = run_analysis_pipeline(
                filename=str(payload.get("filename") or "chat.txt"),
                content=str(payload.get("content") or ""),
                selected_variables=list(payload.get("selected_variables") or []),
                anonymize=bool(payload.get("anonymize", True)),
            )
            self._send_json(200, result)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
        except Exception as exc:
            self._send_json(500, {"error": f"Gagal memproses analisis: {exc}"})


def create_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """Create configured local HTTP server (port=0 picks a free ephemeral port)."""
    return ThreadingHTTPServer((host, port), ChatAnalyzerHandler)


def run_web_server(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    """Start local web server and optionally open the browser."""
    server = create_server(host=host, port=port)
    actual_port = server.server_address[1]
    url = f"http://{host}:{actual_port}/"
    print(f"Chat Analyzer Web UI berjalan di {url}")
    print("Tekan Ctrl+C untuk berhenti. Semua data diproses 100% lokal di perangkat Anda.")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
