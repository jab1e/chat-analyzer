"""Tests for conflict, closeness, and selective variable execution."""

from datetime import datetime, timedelta

from chat_analyzer.analysis import ChatAnalyzer
from chat_analyzer.models import AnalysisKey, Message, MessageType


def _mk_msg(idx: int, sender: str, content: str, ts: datetime) -> Message:
    return Message(
        timestamp=ts,
        sender=sender,
        content=content,
        raw_line=f"{ts:%d/%m/%y %H.%M} - {sender}: {content}",
        is_question="?" in content,
        word_count=len(content.split()),
        char_count=len(content),
        message_id=f"m{idx}",
        message_type=MessageType.TEXT,
        line_number=idx + 1,
        end_line_number=idx + 1,
    )


def test_lsm_and_selective_execution():
    base = datetime(2025, 4, 1, 9, 0)
    msgs = [
        _mk_msg(0, "A", "Aku lagi di rumah dan lagi makan siang", base),
        _mk_msg(1, "B", "Aku juga lagi di rumah dan baru makan", base + timedelta(minutes=2)),
        _mk_msg(2, "A", "Kamu nanti mau ke mana?", base + timedelta(minutes=4)),
        _mk_msg(3, "B", "Aku mau ke toko untuk beli buku", base + timedelta(minutes=6)),
    ]
    analyzer = ChatAnalyzer(msgs, {"A", "B"})
    selected = analyzer.run_selected([AnalysisKey.LINGUISTIC_STYLE_MATCHING])
    assert len(selected) == 1
    res = selected[0]
    assert res.key == AnalysisKey.LINGUISTIC_STYLE_MATCHING
    assert res.findings["available"] is True
    assert 0.0 <= res.findings["overall_lsm"] <= 1.0


def test_lsm_single_participant_graceful():
    base = datetime(2025, 4, 1, 9, 0)
    msgs = [_mk_msg(0, "A", "Halo aku di sini", base)]
    analyzer = ChatAnalyzer(msgs, {"A"})
    res = analyzer.analyze_linguistic_style_matching()
    assert res.findings["available"] is False


def test_conflict_marker_ratio_is_undefined_without_negative_matches():
    base = datetime(2025, 4, 2, 19, 0)
    msgs = [
        _mk_msg(0, "A", "Senang sekali, terima kasih ya", base),
        _mk_msg(1, "B", "Aku ikut senang dan makasih", base + timedelta(minutes=1)),
    ]
    result = ChatAnalyzer(msgs, {"A", "B"}).analyze_conflict_repair_ratio()
    assert result.findings["negative_messages"] == 0
    assert result.findings["positive_negative_ratio"] is None
    assert "gottman_reference_stable" not in result.findings
    assert "5:1" not in result.insight
    assert "5:1" not in result.recommendation
    assert "tidak mengukur" in result.description.lower()


def test_conflict_repair_ratio_detects_episode_and_repair():
    base = datetime(2025, 4, 2, 19, 0)
    msgs = [
        _mk_msg(0, "A", "Aku capek dan kecewa banget sama kamu", base),
        _mk_msg(1, "B", "Aku juga marah dan stress hari ini", base + timedelta(minutes=5)),
        _mk_msg(2, "A", "Maaf ya sayang, aku salah tadi kebawa emosi", base + timedelta(minutes=10)),
        _mk_msg(3, "B", "Makasih udah bilang, aku senang kita baikan ❤️", base + timedelta(minutes=15)),
    ]
    analyzer = ChatAnalyzer(msgs, {"A", "B"})
    res = analyzer.analyze_conflict_repair_ratio()
    assert res.key == AnalysisKey.CONFLICT_REPAIR_RATIO
    assert res.findings["conflict_episodes_count"] >= 1
    assert res.findings["repair_attempt_rate_pct"] == 100.0
    assert res.findings["positive_messages"] >= 1
    assert res.findings["negative_messages"] >= 2


def test_responsiveness_closeness_turns_toward():
    base = datetime(2025, 4, 3, 20, 0)
    msgs = [
        _mk_msg(0, "A", "Jujur aku lagi sedih banget hari ini", base),
        _mk_msg(1, "B", "Aku dengerin kok, cerita sini sama aku", base + timedelta(minutes=3)),
        _mk_msg(2, "A", "Aku khawatir soal kerjaan besok?", base + timedelta(minutes=6)),
        _mk_msg(3, "B", "ok", base + timedelta(minutes=10)),
    ]
    analyzer = ChatAnalyzer(msgs, {"A", "B"})
    res = analyzer.analyze_responsiveness_closeness()
    assert res.key == AnalysisKey.RESPONSIVENESS_CLOSENESS
    assert res.findings["total_bids"] == 2
    assert res.findings["total_turned_toward"] == 1
    assert res.findings["overall_responsiveness_pct"] == 50.0


