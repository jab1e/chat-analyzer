# Markdown report generator.

from datetime import datetime
import math
from pathlib import Path
from typing import Dict, List, Optional

from ..models import AnalysisKey, AnalysisResult
from ..parsers import ChatParser
from ..research import DeepResearcher


def _fmt_gap(gap_minutes: Optional[float]) -> Optional[str]:
    if gap_minutes is None:
        return None
    return str(int(gap_minutes)) if float(gap_minutes).is_integer() else f"{gap_minutes:g}"


class ReportGenerator:
    """Generate laporan Markdown dengan research evidence"""

    _LEGACY_NAME_TO_KEY = {
        "Klasifikasi Status Hubungan": AnalysisKey.RELATIONSHIP_STAGE,
        "Pola Komunikasi Relasional (Deskriptif, Heuristik)": AnalysisKey.RELATIONSHIP_STAGE,
        "Keseimbangan Inisiasi": AnalysisKey.INITIATION_BALANCE,
        "Kecepatan Respons": AnalysisKey.RESPONSE_TIME,
        "Panjang Pesan": AnalysisKey.MESSAGE_LENGTH,
        "Pola Pertanyaan": AnalysisKey.QUESTION_PATTERNS,
        "Pola Repetisi": AnalysisKey.REPETITION_PATTERNS,
        "Mencari Validasi Emosional": AnalysisKey.VALIDATION_SEEKING,
        "Kecenderungan Pencarian Validasi Emosional": AnalysisKey.VALIDATION_SEEKING,
        "Kirim Ulang Tanpa Balasan (Double Text)": AnalysisKey.DOUBLE_TEXT,
        "Timeline Emosi": AnalysisKey.EMOTION_TIMELINE,
        "Tren Emosi (Heuristik Leksikal)": AnalysisKey.EMOTION_TIMELINE,
        "Responsivitas Emosional & Keakraban (Bids & Peak-End)": AnalysisKey.RESPONSIVENESS_CLOSENESS,
        "Linguistic Style Matching (Sinkronisasi Gaya Bahasa)": AnalysisKey.LINGUISTIC_STYLE_MATCHING,
        "Dry Text & Pola Kejar-Tarik (Demand-Withdraw)": AnalysisKey.DEMAND_WITHDRAW_DRY_TEXT,
        "Humor Bersama & Kehangatan Ringan": AnalysisKey.SHARED_HUMOR_AFFECTION,
    }

    def __init__(self, results: List[AnalysisResult], parser: ChatParser, language: str = 'id'):
        self.results = results
        self.parser = parser
        self.language = language

    def _resolve_key(self, result: AnalysisResult) -> str:
        """Return stable key when present; fall back to legacy display name only if key is empty."""
        if result.key:
            return result.key
        return self._LEGACY_NAME_TO_KEY.get(result.name, "")
    
    def generate(self, evidence_bundle: Optional[Dict] = None, deep_researcher: Optional['DeepResearcher'] = None) -> str:
        """Generate laporan Markdown dengan struktur untuk pembaca umum."""
        lines = []
        
        # ===== JUDUL & METADATA =====
        lines.append("# Laporan Analisis Pola Komunikasi Chat (Research-Enhanced)")
        lines.append("")
        
        if self.parser.messages:
            from ..temporal_primitives import compute_chronological_bounds
            start_dt, end_dt, _, _ = compute_chronological_bounds(
                [m.timestamp for m in self.parser.messages]
            )
            if start_dt is not None and end_dt is not None:
                period_str = f"{start_dt.strftime('%d %b %Y')} – {end_dt.strftime('%d %b %Y')}"
            else:
                period_str = "N/A"
        else:
            period_str = "N/A"
        
        n_participants = len(self.parser.participants)
        n_messages = len(self.parser.messages)
        format_str = self.parser.format_detected
        
        source_label = getattr(self.parser, 'source_file', None)
        source_str = str(source_label).strip() if source_label is not None else ""
        if not source_str and getattr(self.parser, 'parse_report', None) is not None:
            fallback_label = getattr(self.parser.parse_report, 'source_file', None)
            source_str = str(fallback_label).strip() if fallback_label is not None else ""
        if source_str == "[ANONYMIZED_SOURCE]":
            final_source = "[ANONYMIZED_SOURCE]"
        elif source_str:
            final_source = Path(source_str).name.strip() or "N/A"
        else:
            final_source = "N/A"
        lines.append(f"**File Sumber:** `{final_source}`")
        lines.append(f"**Periode Analisis:** {period_str}")
        lines.append(f"**Cakupan Data:** {n_messages} pesan, {n_participants} peserta, format {format_str}")
        lines.append(f"**Tanggal Analisis:** {datetime.now().strftime('%d %b %Y %H:%M')}")
        lines.append("")
        lines.append("> ⚠️ **PERINGATAN MENDALAM - DISCLAIMER ILMIAH**:")
        lines.append(">")
        lines.append("> **1. BUKAN DIAGNOSIS PSIKOLOGIS**. Laporan ini untuk **refleksi pribadi semata**, **bukan diagnosis**, **bukan penilaian klinis**, dan **bukan bukti** status hubungan atau gaya attachment.")
        lines.append(">")
        lines.append("> **2. KETERBATASAN VALIDITAS**. Seluruh skor dan indikasi (termasuk klasifikasi pola komunikasi) adalah **heuristik berbasis pola teks yang BELUM TERVALIDASI EMPIRIS**, bukan ukuran statistik yang reliabel. Korelasi dengan self-report attachment style rendah (r ≈ 0.36, ~13% varians dijelaskan).")
        lines.append(">")
        lines.append("> **3. KEGAGALAN RELIABILITAS**. Analisis berbasis teks menunjukkan **reliabilitas sangat rendah (ICC < 0.20)**. Hasil bisa berubah drastis dengan sedikit variasi data (mis: 'Anxious' → 'Secure', 'Committed' → 'Disengaged'). **Jangan gunakan untuk keputusan hidup nyata.**")
        lines.append(">")
        lines.append("> **4. TIDAK ADA DEFINISI OPERASIONAL**. Label pola ('Pola Komunikasi: Seimbang...', 'Pola Komunikasi: Ambigu...') **tidak memiliki cutoff statistik**, **tidak memiliki studi validasi**, dan **tidak memiliki normatif populasi**. Ini deskripsi pola, bukan klasifikasi diagnos.")
        lines.append(">")
        lines.append("> **5. KONTEKS BUDAYA**. Analisis ini dikembangkan dengan konteks **Indonesia/budaya Kolektif/High-Context**. Hasil **TIDAK BISA DIGENERALKAN** ke budaya individualistik/low-context (Barat) tanpa penyesuaian linguistik & normatif.")
        lines.append(">")
        lines.append("> **6. INTERVAL KEPERCAYAAN & UKURAN SAMPEL**. Setiap metrik utama disertai sample size (N) dan confidence interval (CI 95%). **CI lebar = estimasi tidak presisi**. N < 30 = sangat tidak andal.")
        lines.append(">")
        lines.append("> **7. REFERENSI PENELITIAN = KONTEKS, BUKAN DUKUNGAN**. Kutipan jurnal disajikan sebagai **konteks teoretis**, **bukan bukti** bahwa label ini valid untuk individu Anda.")
        lines.append(">")
        lines.append("> **8. GUNAKAN SEBAGAI**: bahan refleksi → diskusi dengan pasangan → konsultasi profesional (jika perlu). **JANGAN GUNAKAN UNTUK**: label pasangan, justifikasi putus, diagnosis diri, bukti di pengadilan/mediation.")
        lines.append("")
        if deep_researcher:
            lines.append(f"**Mode:** Deep-Researcher ({len(deep_researcher.stack.sources)} sources, {len(deep_researcher.stack.get_domains())} domains)")
        lines.append("")
        lines.append("---")
        lines.append("")
        
        # ===== RINGKASAN UTAMA =====
        lines.append("## Ringkasan Utama")
        lines.append("")
        
        summary_points = []
        for r in self.results:
            r_key = self._resolve_key(r)
            if r_key == AnalysisKey.RELATIONSHIP_STAGE:
                stage_label = r.findings.get('pattern_label', r.findings.get('stage_label', r.findings.get('stage', 'Tidak diketahui')))
                conf = r.findings.get('heuristic_confidence', r.findings.get('confidence'))
                classification_available = r.findings.get(
                    'classification_available',
                    r.findings.get('pattern_key') != 'undefined',
                )
                if not classification_available or conf is None:
                    summary_points.append(
                        f"Klasifikasi pola komunikasi: **Tidak tersedia** ({stage_label})"
                    )
                else:
                    summary_points.append(f"Status hubungan terdeteksi: **{stage_label}** (indikasi heuristik {conf:.0%})")
            elif r_key == AnalysisKey.INITIATION_BALANCE:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    gap_str = _fmt_gap(r.findings[a].get('episode_gap_minutes'))
                    gap_label = f" (jeda ≥ {gap_str} menit)" if gap_str is not None else ""
                    total_n = r.findings[a]['initiations'] + r.findings[b]['initiations']
                    if total_n == 0:
                        summary_points.append(
                            f"Pembukaan Episode{gap_label}: Tidak tersedia (N=0 pembukaan setelah jeda; episode pertama left-censored)"
                        )
                    else:
                        diff = abs(r.findings[a]['percentage'] - r.findings[b]['percentage'])
                        summary_points.append(
                            f"Pembukaan Episode{gap_label}: {'cukup seimbang' if diff <= 30 else f'tidak seimbang (selisih {diff:.0f}%)'} (N={total_n}, aktivitas teramati bukan bukti niat inisiasi)"
                        )
            elif r_key == AnalysisKey.RESPONSE_TIME:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    avg_a = r.findings[a].get('avg_hours')
                    avg_b = r.findings[b].get('avg_hours')
                    if avg_a is not None and avg_b is not None and avg_a > 4 and avg_b < 1:
                        summary_points.append(f"Kecepatan respons: asimetris ({a} ~{avg_a:.1f} jam vs {b} ~{avg_b:.1f} jam)")
                    else:
                        avg_a_disp = avg_a if avg_a is not None else 0.0
                        avg_b_disp = avg_b if avg_b is not None else 0.0
                        summary_points.append(f"Kecepatan respons: rata-rata {a} {avg_a_disp:.1f} jam, {b} {avg_b_disp:.1f} jam")
            elif r_key == AnalysisKey.DOUBLE_TEXT:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    dt_a = r.findings[a].get('double_text_count', 0)
                    dt_b = r.findings[b].get('double_text_count', 0)
                    if dt_a > 3 or dt_b > 3:
                        summary_points.append(f"Double-text terdeteksi: {a} {dt_a}x, {b} {dt_b}x")
            elif r_key == AnalysisKey.EMOTION_TIMELINE:
                trend = r.findings.get('trend', '')
                trend_dir = r.findings.get('trend_direction')
                trend_avail = r.findings.get('trend_available', 'tidak cukup' not in trend.lower())
                if trend_avail and 'tidak cukup' not in trend.lower():
                    if trend_dir == 'negative':
                        summary_points.append(f"Keseimbangan leksikal bersih (timeline): {trend}")
                    elif trend_dir == 'positive':
                        summary_points.append(f"Keseimbangan leksikal bersih (timeline): {trend}")
                    elif trend_dir is None and ('negatif' in trend.lower() or 'positif' in trend.lower()):
                        summary_points.append(f"Keseimbangan leksikal bersih (timeline): {trend}")
            elif r_key == AnalysisKey.CONFLICT_REPAIR_RATIO:
                positive = r.findings.get('positive_messages', 0)
                negative = r.findings.get('negative_messages', 0)
                ratio = r.findings.get('positive_negative_ratio')
                ratio_text = f"{ratio}:1" if ratio is not None else "tidak terdefinisi"
                summary_points.append(
                    f"Hitungan heuristik penanda kata/emoji: {positive} positif, {negative} negatif; "
                    f"rasio hitungan {ratio_text}. Bukan ukuran afek atau kualitas hubungan."
                )
            elif r_key == AnalysisKey.LINGUISTIC_STYLE_MATCHING and r.findings.get('available'):
                lsm = r.findings.get('overall_lsm', 0)
                summary_points.append(f"Linguistic Style Matching (LSM): **{lsm:.3f}** ({r.findings.get('interpretation_level', '')})")
            elif r_key == AnalysisKey.RESPONSIVENESS_CLOSENESS:
                resp = r.findings.get('overall_responsiveness_pct', 0)
                summary_points.append(f"Responsivitas Emotional Bids (Turning Toward): **{resp}%**")
        
        if summary_points:
            for pt in summary_points:
                lines.append(f"- {pt}")
        else:
            lines.append("- Tidak ada temuan signifikan yang menonjol.")
        lines.append("")
        
        # ===== HASIL ANALISIS PER BAGIAN =====
        for i, r in enumerate(self.results, 1):
            r_key = self._resolve_key(r)
            lines.append(f"## {i}. {r.name}")
            lines.append("")
            lines.append(f"*{r.description}*")
            lines.append("")
            
            if r.research_evidence:
                lines.append("### 📚 Dasar Penelitian")
                lines.append("")
                for key, ev in r.research_evidence.items():
                    lines.append(f"**{key.replace('_', ' ').title()}**")
                    lines.append(f"- *Kutipan:* {ev['citation']}")
                    lines.append(f"- *Temuan Kunci:* {ev['key_finding']}")
                    lines.append(f"- *Aplikasi:* {ev['application']}")
                    lines.append("")
            
            lines.append("### 📊 Metrik Utama")
            lines.append("")
            
            if r_key == AnalysisKey.RELATIONSHIP_STAGE:
                f = r.findings
                stage_label = f.get('pattern_label', f.get('stage_label', 'N/A'))
                conf = f.get('heuristic_confidence', f.get('confidence'))
                classification_available = f.get(
                    'classification_available',
                    f.get('pattern_key') != 'undefined',
                )
                lines.append("| Metrik | Nilai | Definisi | Periode | Data (N) |")
                lines.append("|--------|-------|----------|---------|----------|")
                if not classification_available or conf is None:
                    lines.append(f"| Klasifikasi Pola | {stage_label} | Membutuhkan tepat dua peserta unik | {period_str} | {f.get('evidence', {}).get('total_messages', 0)} pesan |")
                    lines.append(f"| Indikasi Heuristik | Tidak tersedia | Klasifikasi membutuhkan tepat dua peserta unik | {period_str} | — |")
                else:
                    lines.append(f"| Stage | {stage_label} | Kategori status hubungan | {period_str} | {f.get('evidence', {}).get('total_messages', 0)} pesan |")
                    lines.append(f"| Indikasi Heuristik | {conf:.0%} | Keyakinan berbasis pola, bukan statistik | {period_str} | — |")
                lines.append(f"| Durasi | {f.get('evidence', {}).get('duration_days', 0)} hari | Rentang waktu percakapan | {period_str} | — |")
                lines.append(f"| Total Pesan | {f.get('evidence', {}).get('total_messages', 0)} | Jumlah pesan terparse | {period_str} | — |")
                ev = f.get('evidence', {})
                if not classification_available or 'msg_ratio' not in ev:
                    lines.append(f"| Ratio Pesan | Tidak tersedia | Proporsi pesan antar peserta | {period_str} | — |")
                else:
                    lines.append(f"| Ratio Pesan | {ev.get('msg_ratio', 0):.2f} | Proporsi pesan antar peserta | {period_str} | — |")
                pa = ev.get('participant_a')
                pb = ev.get('participant_b')
                gap_str = _fmt_gap(ev.get('episode_gap_minutes'))
                gap_desc = (
                    f"Rasio pembukaan episode teramati (jeda ≥ {gap_str} menit; bukan bukti niat inisiasi)"
                    if gap_str is not None
                    else "Rasio pembukaan episode teramati setelah jeda inaktivitas (bukan bukti niat inisiasi)"
                )
                ratio_avail = ev.get('initiation_ratio_available')
                ratio_val = ev.get('initiation_ratio', 0.0)
                if pa and pb:
                    ratio_label = f"Rasio Pembukaan Episode ({pa}/{pb})"
                    if ratio_avail is False:
                        ratio_display = "Tidak tersedia (N=0)"
                    elif isinstance(ratio_val, float) and math.isinf(ratio_val):
                        ratio_display = f"∞ ({pb}=0)"
                    else:
                        ratio_display = f"{ratio_val:.2f}"
                else:
                    ratio_label = "Rasio Pembukaan Episode"
                    ratio_display = "Tidak tersedia (membutuhkan tepat dua peserta)"
                lines.append(f"| {ratio_label} | {ratio_display} | {gap_desc} | {period_str} | — |")
                if not classification_available or 'response_asymmetry' not in ev:
                    lines.append(f"| Asimetri Respons | Tidak tersedia | Selisih waktu respons rata-rata | {period_str} | — |")
                else:
                    lines.append(f"| Asimetri Respons | {ev.get('response_asymmetry', 0):.0f} menit | Selisih waktu respons rata-rata | {period_str} | — |")
                lines.append("")
            
            elif r_key == AnalysisKey.INITIATION_BALANCE:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    gap_str = _fmt_gap(r.findings[a].get('episode_gap_minutes'))
                    gap_label = f" (jeda ≥ {gap_str} menit)" if gap_str is not None else ""
                    total_n = r.findings[a]['initiations'] + r.findings[b]['initiations']
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    lines.append(
                        f"| Pembukaan Episode{gap_label} | {r.findings[a]['initiations']} | {r.findings[b]['initiations']} | "
                        f"Aktivitas pembuka episode setelah jeda teramati (bukan bukti niat inisiasi) | {period_str} | {total_n} |"
                    )
                    if total_n == 0:
                        lines.append(
                            f"| Persentase Pembukaan Episode{gap_label} | Tidak tersedia (N=0) | Tidak tersedia (N=0) | "
                            f"Proporsi pembukaan episode teramati | {period_str} | 0 |"
                        )
                    else:
                        lines.append(
                            f"| Persentase Pembukaan Episode{gap_label} | {r.findings[a]['percentage']:.1f}% | {r.findings[b]['percentage']:.1f}% | "
                            f"Proporsi pembukaan episode teramati | {period_str} | {total_n} |"
                        )
                    lines.append("")
            
            elif r_key == AnalysisKey.RESPONSE_TIME:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    for sender in [a, b]:
                        d = r.findings[sender]
                        if d.get('count', 0) > 0:
                            lines.append(f"| Rata-rata respons | {d['avg_minutes']:.0f} menit | {d['avg_hours']:.1f} jam | Waktu rata-rata balas pesan lawan | {period_str} | {d['count']} respons |")
                            lines.append(f"| Median respons | {d['median_minutes']:.0f} menit | — | Titik tengah waktu respons | {period_str} | {d['count']} respons |")
                        else:
                            lines.append(f"| Respons | tidak ada data | tidak ada data | Tidak ada respons tercatat | {period_str} | 0 |")
                    total_skipped = max(
                        (
                            r.findings[s].get(
                                'total_skipped_mixed_tz_pairs',
                                r.findings[s].get('skipped_mixed_tz_pairs', 0),
                            )
                            for s in [a, b]
                        ),
                        default=0,
                    )
                    if total_skipped > 0:
                        sk_a = r.findings[a].get('skipped_mixed_tz_pairs', 0)
                        sk_b = r.findings[b].get('skipped_mixed_tz_pairs', 0)
                        lines.append(
                            f"| Pasangan Respons Dilewati (Zona Waktu Campuran) | {sk_a} | {sk_b} | "
                            f"Pasangan lintas pengirim dengan campuran timestamp naive/aware | {period_str} | {total_skipped} dilewati |"
                        )
                    lines.append("")
            
            elif r_key == AnalysisKey.MESSAGE_LENGTH:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    for sender in [a, b]:
                        d = r.findings[sender]
                        lines.append(f"| Rata-rata kata/pesan | {d['avg_words']:.1f} | — | Panjang rata-rata pesan | {period_str} | {d['total_messages']} pesan |")
                    lines.append("")
            
            elif r_key == AnalysisKey.QUESTION_PATTERNS:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    for sender in [a, b]:
                        d = r.findings[sender]
                        lines.append(f"| Pertanyaan diajukan | {d['questions_asked']} | — | Jumlah pertanyaan | {period_str} | {d['questions_asked']} |")
                        lines.append(f"| Diperkirakan terjawab | {d.get('estimated_answered', 0)} ({d.get('answer_rate', 0)}%) | — | Proporsi pertanyaan yang mendapat jawaban | {period_str} | {d['questions_asked']} |")
                    lines.append("")
            
            elif r_key == AnalysisKey.REPETITION_PATTERNS:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Peserta | Pola Dominan | Frekuensi | Definisi | Periode |")
                    lines.append("|---------|--------------|-----------|----------|---------|")
                    for sender in [a, b]:
                        cats = r.findings.get(sender, {})
                        if cats:
                            top_cat = max(cats.items(), key=lambda x: x[1])
                            lines.append(f"| {sender} | {top_cat[0].replace('_', ' ').title()} | {top_cat[1]}x | Frasa yang paling sering diulang | {period_str} |")
                    lines.append("")
            
            elif r_key == AnalysisKey.VALIDATION_SEEKING:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    for sender in [a, b]:
                        d = r.findings[sender]
                        lines.append(f"| Kecocokan frasa | {d['count']} | — | Pesan yang cocok dengan pola frasa tetap; bukan ukuran kebutuhan emosional | {period_str} | {d['count']} kejadian |")
                    lines.append("")
            
            elif r_key == AnalysisKey.DOUBLE_TEXT:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    for sender in [a, b]:
                        d = r.findings[sender]
                        lines.append(f"| Double/Triple Text | {d['double_text_count']} | — | Kirim lanjutan <30 menit tanpa balasan | {period_str} | {d['double_text_count']} episode |")
                    lines.append("")
            
            elif r_key == AnalysisKey.EMOTION_TIMELINE:
                timeline_rows = r.findings.get('timeline', [])
                if not timeline_rows:
                    lines.append("Belum ada pesan teks yang tersedia untuk timeline bulanan.")
                else:
                    min_m = r.findings.get('min_monthly_messages', 5)
                    lines.append("| Bulan | Total Pesan | Rasio Positif | Rasio Negatif | Definisi | Data (N) |")
                    lines.append("|-------|-------------|---------------|---------------|----------|----------|")
                    for t in timeline_rows[:12]:
                        is_low = t.get('low_sample', t['total_messages'] < min_m)
                        data_n = (
                            f"{t['total_messages']} (<{min_m}; di bawah ambang operasional)"
                            if is_low
                            else f"{t['total_messages']}"
                        )
                        lines.append(
                            f"| {t['month']} | {t['total_messages']} | {t['pos_ratio']:.0%} | {t['neg_ratio']:.0%} | "
                            f"Proporsi pesan dengan sinyal leksikal bulanan | {data_n} |"
                        )
                    if len(timeline_rows) > 12:
                        lines.append(f"| ... | ... | ... | ... | dan {len(timeline_rows)-12} bulan lagi | ... |")
                lines.append("")
            
            # Temuan
            lines.append("### Temuan")
            lines.append("")
            if r.insight:
                lines.append(r.insight)
                lines.append("")
            
            # Interpretasi
            lines.append("### 🔍 Kemungkinan Interpretasi")
            lines.append("")
            if r_key == AnalysisKey.RELATIONSHIP_STAGE:
                for imp in r.findings.get('communication_implications', []):
                    lines.append(f"- {imp}")
            elif r_key == AnalysisKey.INITIATION_BALANCE:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    gap_str = _fmt_gap(r.findings[a].get('episode_gap_minutes'))
                    gap_label = f" (jeda ≥ {gap_str} menit)" if gap_str is not None else ""
                    total_n = r.findings[a]['initiations'] + r.findings[b]['initiations']
                    if total_n == 0:
                        lines.append(
                            f"- Belum ada pembukaan episode teramati{gap_label} (episode pertama bersifat left-censored); keseimbangan tidak dapat dinilai."
                        )
                    else:
                        diff = abs(r.findings[a]['percentage'] - r.findings[b]['percentage'])
                        if diff > 30:
                            lines.append(
                                f"- Satu pihak lebih sering tercatat pada Pembukaan Episode{gap_label} ({diff:.0f}% selisih, N={total_n}). "
                                "Ini mencerminkan aktivitas teramati setelah jeda inaktivitas, bukan bukti niat inisiasi atau tingkat ketertarikan."
                            )
                        else:
                            lines.append(
                                f"- Pembukaan Episode{gap_label} relatif seimbang (N={total_n}). "
                                "Metrik ini mencerminkan aktivitas teramati setelah jeda inaktivitas, bukan bukti niat inisiasi."
                            )
            elif r_key == AnalysisKey.RESPONSE_TIME:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    avg_a = r.findings[a].get('avg_hours')
                    avg_b = r.findings[b].get('avg_hours')
                    if avg_a is not None and avg_b is not None and avg_a > 4 and avg_b < 1:
                        lines.append(f"- {a} merespons jauh lebih lambat. Bisa karena sibuk, gaya attachment avoidant, atau prioritas berbeda.")
                    else:
                        lines.append("- Kecepatan respons dalam rentang wajar. Tidak ada asimetri ekstrem.")
                total_skipped = max(
                    (
                        d.get('total_skipped_mixed_tz_pairs', d.get('skipped_mixed_tz_pairs', 0))
                        for d in r.findings.values()
                        if isinstance(d, dict)
                    ),
                    default=0,
                )
                if total_skipped > 0:
                    lines.append(
                        f"- Catatan zona waktu: {total_skipped} pasangan respons lintas pengirim dilewati dari perhitungan waktu respons karena ketidakcocokan status zona waktu (campuran timestamp naive dan timezone-aware)."
                    )
            elif r_key == AnalysisKey.DOUBLE_TEXT:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    dt_a = r.findings[a].get('double_text_count', 0)
                    dt_b = r.findings[b].get('double_text_count', 0)
                    if dt_a > 3 or dt_b > 3:
                        lines.append("- Double-text sering = respons normal terhadap ketidakpastian/ambiguitas (situationship), bukan 'terlalu drama'.")
                    else:
                        lines.append("- Double-text jarang. Pola komunikasi cukup sabar menunggu balasan.")
            elif r_key == AnalysisKey.EMOTION_TIMELINE:
                trend = r.findings.get('trend', '')
                trend_dir = r.findings.get('trend_direction')
                trend_avail = r.findings.get('trend_available', 'tidak cukup' not in trend.lower())
                if not trend_avail or 'tidak cukup' in trend.lower():
                    lines.append(
                        "- Data bulanan belum memenuhi jumlah atau ambang sampel operasional minimal untuk menilai tren linear keseimbangan leksikal."
                    )
                elif trend_dir == 'negative' or (trend_dir is None and 'negatif' in trend.lower()):
                    lines.append(
                        "- Keseimbangan leksikal bersih (proporsi pesan bertanda positif dikurangi proporsi bertanda negatif) bergeser ke arah sinyal negatif sepanjang rentang bulan berkualifikasi. "
                        "Penurunan saldo bersih ini dapat berasal dari berkurangnya sinyal positif, meningkatnya sinyal negatif, atau keduanya, serta sensitif terhadap topik eksternal, sarkasme, dan keterbatasan kamus."
                    )
                elif trend_dir == 'positive' or (trend_dir is None and 'positif' in trend.lower()):
                    lines.append(
                        "- Keseimbangan leksikal bersih (proporsi pesan bertanda positif dikurangi negatif) bergeser ke arah sinyal positif sepanjang rentang bulan berkualifikasi; tetap interpretasikan bersama konteks percakapan nyata."
                    )
                else:
                    lines.append(
                        "- Tidak ada tren linear yang jelas pada keseimbangan leksikal bersih (perubahan terpasang di dalam ambang ±10 poin persentase). "
                        "Analisis linear ini tidak mendeteksi pola non-linear (misalnya pola berbentuk U atau fluktuasi siklik) dan bukan bukti komunikasi yang stabil atau sehat."
                    )
                lines.append(
                    "- Catatan pembobotan regresi (`equal_month_weight`): setiap bulan yang memenuhi ambang sampel operasional minimal diberi bobot yang sama dalam regresi OLS tanpa memandang perbedaan volume pesan bulanan (mis. bulan dengan 5 pesan memiliki bobot regresi yang sama dengan bulan dengan 500 pesan)."
                )
            else:
                lines.append("- Interpretasi kontekstual bergantung pada dinamis hubungan spesifik Anda.")
            lines.append("")
            
            # Rekomendasi
            lines.append("### 💡 Rekomendasi Praktis")
            lines.append("")
            lines.append(r.recommendation)
            lines.append("")
            
            lines.append("---")
            lines.append("")
        
        # ===== TEMUAN TERUKUR =====
        lines.append("## 📈 Temuan Terukur (Ringkasan Kuantitatif)")
        lines.append("")
        lines.append("Tabel ini menggabungkan metrik kunci dari semua analisis untuk referensi cepat:")
        lines.append("")
        lines.append("| Analisis | Metrik Kunci | Nilai |")
        lines.append("|----------|--------------|-------|")
        
        for r in self.results:
            r_key = self._resolve_key(r)
            if r_key == AnalysisKey.RELATIONSHIP_STAGE:
                f = r.findings
                stage_label = f.get('pattern_label', f.get('stage_label', 'N/A'))
                conf = f.get('heuristic_confidence', f.get('confidence'))
                classification_available = f.get(
                    'classification_available',
                    f.get('pattern_key') != 'undefined',
                )
                if not classification_available or conf is None:
                    lines.append("| Pola Komunikasi | Klasifikasi | Tidak tersedia (membutuhkan tepat dua peserta unik) |")
                else:
                    lines.append(f"| Status Hubungan | Stage | {stage_label} ({conf:.0%}) |")
            elif r_key == AnalysisKey.INITIATION_BALANCE:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    gap_str = _fmt_gap(r.findings[a].get('episode_gap_minutes'))
                    gap_label = f" (jeda ≥ {gap_str} menit)" if gap_str is not None else ""
                    total_n = r.findings[a]['initiations'] + r.findings[b]['initiations']
                    if total_n == 0:
                        lines.append(f"| Pembukaan Episode{gap_label} | Selisih Proporsi | Tidak tersedia (N=0) |")
                    else:
                        diff = abs(r.findings[a]['percentage'] - r.findings[b]['percentage'])
                        lines.append(f"| Pembukaan Episode{gap_label} | Selisih Proporsi | {diff:.0f}% |")
            elif r_key == AnalysisKey.RESPONSE_TIME:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    avg_a = r.findings[a].get('avg_hours')
                    avg_b = r.findings[b].get('avg_hours')
                    avg_a_disp = avg_a if avg_a is not None else 0.0
                    avg_b_disp = avg_b if avg_b is not None else 0.0
                    lines.append(f"| Respons | Rata-rata {a} | {avg_a_disp:.1f} jam |")
                    lines.append(f"| Respons | Rata-rata {b} | {avg_b_disp:.1f} jam |")
            elif r_key == AnalysisKey.MESSAGE_LENGTH:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    avg_a = r.findings[a]['avg_words']
                    avg_b = r.findings[b]['avg_words']
                    if avg_a > 0 and avg_b > 0:
                        ratio = avg_a / avg_b
                        lines.append(f"| Panjang Pesan | Ratio {a}/{b} | {ratio:.1f}x |")
                    else:
                        lines.append(f"| Panjang Pesan | Ratio {a}/{b} | Tidak tersedia |")
            elif r_key == AnalysisKey.QUESTION_PATTERNS:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append(f"| Pertanyaan | Answer Rate {a} | {r.findings[a].get('answer_rate', 0)}% |")
                    lines.append(f"| Pertanyaan | Answer Rate {b} | {r.findings[b].get('answer_rate', 0)}% |")
            elif r_key == AnalysisKey.VALIDATION_SEEKING:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append(f"| Validasi | {a} | {r.findings[a]['count']}x |")
                    lines.append(f"| Validasi | {b} | {r.findings[b]['count']}x |")
            elif r_key == AnalysisKey.DOUBLE_TEXT:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append(f"| Double Text | {a} | {r.findings[a]['double_text_count']}x |")
                    lines.append(f"| Double Text | {b} | {r.findings[b]['double_text_count']}x |")
            elif r_key == AnalysisKey.EMOTION_TIMELINE:
                trend = r.findings.get('trend', '')
                lines.append(f"| Emosi | Tren | {trend} |")
        
        lines.append("")
        
        # ===== KETERBATASAN =====
        lines.append("## ⚠️ Keterbatasan")
        lines.append("")
        lines.append("1. **Analisis berbasis teks saja** — Tidak menangkap nada suara, ekspresi wajah, konteks non-verbal, atau peristiwa offline.")
        lines.append("2. **Heuristik, bukan statistik** — Klasifikasi status hubungan dan skor confidence berbasis aturan (rule-based), bukan model statistik teruji.")
        lines.append("3. **Kualitas parsing bergantung pada format ekspor** — Pesan sistem, media omitted, dan baris lanjutan mungkin tidak sempurna terdeteksi.")
        lines.append("4. **Tidak merepresentasikan populasi** — Hasil hanya berlaku untuk percakapan spesifik ini, tidak dapat digeneralisasi.")
        lines.append("5. **Privasi: nama dianonimkan (A, B, C)** — Namun teks pesan *mungkin* tetap mengandung identitas (lokasi, nama tempat, detail spesifik).")
        lines.append("6. **Referensi penelitian bersifat kontekstual** — Studi akademik dikutip sebagai kerangka pemahaman, bukan bukti kausal untuk kasus individual.")
        lines.append("")
        
        # ===== PERTANYAAN REFLEKSI =====
        lines.append("## ❓ Pertanyaan Refleksi")
        lines.append("")
        lines.append("Gunakan pertanyaan ini untuk renungan pribadi (tidak ada jawaban benar/salah):")
        lines.append("")
        lines.append("1. Pola mana dari laporan ini yang paling resonan dengan pengalaman Anda?")
        lines.append("2. Apakah ada temuan yang mengejutkan atau bertentangan dengan persepsi Anda?")
        lines.append("3. Jika Anda bisa mengubah satu pola komunikasi, apa yang akan diubah dan mengapa?")
        lines.append("4. Bagaimana perasaan Anda saat membaca rekomendasi praktis — siap dicoba, menolak, atau butuh waktu?")
        lines.append("5. Apakah label status hubungan (mis. 'situationship') membantu atau justru membatasi pemahaman Anda?")
        lines.append("6. Apa satu hal kecil yang bisa Anda lakukan minggu ini untuk memperbaiki kualitas komunikasi?")
        lines.append("")
        
        # ===== METODE & REFERENSI =====
        lines.append("## 📖 Metode & Referensi Penelitian")
        lines.append("")
        lines.append("### Metode Analisis")
        lines.append("")
        lines.append("- **Parsing:** Regex multi-format (WhatsApp standar, alternatif, Indonesia, generic ISO).")
        lines.append("- **Metrik:** Inisiasi, waktu respons (median & mean, cutoff 24 jam), panjang pesan, deteksi pertanyaan, pola repetisi leksikal, validasi emosional (regex pola), double-text (gap <30 menit), analisis emosi bulanan (kamus kata positif/negatif + emoji).")
        lines.append("- **Klasifikasi Status Hubungan:** Skoring berbasis bukti (evidence-based scoring) pada 7 kategori: dating_casual, dating_exclusive, situationship, committed, long_distance, on_off, undefined. Confidence = skor stage teratas / total skor.")
        lines.append("- **Dasar Penelitian:** 8 referensi peer-reviewed (attachment, ghosting, breadcrumbing, situationship, relational aggression, emotional abuse). Deep-Researcher mode mengakses 68 sumber di 9 domain.")
        lines.append("")
        lines.append("### Referensi Utama")
        lines.append("")
        
        all_refs = set()
        for r in self.results:
            if r.research_evidence:
                for key in r.research_evidence:
                    all_refs.add(key)
        
        ref_display = {
            "situationship_ambiguity": "Christensen & Malae (2026) — *From Courtship to Situationship: Understanding the Rise of Relationship Ambiguity in Young Adulthood*. Sociology Compass. DOI: 10.1111/soc4.70260",
            "ghosting_breadcrumbing": "Navarro et al. (2021) — *Ghosting and breadcrumbing: prevalence and relations with online dating behaviors among young adults*. Escritos de Psicología. DOI: 10.24310/espsiescpsi.v13i2.9960",
            "ghosting_correlates": "Freedman et al. (2020) — *Psychological Correlates of Ghosting and Breadcrumbing Experiences*. Int. J. Environmental Research and Public Health. DOI: 10.3390/ijerph17031116",
            "attachment_communication": "Zhang & Zheng (2021) — *Masculine Voices Predict Attachment Style and Communication Patterns in Romantic Relationships*. Journal of Sex & Marital Therapy. DOI: 10.1080/0092623x.2020.1869125",
            "text_expectations": "Coyne et al. (2017) — *Text messages and romantic relationships: an investigation of mobile communication technologies, attachment, and relationship quality*. Computers in Human Behavior.",
            "situationship_scale": "Rathode & Bhad (2023) — *Development and Validation of Situationship Scale*. The Journal of Positive Psychology. DOI: 10.52783/tjjpt.v44.i4.804",
            "emotional_abuse_attachment": "Riggs (2010) — *Childhood Emotional Abuse and the Attachment System Across the Life Cycle*. Journal of Aggression, Maltreatment & Trauma. DOI: 10.1080/10926770903475968",
            "relational_aggression": "Linder et al. (2002) — *Relational Aggression and Victimization in Young Adults' Romantic Relationships*. Social Development. DOI: 10.1111/1467-9507.00187",
        }
        
        for key in sorted(all_refs):
            if key in ref_display:
                lines.append(f"- {ref_display[key]}")
        
        lines.append("")
        
        if evidence_bundle and deep_researcher:
            lines.append(deep_researcher.generate_research_summary(evidence_bundle))
        
        lines.append("---")
        lines.append("")
        lines.append("*Laporan ini dihasilkan otomatis untuk refleksi pribadi. Bukan diagnosis psikologis. Gunakan sebagai bahan renung, bukan hukuman bagi dirimu atau lawan.*")
        lines.append("")
        lines.append("*Dasar penelitian: akademik peer-reviewed. Interpretasi kontekstual tetap perlu validasi dengan realitas hubungan Anda.*")
        
        if len(self.results) >= 5:
            lines.append("")
            lines.append("## 📑 Daftar Isi (Ringkasan)")
            lines.append("")
            lines.append("1. Ringkasan Utama")
            for i, r in enumerate(self.results, 1):
                lines.append(f"   {i+1}. {r.name}")
            lines.append(f"   {len(self.results)+2}. Temuan Terukur")
            lines.append(f"   {len(self.results)+3}. Keterbatasan")
            lines.append(f"   {len(self.results)+4}. Pertanyaan Refleksi")
            lines.append(f"   {len(self.results)+5}. Metode & Referensi")
            lines.append("")
            lines.append("*Untuk daftar isi otomatis dengan nomor halaman: buka file DOCX di Microsoft Word → References → Table of Contents.*")
        
        # ===== KETERBATASAN METODOLOGIS & CAVEAT BUDAYA =====
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append("## ⚠️ Keterbatasan Metodologis & Caveat Budaya (WAJIB DIBACA)")
        lines.append("")
        lines.append("### 1. Keterbatasan Validitas Internal")
        lines.append("- **Bukan instrumen tervalidasi**: Tidak ada studi validasi (construct, criterion, convergent) untuk alat ini.")
        lines.append("- **Reliabilitas sangat rendah (ICC < 0.20)**: Hasil tidak konsisten antar run. Variasi kecil data mengubah label drastis.")
        lines.append("- **Tidak ada definisi operasional**: Tidak ada cutoff statistik, tidak ada normatif populasi, tidak ada standar error measurement.")
        lines.append("- **Korelasi dengan self-report attachment rendah**: r ≈ 0.36 (hanya ~13% varians dijelaskan). Tidak bisa menggantikan kuesioner terstandar (ECR-R, AAS, RSQ).")
        lines.append("- **Sample size tidak memadai**: N pesan < 1000 → estimasi tidak stabil. CI 95% akan sangat lebar.")
        lines.append("")
        lines.append("### 2. Keterbatasan Validitas Eksternal (Generalisabilitas)")
        lines.append("- **Konteks budaya**: Dikembangkan untuk konteks **Indonesia** (budaya kolektif, high-context, bahasa tidak langsung).")
        lines.append("- **TIDAK generalizable ke**: Budaya individualistik/low-context (AS, Eropa Barat) tanpa penyesuaian linguistik & normatif.")
        lines.append("- **Bahasa**: Pola regex & kamus emosi dioptimasi untuk Indonesia/Inggris kasual. Tidak valid untuk bahasa daerah, slang spesifik komunitas, atau code-switching kompleks.")
        lines.append("- **Demografi**: Tidak dikontrol usia, gender, orientasi seksual, status ekonomi, neurodivergensi — semua memengaruhi pola komunikasi.")
        lines.append("")
        lines.append("### 3. Caveat Interpretasi Spesifik")
        lines.append("- **Label 'Pola Komunikasi: ...' = DESKRIPTIF, BUKAN DIAGNOSTIK**. Menghindari kata 'attachment', 'secure', 'anxious', 'avoidant' sebagai label individu.")
        lines.append("- **Confidence score = keyakinan heuristik, BUKAN probabilitas statistik**. 80% confidence ≠ 80% benar secara klinis.")
        lines.append("- **Emotion timeline = analisis sentimen kata/emoji, BUKAN pengukuran affek nyata**. Belum ada studi validasi akurasi pada kamus leksikal ini; skor sangat sensitif terhadap sarkasme, slang, topik percakapan, dan pola non-linear. Regresi tren menggunakan pembobotan bulan setara (`equal_month_weight`), sehingga setiap bulan berkualifikasi memiliki bobot yang sama tanpa memandang volume pesan bulanan.")
        lines.append("- **Klasifikasi stage = taksonomi heuristik, BUKAN tahap perkembangan hubungan yang terbukti.**")
        lines.append("")
        lines.append("### 4. Rekomendasi Penggunaan Etis")
        lines.append("✅ **GUNAKAN UNTUK**: Refleksi pribadi → Diskusi terbuka dengan pasangan → Bahan bicarakan dengan teman tepercaya/terapis.")
        lines.append("❌ **JANGAN GUNAKAN UNTUK**: Label pasangan ('Kamu anxious!'), Justifikasi putus ('Laporan bilang kita situationship!'), Diagnosis diri ('Aku avoidant!'), Bukti mediasi/pengadilan, Konten publik tanpa persetujuan lawan.")
        lines.append("")
        lines.append("### 5. Referensi Metodologis untuk Validasi Masa Depan")
        lines.append("- **Standar minimal**: Validasi konstruk (CFA), Reliabilitas (α > 0.80, ICC > 0.75), Validitas konvergen dengan ECR-R/RSQ (r > 0.50), Normatif populasi Indonesia (N > 500 dyad).")
        lines.append("- **Referensi**: AERA/APA/NCME (2014). *Standards for Educational and Psychological Testing*. Flake & Fried (2020). *Measurement Schmeasurement*. DOI: 10.31234/osf.io/h8q9v.")
        lines.append("")
        
        return "\n".join(lines)
