"""Standalone interactive HTML report generator (zero external dependencies)."""

from datetime import datetime
import html as _html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..models import AnalysisKey, AnalysisResult
from ..parsers import ChatParser


class HtmlReportGenerator:
    """Generate a self-contained interactive HTML report with inline SVG charts and citations."""

    def __init__(self, results: List[AnalysisResult], parser: ChatParser, language: str = "id"):
        self.results = results
        self.parser = parser
        self.language = language

    @staticmethod
    def _esc(value: Any) -> str:
        return _html.escape(str(value if value is not None else ""))

    def _build_emotion_svg(self, timeline_result: Optional[AnalysisResult]) -> str:
        if not timeline_result or not timeline_result.findings:
            return ""
        monthly = timeline_result.findings.get("monthly_data") or timeline_result.findings.get("months") or []
        if not isinstance(monthly, list) or len(monthly) < 2:
            return ""

        width, height = 680, 210
        pad_l, pad_r, pad_t, pad_b = 44, 20, 24, 34
        plot_w = width - pad_l - pad_r
        plot_h = height - pad_t - pad_b

        points_pos = []
        points_neg = []
        labels = []
        max_val = 1.0
        for item in monthly:
            pos = float(item.get("positive_rate", item.get("positive", 0)) or 0)
            neg = float(item.get("negative_rate", item.get("negative", 0)) or 0)
            max_val = max(max_val, pos, neg)
            labels.append(str(item.get("month", ""))[:7])
            points_pos.append(pos)
            points_neg.append(neg)

        n = len(monthly)
        coords_pos = []
        coords_neg = []
        x_labels_svg = []
        for idx in range(n):
            x = pad_l + (idx / max(n - 1, 1)) * plot_w
            y_pos = pad_t + plot_h - (points_pos[idx] / max_val) * plot_h
            y_neg = pad_t + plot_h - (points_neg[idx] / max_val) * plot_h
            coords_pos.append(f"{x:.1f},{y_pos:.1f}")
            coords_neg.append(f"{x:.1f},{y_neg:.1f}")
            if n <= 12 or idx % max(1, n // 8) == 0 or idx == n - 1:
                x_labels_svg.append(
                    f'<text x="{x:.1f}" y="{height - 10}" text-anchor="middle" font-size="10" fill="#64748b">{self._esc(labels[idx])}</text>'
                )

        return f"""
        <div class="chart-card">
          <h3>Tren Afek Positif vs Negatif per Bulan</h3>
          <svg viewBox="0 0 {width} {height}" class="chart-svg" role="img" aria-label="Tren Afek Bulanan">
            <line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" stroke="#cbd5e1" />
            <line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{width - pad_r}" y2="{pad_t + plot_h}" stroke="#cbd5e1" />
            <polyline fill="none" stroke="#10b981" stroke-width="2.5" points="{' '.join(coords_pos)}" />
            <polyline fill="none" stroke="#ef4444" stroke-width="2.5" points="{' '.join(coords_neg)}" />
            {''.join(x_labels_svg)}
          </svg>
          <div class="legend">
            <span><i class="dot" style="background:#10b981"></i> Afek Positif</span>
            <span><i class="dot" style="background:#ef4444"></i> Afek Negatif</span>
          </div>
        </div>
        """

    def _build_lsm_svg(self, lsm_result: Optional[AnalysisResult]) -> str:
        if not lsm_result or not lsm_result.findings or not lsm_result.findings.get("available"):
            return ""
        cats = lsm_result.findings.get("category_scores") or {}
        if not cats:
            return ""

        labels_map = {
            "personal_pronouns": "Kata Ganti Personal",
            "impersonal_pronouns": "Kata Ganti Impersonal",
            "prepositions": "Preposisi",
            "conjunctions": "Konjungsi",
            "negations": "Negasi",
            "quantifiers_adverbs": "Adverbia & Kuantifier",
        }
        rows = []
        for k, v in cats.items():
            pct = max(0.0, min(100.0, float(v) * 100.0))
            label = labels_map.get(k, k)
            rows.append(
                f"""
                <div class="bar-row">
                  <span class="bar-label">{self._esc(label)}</span>
                  <div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%"></div></div>
                  <span class="bar-val">{float(v):.3f}</span>
                </div>
                """
            )
        return f"""
        <div class="chart-card">
          <h3>Sinkronisasi Gaya Bahasa (LSM) per Kategori Kata Fungsi</h3>
          <div class="bar-list">{''.join(rows)}</div>
        </div>
        """

    def _render_evidence_items(self, result: AnalysisResult) -> str:
        items_html = []
        sample_ev = (result.findings or {}).get("sample_evidence") or []
        for ev in sample_ev[:6]:
            ts = self._esc(ev.get("timestamp", ""))
            sender = self._esc(ev.get("sender", ""))
            snippet = self._esc(ev.get("snippet", ""))
            note = self._esc(ev.get("note", ""))
            badge = ""
            if "repair_detected" in ev:
                badge = (
                    '<span class="pill pill-ok">Repair terdeteksi</span>'
                    if ev["repair_detected"]
                    else '<span class="pill pill-warn">Tanpa repair segera</span>'
                )
            items_html.append(
                f'<div class="quote-item"><div class="quote-meta"><strong>{sender}</strong> · {ts} {badge}</div>'
                f'<div class="quote-text">"{snippet}"</div>'
                + (f'<div class="quote-note">{note}</div>' if note else "")
                + "</div>"
            )

        for ref in (result.evidence_refs or [])[:5]:
            snippet = self._esc(ref.snippet or "[Teks disembunyikan oleh kebijakan privasi]")
            items_html.append(
                f'<div class="quote-item"><div class="quote-meta"><strong>{self._esc(ref.sender)}</strong> · {self._esc(ref.timestamp)} '
                f'<span class="pill">{self._esc(ref.evidence_subtype)}</span></div>'
                f'<div class="quote-text">"{snippet}"</div></div>'
            )

        if not items_html:
            return ""
        return f"""
        <details class="details-box">
          <summary>Lihat Bukti Kutipan Pesan ({len(items_html)})</summary>
          <div class="quotes-list">{''.join(items_html)}</div>
        </details>
        """

    def _render_research_box(self, result: AnalysisResult) -> str:
        ev = result.research_evidence or {}
        if not ev:
            return ""
        refs_html = []
        for _, item in ev.items():
            citation = self._esc(item.get("citation", ""))
            finding = self._esc(item.get("key_finding", ""))
            app = self._esc(item.get("application", ""))
            refs_html.append(
                f'<div class="ref-item"><div class="ref-cite">{citation}</div>'
                f'<p><strong>Temuan:</strong> {finding}</p>'
                f'<p><strong>Relevansi:</strong> {app}</p></div>'
            )
        return f"""
        <details class="details-box">
          <summary>Dasar Ilmiah & Referensi ({len(refs_html)})</summary>
          <div class="ref-list">{''.join(refs_html)}</div>
        </details>
        """

    def generate(self, evidence_bundle: Optional[Dict] = None) -> str:
        """Render complete standalone interactive HTML report."""
        if self.parser.messages:
            start_dt = self.parser.messages[0].timestamp.strftime("%d %b %Y")
            end_dt = self.parser.messages[-1].timestamp.strftime("%d %b %Y")
            period_str = f"{start_dt} – {end_dt}"
        else:
            period_str = "N/A"

        n_msgs = len(self.parser.messages)
        participants = ", ".join(sorted(self.parser.participants)) or "N/A"
        src = getattr(self.parser, "source_file", None) or "WhatsApp Chat"
        src_name = "[ANONYMIZED_SOURCE]" if str(src) == "[ANONYMIZED_SOURCE]" else Path(str(src)).name

        by_key = {r.key: r for r in self.results}
        emotion_svg = self._build_emotion_svg(by_key.get(AnalysisKey.EMOTION_TIMELINE))
        lsm_svg = self._build_lsm_svg(by_key.get(AnalysisKey.LINGUISTIC_STYLE_MATCHING))

        cards_html = []
        bib_seen = {}
        for r in self.results:
            if r.research_evidence:
                for k, v in r.research_evidence.items():
                    bib_seen[k] = v.get("citation", "")

            # Format scalar metrics cleanly
            kv_rows = []
            for fk, fv in (r.findings or {}).items():
                if isinstance(fv, (str, int, float, bool)) and fk not in ("limitations",):
                    kv_rows.append(
                        f'<div class="kv"><span>{self._esc(fk.replace("_", " "))}</span><strong>{self._esc(fv)}</strong></div>'
                    )
            kv_grid = f'<div class="kv-grid">{"".join(kv_rows[:8])}</div>' if kv_rows else ""

            lim_list = (r.findings or {}).get("limitations") or []
            lim_html = ""
            if isinstance(lim_list, list) and lim_list:
                lim_items = "".join(f"<li>{self._esc(li)}</li>" for li in lim_list[:4])
                lim_html = f'<div class="lim-box"><strong>Batasan Metodologis:</strong><ul>{lim_items}</ul></div>'

            cards_html.append(
                f"""
                <article class="var-card" data-title="{self._esc(r.name.lower())}">
                  <div class="var-head">
                    <h2>{self._esc(r.name)}</h2>
                    <span class="key-tag">{self._esc(r.key or 'metric')}</span>
                  </div>
                  <p class="var-desc">{self._esc(r.description)}</p>
                  <div class="insight-box">{self._esc(r.insight)}</div>
                  {kv_grid}
                  <div class="rec-box"><strong>Saran Refleksi:</strong> {self._esc(r.recommendation)}</div>
                  {lim_html}
                  {self._render_evidence_items(r)}
                  {self._render_research_box(r)}
                </article>
                """
            )

        bib_html = "".join(
            f"<li>{self._esc(cite)}</li>" for cite in bib_seen.values() if cite
        ) or "<li>Referensi ilmiah terlampir pada masing-masing kartu variabel.</li>"

        return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Laporan Analisis Chat — {self._esc(src_name)}</title>
<style>
  :root {{ --bg:#f8fafc; --card:#ffffff; --text:#0f172a; --muted:#475569; --border:#e2e8f0; --accent:#4f46e5; --accent-soft:#eef2ff; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.6; }}
  .container {{ max-width:980px; margin:0 auto; padding:28px 18px 60px; }}
  .hero {{ background:linear-gradient(135deg,#312e81,#4f46e5); color:#fff; border-radius:16px; padding:26px; margin-bottom:20px; }}
  .hero h1 {{ margin:0 0 8px; font-size:1.55rem; }}
  .meta-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:10px; margin-top:14px; }}
  .meta-item {{ background:rgba(255,255,255,0.14); padding:10px 12px; border-radius:10px; font-size:0.88rem; }}
  .disclaimer {{ background:#fffbeb; border:1px solid #fde68a; color:#92400e; padding:12px 16px; border-radius:10px; font-size:0.88rem; margin-bottom:18px; }}
  .toolbar {{ display:flex; gap:10px; margin-bottom:18px; flex-wrap:wrap; }}
  .search-input {{ flex:1; min-width:220px; padding:10px 14px; border:1px solid var(--border); border-radius:10px; font-size:0.95rem; }}
  .btn {{ background:var(--accent); color:#fff; border:none; padding:10px 16px; border-radius:10px; cursor:pointer; font-weight:600; }}
  .charts-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(320px,1fr)); gap:16px; margin-bottom:20px; }}
  .chart-card {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:16px; }}
  .chart-card h3 {{ margin:0 0 10px; font-size:1rem; }}
  .chart-svg {{ width:100%; height:auto; }}
  .legend {{ display:flex; gap:16px; font-size:0.85rem; color:var(--muted); margin-top:6px; }}
  .dot {{ display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:5px; }}
  .bar-list {{ display:flex; flex-direction:column; gap:8px; }}
  .bar-row {{ display:grid; grid-template-columns:145px 1fr 48px; align-items:center; gap:8px; font-size:0.85rem; }}
  .bar-track {{ background:#e2e8f0; height:10px; border-radius:999px; overflow:hidden; }}
  .bar-fill {{ background:var(--accent); height:100%; border-radius:999px; }}
  .var-card {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:20px; margin-bottom:16px; box-shadow:0 1px 2px rgba(15,23,42,0.04); }}
  .var-head {{ display:flex; justify-content:space-between; align-items:flex-start; gap:10px; }}
  .var-head h2 {{ margin:0; font-size:1.15rem; }}
  .key-tag {{ background:var(--accent-soft); color:var(--accent); font-size:0.75rem; padding:3px 9px; border-radius:999px; font-weight:600; }}
  .var-desc {{ color:var(--muted); font-size:0.9rem; margin:6px 0 12px; }}
  .insight-box {{ background:#f1f5f9; border-left:4px solid var(--accent); padding:10px 14px; border-radius:8px; margin-bottom:12px; white-space:pre-line; }}
  .kv-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:8px; margin-bottom:12px; }}
  .kv {{ background:#f8fafc; border:1px solid var(--border); border-radius:8px; padding:8px 10px; font-size:0.84rem; }}
  .kv span {{ display:block; color:var(--muted); text-transform:capitalize; font-size:0.78rem; }}
  .rec-box {{ font-size:0.9rem; color:#1e293b; margin-bottom:10px; }}
  .lim-box {{ font-size:0.84rem; color:#64748b; margin-bottom:10px; }}
  .lim-box ul {{ margin:4px 0 0 18px; padding:0; }}
  .details-box {{ margin-top:10px; border:1px solid var(--border); border-radius:10px; padding:8px 12px; background:#fafafa; }}
  .details-box summary {{ cursor:pointer; font-weight:600; font-size:0.88rem; color:var(--accent); }}
  .quote-item, .ref-item {{ padding:8px 0; border-bottom:1px solid var(--border); font-size:0.86rem; }}
  .quote-item:last-child, .ref-item:last-child {{ border-bottom:none; }}
  .quote-text {{ font-style:italic; color:#334155; margin-top:3px; }}
  .pill {{ display:inline-block; padding:2px 7px; border-radius:999px; font-size:0.75rem; background:#e2e8f0; }}
  .pill-ok {{ background:#dcfce7; color:#166534; }}
  .pill-warn {{ background:#fef3c7; color:#92400e; }}
  .bib-card {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:20px; margin-top:22px; }}
  @media print {{ .toolbar {{ display:none; }} body {{ background:#fff; }} }}
</style>
</head>
<body>
<div class="container">
  <header class="hero">
    <h1>Laporan Analisis Pola Komunikasi Chat</h1>
    <div>Berbasis Riset Komunikasi Diadik · Diproses 100% Lokal</div>
    <div class="meta-grid">
      <div class="meta-item"><strong>Sumber:</strong><br>{self._esc(src_name)}</div>
      <div class="meta-item"><strong>Periode:</strong><br>{self._esc(period_str)}</div>
      <div class="meta-item"><strong>Peserta & Pesan:</strong><br>{self._esc(participants)} ({n_msgs} pesan)</div>
      <div class="meta-item"><strong>Variabel Dipilih:</strong><br>{len(self.results)} variabel</div>
    </div>
  </header>

  <div class="disclaimer">
    <strong>Catatan Refleksi (Bukan Diagnosis Klinis):</strong> Seluruh metrik bersifat deskriptif/heuristik berbasis teks untuk membantu refleksi pola konflik dan keakraban pasangan. Teks chat tidak memuat nada suara maupun ekspresi nonverbal.
  </div>

  <div class="toolbar">
    <input id="filterInput" class="search-input" type="search" placeholder="Cari variabel atau kata kunci..." />
    <button class="btn" onclick="window.print()">Cetak / Simpan PDF</button>
  </div>

  <section class="charts-grid">
    {emotion_svg}
    {lsm_svg}
  </section>

  <main id="cardsContainer">
    {''.join(cards_html)}
  </main>

  <section class="bib-card">
    <h2>Daftar Pustaka Ilmiah</h2>
    <ol>{bib_html}</ol>
    <p style="font-size:0.82rem;color:#64748b;">Dibuat pada {datetime.now().strftime('%d %b %Y %H:%M')} · Local-First Chat Analyzer</p>
  </section>
</div>
<script>
(function() {{
  const input = document.getElementById('filterInput');
  const cards = Array.from(document.querySelectorAll('.var-card'));
  if (!input) return;
  input.addEventListener('input', function() {{
    const q = input.value.trim().toLowerCase();
    cards.forEach(function(c) {{
      const text = c.textContent.toLowerCase();
      c.style.display = (!q || text.includes(q)) ? '' : 'none';
    }});
  }});
}})();
</script>
</body>
</html>
"""