def test_conflict_marker_ratio_is_undefined_without_any_lexical_hits():
    base = datetime(2025, 4, 4, 20, 0)
    msgs = [
        _mk_msg(0, "A", "Pesan biasa tentang jadwal", base),
        _mk_msg(1, "B", "Oke, sampai nanti", base + timedelta(minutes=1)),
    ]
    result = ChatAnalyzer(msgs, {"A", "B"}).analyze_conflict_repair_ratio()
    assert result.findings["positive_messages"] == 0
    assert result.findings["negative_messages"] == 0
    assert result.findings["positive_negative_ratio"] is None
    assert "tidak" in result.insight.lower() or "bukan" in result.insight.lower()


def test_conflict_repair_zero_episodes_returns_none_and_ignores_negative_sayang():
    base = datetime(2025, 4, 4, 20, 0)
    msgs = [
        _mk_msg(0, "A", "Sayang, aku kecewa banget sama sikapmu", base),
        _mk_msg(1, "B", "Aku capek dengerinnya", base + timedelta(hours=5)),
    ]
    analyzer = ChatAnalyzer(msgs, {"A", "B"})
    res = analyzer.analyze_conflict_repair_ratio()
    assert res.findings["conflict_episodes_count"] == 0
    assert res.findings["repair_attempt_rate_pct"] is None
    assert res.findings["post_conflict_rebound_rate_pct"] is None
    assert res.findings["per_sender"]["A"]["repair_attempts"] == 0


def test_demand_withdraw_and_shared_humor_and_capitalization():
    base = datetime(2025, 4, 5, 19, 0)
    msgs = [
        _mk_msg(0, "A", "Kenapa sih kamu diem aja?", base),
        _mk_msg(1, "A", "Aku kecewa nih", base + timedelta(minutes=1)),
        _mk_msg(2, "B", "ok", base + timedelta(minutes=3)),
        _mk_msg(3, "A", "Aku lulus sidang hari ini alhamdulillah!", base + timedelta(hours=2)),
        _mk_msg(4, "B", "Selamat ya sayang keren banget, ikut senang! 🎉", base + timedelta(hours=2, minutes=2)),
        _mk_msg(5, "A", "wkwkwk makasih ya", base + timedelta(hours=2, minutes=3)),
        _mk_msg(6, "B", "hahaha sama-sama ❤️", base + timedelta(hours=2, minutes=4)),
    ]
    analyzer = ChatAnalyzer(msgs, {"A", "B"})
    dw = analyzer.analyze_demand_withdraw_dry_text()
    assert dw.findings["total_dry_texts"] == 1
    assert dw.findings["demand_withdraw_episodes"] == 1

    resp = analyzer.analyze_responsiveness_closeness()
    assert resp.findings["capitalization_bids"] == 1
    assert resp.findings["capitalization_celebrated"] == 1
    assert resp.findings["capitalization_rate_pct"] == 100.0

    humor = analyzer.analyze_shared_humor_affection()
    assert humor.findings["humor_messages"] == 2
    assert humor.findings["reciprocal_laughter_count"] == 1
    assert humor.findings["affection_messages"] >= 2


def test_python_question_and_validation_without_question_mark(tmp_path):
    from chat_analyzer.parsers import ChatParser

    chat_file = tmp_path / "questions.txt"
    chat_file.write_text(
        "\n".join(
            [
                "05/04/25 19.00 - Budi: udah makan blm",
                "05/04/25 19.01 - Ani: belum",
                "05/04/25 19.02 - Budi: kamu lagi dimana",
                "05/04/25 19.03 - Ani: lagi di rumah aja, apa adanya kok",
                "05/04/25 19.04 - Budi: jadi pergi ga",
                "05/04/25 19.05 - Ani: nggak",
                "05/04/25 19.06 - Budi: kamu masih sayang kan",
                "05/04/25 19.07 - Ani: aku nggak tau kenapa dia gitu",
                "05/04/25 19.08 - Budi: sayang km tau carefoor ga",
            ]
        ),
        encoding="utf-8",
    )
    parser = ChatParser()
    msgs = parser.parse_file(chat_file)
    assert [m.is_question for m in msgs] == [True, False, True, False, True, False, True, False, True]

    analyzer = ChatAnalyzer(msgs, parser.participants, all_messages=msgs)
    val = analyzer.analyze_validation_seeking()
    assert val.findings["Budi"]["count"] == 1


