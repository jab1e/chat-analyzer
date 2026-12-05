"""Zero-dependency local web server for variable-first chat analysis."""

from collections import Counter, OrderedDict
from dataclasses import asdict
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import tempfile
import threading
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse
import uuid
import webbrowser

from ..analysis import ChatAnalyzer
from ..evidence import EvidenceConfig
from ..models import VARIABLE_CATALOG
from ..parsers import ChatParser
from ..privacy import PrivacyWrapper
from ..reporting import DOCX_AVAILABLE, HtmlReportGenerator, ReportGenerator, markdown_to_docx
from ..research import RESEARCH_STACK_AVAILABLE, enrich_results_with_research

_STATIC_DIR = Path(__file__).resolve().parent / "static"
_MAX_CACHE = 10
_MAX_BODY_BYTES = 50 * 1024 * 1024  # 50 MB limit to prevent memory DoS
_CACHE_LOCK = threading.Lock()
_REPORT_CACHE: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()


def _sanitize_stem(stem: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", (stem or "").strip()).strip("._-")
    return (cleaned or "chat_analysis")[:80]


def _redact_evidence_snippets(results: List[Any], sender_map: Dict[str, str]) -> None:
    """Redact original sender names, phone numbers, and emails from sample_evidence snippets."""
    names = sorted((k for k in sender_map if k), key=len, reverse=True)
    lower_map = {k.lower(): v for k, v in sender_map.items() if k}
    name_re = re.compile("|".join(re.escape(n) for n in names), re.IGNORECASE) if names else None
    phone_re = re.compile(r"(?<!\d)(?:\+?\d[\d\s-]{7,15}\d)(?!\d)")
    email_re = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
    for r in results:
        findings = getattr(r, "findings", None)
        if not isinstance(findings, dict):
            continue
        ev_list = findings.get("sample_evidence")
        if not isinstance(ev_list, list):
            continue
        for item in ev_list:
            if isinstance(item, dict) and isinstance(item.get("snippet"), str):
                txt = item["snippet"]
                if name_re:
                    txt = name_re.sub(lambda m: lower_map.get(m.group(0).lower(), "[PESERTA]"), txt)
                txt = email_re.sub("[EMAIL]", txt)
                txt = phone_re.sub("[NOMOR]", txt)
                item["snippet"] = txt


def _cache_report(report_id: str, payload: Dict[str, Any]) -> None:
    with _CACHE_LOCK:
        _REPORT_CACHE[report_id] = payload
        _REPORT_CACHE.move_to_end(report_id)
        while len(_REPORT_CACHE) > _MAX_CACHE:
            _REPORT_CACHE.popitem(last=False)


def _get_cached_report(report_id: str) -> Optional[Dict[str, Any]]:
    with _CACHE_LOCK:
        return _REPORT_CACHE.get(report_id)


def filter_dyad_messages(
    messages: List[Any],
    *,
    allowed_participants: Optional[List[str]] = None,
    drop_backdated_blocks: bool = True,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Tuple[List[Any], Dict[str, int]]:
    """Exclude backdated copy-paste blocks, non-selected senders, and out-of-range dates."""
    ordered = sorted(messages, key=lambda m: getattr(m, "line_number", 0))
    running_max_ts = None
    one_day = timedelta(hours=24)
    allowed_set = set(allowed_participants) if allowed_participants else None
    start_d = datetime.strptime(start_date, "%Y-%m-%d").date() if start_date else None
    end_d = datetime.strptime(end_date, "%Y-%m-%d").date() if end_date else None
    if start_d and end_d and start_d > end_d:
        raise ValueError("Tanggal mulai tidak boleh melewati tanggal selesai.")

    kept: List[Any] = []
    filtered_backdated = 0
    filtered_other_senders = 0
    filtered_by_date = 0

    for idx, msg in enumerate(ordered):
        ts = msg.timestamp
        is_backdated = (
            idx >= 3
            and running_max_ts is not None
            and ts.tzinfo == running_max_ts.tzinfo
            and (running_max_ts - ts) > one_day
        )
        if drop_backdated_blocks and is_backdated:
            filtered_backdated += 1
            continue
        if allowed_set is not None and msg.sender not in allowed_set:
            filtered_other_senders += 1
            continue
        if not is_backdated and (running_max_ts is None or (ts.tzinfo == running_max_ts.tzinfo and ts > running_max_ts)):
            running_max_ts = ts
        msg_date = ts.date()
        if (start_d is not None and msg_date < start_d) or (end_d is not None and msg_date > end_d):
            filtered_by_date += 1
            continue
        kept.append(msg)

    kept.sort(key=lambda m: (m.timestamp.replace(tzinfo=None) if m.timestamp.tzinfo else m.timestamp))
    return kept, {
        "filtered_backdated": filtered_backdated,
        "filtered_other_senders": filtered_other_senders,
        "filtered_by_date": filtered_by_date,
        "total_filtered": filtered_backdated + filtered_other_senders + filtered_by_date,
    }


def inspect_chat_participants(*, filename: str, content: str) -> Dict[str, Any]:
    """Quickly inspect all senders and backdated copy-paste blocks in a chat export."""
    if not content or not content.strip():
        raise ValueError("Isi file chat kosong.")
    with tempfile.TemporaryDirectory() as tmpdir:
        safe_fname = _sanitize_stem(Path(filename).stem) + ".txt"
        tmp_path = Path(tmpdir) / safe_fname
        tmp_path.write_text(content, encoding="utf-8")
        parser = ChatParser()
        messages = parser.parse_file(tmp_path)

    counts = Counter(m.sender for m in messages)
    ordered = sorted(messages, key=lambda m: getattr(m, "line_number", 0))
    running_max_ts = None
    one_day = timedelta(hours=24)
    backdated_count = 0
    min_d = None
    max_d = None
    for idx, msg in enumerate(ordered):
        ts = msg.timestamp
        is_backdated = (
            idx >= 3
            and running_max_ts is not None
            and ts.tzinfo == running_max_ts.tzinfo
            and (running_max_ts - ts) > one_day
        )
        if is_backdated:
            backdated_count += 1
        else:
            if running_max_ts is None or (ts.tzinfo == running_max_ts.tzinfo and ts > running_max_ts):
                running_max_ts = ts
            d = ts.date()
            if min_d is None or d < min_d:
                min_d = d
            if max_d is None or d > max_d:
                max_d = d

    sorted_senders = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    return {
        "total_messages": len(messages),
        "backdated_count": backdated_count,
        "min_date": min_d.strftime("%Y-%m-%d") if min_d else None,
        "max_date": max_d.strftime("%Y-%m-%d") if max_d else None,
        "participants": [
            {"name": name, "count": cnt, "is_top_two": idx < 2}
            for idx, (name, cnt) in enumerate(sorted_senders)
        ],
    }


def run_analysis_pipeline(
    *,
    filename: str,
    content: str,
    selected_variables: List[str],
    anonymize: bool = True,
    allowed_participants: Optional[List[str]] = None,
    drop_backdated_blocks: bool = True,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Parse chat text, filter to verified dyad, run selected variables, and prepare HTML + DOCX."""
    if not content or not content.strip():
        raise ValueError("Isi file chat kosong.")
    if not selected_variables:
        raise ValueError("Pilih minimal satu variabel analisis terlebih dahulu.")

    sender_map: Dict[str, str] = {}
    with tempfile.TemporaryDirectory() as tmpdir:
        safe_fname = _sanitize_stem(Path(filename).stem) + ".txt"
        tmp_path = Path(tmpdir) / safe_fname
        tmp_path.write_text(content, encoding="utf-8")

        parser = ChatParser()
        if anonymize and not allowed_participants and not drop_backdated_blocks and not start_date and not end_date:
            wrapper = PrivacyWrapper(tmp_path)
            anon_path = wrapper.anonymize()
            messages = parser.parse_file(anon_path)
            sender_map = dict(wrapper.build_evidence_anonymization_map() or getattr(wrapper, "name_mapping", {}) or {})
            parser.source_file = "[ANONYMIZED_SOURCE]"
            filter_stats = {"filtered_backdated": 0, "filtered_other_senders": 0, "total_filtered": 0}
        else:
            raw_messages = parser.parse_file(tmp_path)
            messages, filter_stats = filter_dyad_messages(
                raw_messages,
                allowed_participants=allowed_participants,
                drop_backdated_blocks=drop_backdated_blocks,
                start_date=start_date,
                end_date=end_date,
            )
            if not messages:
                raise ValueError("Tidak ada pesan yang tersisa setelah disaring (periksa rentang tanggal atau peserta).")
            if anonymize:
                letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                for m in messages:
                    if m.sender not in sender_map:
                        idx = len(sender_map)
                        sender_map[m.sender] = letters[idx] if idx < len(letters) else f"P{idx + 1}"
                    m.sender = sender_map[m.sender]
                parser.source_file = "[ANONYMIZED_SOURCE]"
            else:
                parser.source_file = safe_fname
            parser.messages = messages
            parser.all_messages = messages
            parser.participants = set(m.sender for m in messages)

    ev_cfg = EvidenceConfig(anonymization_map=sender_map) if (anonymize and sender_map) else None
    analyzer = ChatAnalyzer(messages, parser.participants, all_messages=parser.all_messages, evidence_config=ev_cfg)
    results = analyzer.run_selected(selected_variables)
    if RESEARCH_STACK_AVAILABLE:
        results = enrich_results_with_research(results)
    if anonymize:
        _redact_evidence_snippets(results, sender_map)

    html_report = HtmlReportGenerator(results, parser).generate()
    md_report = ReportGenerator(results, parser).generate()

    report_id = uuid.uuid4().hex[:12]
    stem = "chat_anonim" if anonymize else _sanitize_stem(Path(safe_fname).stem)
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
            "filter_stats": filter_stats,
        },
        "results": [
            {
                "key": r.key,
                "name": r.name,
                "description": r.description,
                "insight": r.insight,
                "recommendation": r.recommendation,
                "findings": r.findings,
                "sample_evidence": (
                    r.findings.get("sample_evidence", [])
                    if isinstance(r.findings, dict) and isinstance(r.findings.get("sample_evidence"), list)
                    else []
                ),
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

    def _is_allowed_local_host(self) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        if not host:
            return True
        if host.startswith("["):
            hostname = host[1:].split("]", 1)[0]
        else:
            hostname = host.split(":", 1)[0]
        return hostname in ("127.0.0.1", "localhost", "::1")

    def _send_bytes(self, status: int, content_type: str, data: bytes, filename: Optional[str] = None, no_store: bool = False) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if no_store:
            self.send_header("Cache-Control", "no-store")
        if filename:
            safe_name = re.sub(r'[\r\n"\\/]+', "_", filename).strip() or "download"
            self.send_header("Content-Disposition", f'attachment; filename="{safe_name}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if not self._is_allowed_local_host():
            self._send_json(403, {"error": "Host tidak diizinkan"})
            return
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
                no_store=True,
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
                no_store=True,
            )
            return

        self._send_json(404, {"error": "Endpoint tidak ditemukan"})

    def do_POST(self) -> None:
        if not self._is_allowed_local_host():
            self._send_json(403, {"error": "Host tidak diizinkan"})
            return
        parsed = urlparse(self.path)
        if parsed.path not in ("/api/analyze", "/api/inspect"):
            self._send_json(404, {"error": "Endpoint tidak ditemukan"})
            return
        ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if ctype != "application/json":
            self._send_json(415, {"error": "Content-Type harus application/json"})
            return

        try:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "Content-Length tidak valid"})
                return
            if length < 0 or length > _MAX_BODY_BYTES:
                self._send_json(413, {"error": "Ukuran payload melebihi batas maksimum 50 MB."})
                return
            raw_body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(raw_body)
            if parsed.path == "/api/inspect":
                info = inspect_chat_participants(
                    filename=str(payload.get("filename") or "chat.txt"),
                    content=str(payload.get("content") or ""),
                )
                self._send_json(200, info)
                return

            result = run_analysis_pipeline(
                filename=str(payload.get("filename") or "chat.txt"),
                content=str(payload.get("content") or ""),
                selected_variables=list(payload.get("selected_variables") or []),
                anonymize=bool(payload.get("anonymize", True)),
                allowed_participants=payload.get("allowed_participants"),
                drop_backdated_blocks=bool(payload.get("drop_backdated_blocks", True)),
                start_date=payload.get("start_date") or None,
                end_date=payload.get("end_date") or None,
            )
            self._send_json(200, result)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
        except Exception:
            self._send_json(500, {"error": "Terjadi kesalahan internal saat memproses analisis."})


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
