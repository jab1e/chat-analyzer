"""Tests for strict 2-participant verification and pasted ex-chat block filtering."""

import json
import threading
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