def test_python_emotional_situation_and_gasi_question(tmp_path):
    from chat_analyzer.parsers import ChatParser

    chat_file = tmp_path / "calibrated.txt"
    chat_file.write_text(
        "\n".join(
            [
                "05/04/25 19.00 - Budi: wkkw lucu bgt syg 😭",
                "05/04/25 19.01 - Ani: awokawok lov u bub",
                "05/04/25 19.02 - Budi: bt besok makan apa ya",
                "05/04/25 19.03 - Ani: Perut sakit banget abis makan pedes",
                "05/04/25 19.04 - Budi: ini bukan gasi yg km cari",
                "05/04/25 19.05 - Ani: kamu nya to sayangku cintaku",
                "05/04/25 19.06 - Budi: km percaya ga be pas aku kls 11 pernah kerja",
                "05/04/25 19.06 - Budi: sayang aku dh di jogja",
                "05/04/25 19.06 - Budi: sayang aku dh sempro",
                "05/04/25 19.07 - Ani: Aku marah dan kesal sama kamu",
            ]
        ),
        encoding="utf-8",
    )
    parser = ChatParser()
    msgs = parser.parse_file(chat_file)
    assert msgs[4].is_question is True

    analyzer = ChatAnalyzer(msgs, parser.participants, all_messages=msgs)
    crr = analyzer.analyze_conflict_repair_ratio()
    assert crr.findings["negative_messages"] == 1
    assert crr.findings["external_stress_messages"] == 1
    assert crr.findings["dramatic_playful_messages"] >= 0

    val = analyzer.analyze_validation_seeking()
    assert val.findings["Budi"]["count"] == 0
    assert val.findings["Ani"]["count"] == 0

    hum = analyzer.analyze_shared_humor_affection()
    assert hum.findings["reciprocal_laughter_count"] == 1


def test_python_empirical_false_positive_regressions_and_wait_followup():
    base = datetime(2025, 4, 5, 19, 0)
    msgs = [
        _mk_msg(0, "Budi", "g percaya aku", base),
        _mk_msg(1, "Ani", "bawa cinta mau ya", base + timedelta(minutes=1)),
        _mk_msg(2, "Budi", "kalo naspad e jatoh sayang ga?", base + timedelta(minutes=2)),
        _mk_msg(3, "Ani", "km gpo kn sayang aku tinggal", base + timedelta(minutes=3)),
        _mk_msg(4, "Budi", "sampe akhirnya aku nangis", base + timedelta(minutes=4)),
        _mk_msg(
            5,
            "Ani",
            "liat https://vt.tiktok.com/ZSBz12345/ sama https://www.instagram.com/reel/ABCbzXYZ/",
            base + timedelta(minutes=5),
        ),
        _mk_msg(
            6,
            "Budi",
            "link https://vt.tiktok.com/ZSBz99999/ dan https://www.instagram.com/reel/DEFbz111/",
            base + timedelta(minutes=6),
        ),
        # Wait followup >= 5 and < 180 min by Budi
        _mk_msg(7, "Budi", "halo lagi ngapain?", base + timedelta(minutes=20)),
        _mk_msg(8, "Budi", "kok belum dibales?", base + timedelta(minutes=30)),
    ]
    analyzer = ChatAnalyzer(msgs, {"Budi", "Ani"}, all_messages=msgs)

    val = analyzer.analyze_validation_seeking()
    assert val.findings["Budi"]["count"] == 0
    assert val.findings["Ani"]["count"] == 0

    resp = analyzer.analyze_responsiveness_closeness()
    assert resp.findings["capitalization_bids"] == 0

    rep = analyzer.analyze_repetition()
    assert rep.findings["Budi"].get("kamu_sibuk", 0) == 0
    assert rep.findings["Ani"].get("kamu_sibuk", 0) == 0

    dt = analyzer.analyze_after_read()
    assert dt.findings["Budi"]["double_text_count"] >= 1
    assert dt.findings["Budi"]["wait_followup_count"] == 1
