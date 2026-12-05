"""Tests for strict 2-participant verification and pasted ex-chat block filtering."""

import json
import threading
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from chat_analyzer.models import AnalysisKey
from chat_analyzer.web import create_server


SAMPLE_WITH_PASTED_EX = """01/04/25 09.00 - Budi: Pagi sayang, udah bangun?
01/04/25 09.02 - Ani: Pagi juga, baru selesai siap-siap
01/04/25 09.05 - Budi: Ini aku lihat chat lama kemarin ya
12/01/24 22.10 - Mantan: Kamu masih marah ya?
12/01/24 22.12 - Ani: Udah ya aku capek bahas ini terus
01/04/25 09.07 - Ani: Oh itu chat lama banget, jangan dipikirin ya
01/04/25 09.09 - Budi: Oke makasih udah jelasin
"""


def test_inspect_and_filter_pasted_ex_chat():
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base_url = f"http://127.0.0.1:{port}"
        opener = build_opener(ProxyHandler({}))

        inspect_req = Request(
            f"{base_url}/api/inspect",
            data=json.dumps({"filename": "chat.txt", "content": SAMPLE_WITH_PASTED_EX}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(inspect_req) as resp:
            assert resp.status == 200
            info = json.loads(resp.read().decode("utf-8"))
            assert info["backdated_count"] == 2
            top_two = [p["name"] for p in info["participants"] if p["is_top_two"]]
            assert set(top_two) == {"Ani", "Budi"}

        analyze_req = Request(
            f"{base_url}/api/analyze",
            data=json.dumps(
                {
                    "filename": "chat.txt",
                    "content": SAMPLE_WITH_PASTED_EX,
                    "selected_variables": [AnalysisKey.CONFLICT_REPAIR_RATIO],
                    "anonymize": True,
                    "allowed_participants": ["Ani", "Budi"],
                    "drop_backdated_blocks": True,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(analyze_req) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["summary"]["participants"] == ["A", "B"]
            assert data["summary"]["total_messages"] == 5
            assert data["summary"]["filter_stats"]["filtered_backdated"] == 2
            assert data["summary"]["filter_stats"]["total_filtered"] == 2
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_date_range_filtering_in_inspect_and_analyze():
    sample_chat = """01/03/25 09.00 - Budi: Awal Maret nih
02/03/25 09.05 - Ani: Iya semangat ya
15/03/25 10.00 - Budi: Pertengahan Maret
16/03/25 10.05 - Ani: Masih lanjut ngobrol
01/04/25 11.00 - Budi: Sudah April nih
02/04/25 11.05 - Ani: Mantap
"""
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base_url = f"http://127.0.0.1:{port}"
        opener = build_opener(ProxyHandler({}))

        inspect_req = Request(
            f"{base_url}/api/inspect",
            data=json.dumps({"filename": "chat.txt", "content": sample_chat}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(inspect_req) as resp:
            info = json.loads(resp.read().decode("utf-8"))
            assert info["min_date"] == "2025-03-01"
            assert info["max_date"] == "2025-04-02"

        analyze_req = Request(
            f"{base_url}/api/analyze",
            data=json.dumps(
                {
                    "filename": "chat.txt",
                    "content": sample_chat,
                    "selected_variables": [AnalysisKey.CONFLICT_REPAIR_RATIO],
                    "anonymize": True,
                    "allowed_participants": ["Ani", "Budi"],
                    "drop_backdated_blocks": True,
                    "start_date": "2025-03-10",
                    "end_date": "2025-03-20",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(analyze_req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            assert data["summary"]["total_messages"] == 2
            assert data["summary"]["filter_stats"]["filtered_by_date"] == 4
            assert data["summary"]["filter_stats"]["total_filtered"] == 4
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_server_security_and_anonymize_privacy():
    sample_chat = """01/04/25 09.00 - Budi: Aku marah dan kesal sama Budi telp 081234567890 ya
01/04/25 09.01 - Ani: Aku juga kecewa dan marah sama kamu
01/04/25 09.02 - Ani: Maaf ya Budi aku salah, yuk baikan
"""
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base_url = f"http://127.0.0.1:{port}"
        opener = build_opener(ProxyHandler({}))

        # 1. Reject non-JSON Content-Type
        bad_ctype = Request(
            f"{base_url}/api/inspect",
            data=b"{}",
            headers={"Content-Type": "text/plain"},
            method="POST",
        )
        try:
            opener.open(bad_ctype)
            assert False, "Expected 415"
        except HTTPError as err:
            assert err.code == 415

        # 2. Reject untrusted Host header (DNS rebinding guard)
        bad_host = Request(
            f"{base_url}/api/inspect",
            data=b"{}",
            headers={"Content-Type": "application/json", "Host": "evil.example:8765"},
            method="POST",
        )
        try:
            opener.open(bad_host)
            assert False, "Expected 403"
        except HTTPError as err:
            assert err.code == 403

        # 3. Anonymized export hides contact name in filename and redacts PII in sample_evidence
        anon_req = Request(
            f"{base_url}/api/analyze",
            data=json.dumps(
                {
                    "filename": "WhatsApp Chat with Budi.txt",
                    "content": sample_chat,
                    "selected_variables": [AnalysisKey.CONFLICT_REPAIR_RATIO],
                    "anonymize": True,
                    "allowed_participants": ["Ani", "Budi"],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(anon_req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            rid = data["report_id"]
            ev = data["results"][0]["findings"]["sample_evidence"]
            assert ev and "Budi" not in ev[0]["snippet"]
            assert "081234567890" not in ev[0]["snippet"]

        with opener.open(f"{base_url}/api/export/html?id={rid}") as dl:
            cd = dl.headers.get("Content-Disposition", "")
            assert "chat_anonim_report.html" in cd
            assert "Budi" not in cd

        # 4. Header injection attempt in non-anonymized filename is sanitized
        inj_req = Request(
            f"{base_url}/api/analyze",
            data=json.dumps(
                {
                    "filename": 'evil"\r\nX-Injected: 1.txt',
                    "content": sample_chat,
                    "selected_variables": [AnalysisKey.CONFLICT_REPAIR_RATIO],
                    "anonymize": False,
                    "allowed_participants": ["Ani", "Budi"],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(inj_req) as resp:
            rid2 = json.loads(resp.read().decode("utf-8"))["report_id"]
        with opener.open(f"{base_url}/api/export/html?id={rid2}") as dl2:
            assert dl2.headers.get("X-Injected") is None
            cd2 = dl2.headers.get("Content-Disposition", "")
            assert "\r" not in cd2 and "\n" not in cd2
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_server_get_root_404_413_host_cache_control_and_privacy_wrapper():
    import http.client

    sample_chat = (
        "01/04/25 09.00 - Budi: Aku marah dan kesal sama Budi telp 081234567890 ya\n"
        "01/04/25 09.01 - Ani: Aku juga kecewa dan marah sama kamu\n"
        "01/04/25 09.02 - Ani: Maaf ya Budi aku salah, yuk baikan\n"
    )
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base_url = f"http://127.0.0.1:{port}"
        opener = build_opener(ProxyHandler({}))

        # 1. GET / serves HTML UI
        with opener.open(f"{base_url}/") as resp:
            assert resp.status == 200
            body = resp.read().decode("utf-8")
            assert "<!DOCTYPE html>" in body

        # 2. do_GET Host check rejects untrusted Host
        bad_get_host = Request(
            f"{base_url}/",
            headers={"Host": "evil.example:8765"},
            method="GET",
        )
        try:
            opener.open(bad_get_host)
            assert False, "Expected 403 on untrusted GET Host"
        except HTTPError as err:
            assert err.code == 403

        # 3. 404 for missing export id
        for endpoint in ("html", "docx"):
            try:
                opener.open(f"{base_url}/api/export/{endpoint}?id=missing_id_123")
                assert False, f"Expected 404 for missing {endpoint} export id"
            except HTTPError as err:
                assert err.code == 404

        # 4. 413 for oversized Content-Length
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.putrequest("POST", "/api/inspect")
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", str(60 * 1024 * 1024))
            conn.endheaders()
            resp_413 = conn.getresponse()
            assert resp_413.status == 413
            resp_413.read()
        finally:
            conn.close()

        # 5. PrivacyWrapper name_mapping + EvidenceConfig redaction when allowed_participants is omitted
        anon_req = Request(
            f"{base_url}/api/analyze",
            data=json.dumps(
                {
                    "filename": "WhatsApp Chat with Budi.txt",
                    "content": sample_chat,
                    "selected_variables": [AnalysisKey.CONFLICT_REPAIR_RATIO],
                    "anonymize": True,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(anon_req) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            rid = data["report_id"]
            assert set(data["summary"]["participants"]) == {"A", "B"}
            ev = data["results"][0]["findings"]["sample_evidence"]
            assert ev
            for item in ev:
                assert "Budi" not in item["snippet"]
                assert "Ani" not in item["snippet"]
                assert "081234567890" not in item["snippet"]

        # 6. Cache-Control: no-store on /api/export/*
        with opener.open(f"{base_url}/api/export/html?id={rid}") as dl_html:
            assert dl_html.status == 200
            assert dl_html.headers.get("Cache-Control") == "no-store"

        from chat_analyzer.reporting import DOCX_AVAILABLE

        if DOCX_AVAILABLE:
            with opener.open(f"{base_url}/api/export/docx?id={rid}") as dl_docx:
                assert dl_docx.status == 200
                assert dl_docx.headers.get("Cache-Control") == "no-store"
                assert dl_docx.read(2) == b"PK"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
