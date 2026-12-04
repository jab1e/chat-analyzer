"""Standalone interactive HTML report generator (Editorial Warm Paper)."""

from datetime import datetime
import html as _html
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

    @staticmethod
    def _catmull_rom_bezier_path(pts: List[tuple], min_y: float, max_y: float) -> str:
        if not pts:
            return ""
        if len(pts) == 1:
            return f"M {pts[0][0]:.1f},{pts[0][1]:.1f}"
        def clamp_y(y: float) -> float:
            return max(min_y, min(max_y, y))
        parts = [f"M {pts[0][0]:.1f},{pts[0][1]:.1f}"]
        for i in range(len(pts) - 1):
            p0 = pts[0 if i == 0 else i - 1]
            p1 = pts[i]
            p2 = pts[i + 1]
            p3 = pts[i + 2 if i + 2 < len(pts) else len(pts) - 1]
            cp1x = p1[0] + (p2[0] - p0[0]) / 6.0
            cp1y = clamp_y(p1[1] + (p2[1] - p0[1]) / 6.0)
            cp2x = p2[0] - (p3[0] - p1[0]) / 6.0
            cp2y = clamp_y(p2[1] - (p3[1] - p1[1]) / 6.0)
            parts.append(f"C {cp1x:.1f},{cp1y:.1f} {cp2x:.1f},{cp2y:.1f} {p2[0]:.1f},{p2[1]:.1f}")
        return " ".join(parts)

    def _build_emotion_svg(self, timeline_result: Optional[AnalysisResult]) -> str:
        if not timeline_result or not timeline_result.findings:
            return ""
        monthly = timeline_result.findings.get("monthly_data") or timeline_result.findings.get("months") or []
        if not isinstance(monthly, list) or len(monthly) < 2:
            return ""

        width, height = 640, 215
        pad_l, pad_r, pad_t, pad_b = 44, 18, 20, 32
        plot_w = width - pad_l - pad_r
        plot_h = height - pad_t - pad_b
        base_y = pad_t + plot_h

        points_pos, points_neg, labels, totals = [], [], [], []
        max_val = 0.05
        for item in monthly:
            pos = float(item.get("positive_rate", item.get("positive", 0)) or 0)
            neg = float(item.get("negative_rate", item.get("negative", 0)) or 0)
            max_val = max(max_val, pos, neg)
            labels.append(str(item.get("month", ""))[:7])
            totals.append(int(item.get("total", item.get("message_count", 0)) or 0))
            points_pos.append(pos)
            points_neg.append(neg)

        n = len(monthly)
        step_w = plot_w / max(n - 1, 1)
        pts_pos, pts_neg, x_labels_svg, hits_svg = [], [], [], []
        for idx in range(n):
            x = pad_l + idx * step_w
            y_pos = base_y - (points_pos[idx] / max_val) * plot_h
            y_neg = base_y - (points_neg[idx] / max_val) * plot_h
            pts_pos.append((x, y_pos))
            pts_neg.append((x, y_neg))
            if n <= 10 or idx % max(1, n // 6) == 0 or idx == n - 1:
                x_labels_svg.append(
                    f'<text x="{x:.1f}" y="{height - 8}" text-anchor="middle" font-size="10" fill="#78716C">{self._esc(labels[idx])}</text>'
                )
            hit_x = max(pad_l, x - step_w / 2.0)
            hit_w = (step_w / 2.0 + 4.0) if (idx == 0 or idx == n - 1) else step_w
            hits_svg.append(
                f'<rect class="chart-hit" x="{hit_x:.1f}" y="{pad_t}" width="{hit_w:.1f}" height="{plot_h}" fill="transparent" '
                f'data-x="{x:.1f}" data-yp="{y_pos:.1f}" data-yn="{y_neg:.1f}" data-month="{self._esc(labels[idx])}" '
                f'data-pos="{points_pos[idx]*100:.1f}" data-neg="{points_neg[idx]*100:.1f}" data-total="{totals[idx]}" />'
            )

        pos_line = self._catmull_rom_bezier_path(pts_pos, pad_t, base_y)
        neg_line = self._catmull_rom_bezier_path(pts_neg, pad_t, base_y)
        pos_area = f"{pos_line} L {pts_pos[-1][0]:.1f},{base_y} L {pts_pos[0][0]:.1f},{base_y} Z"
        neg_area = f"{neg_line} L {pts_neg[-1][0]:.1f},{base_y} L {pts_neg[0][0]:.1f},{base_y} Z"
        grid_svg = "".join(
            f'<line x1="{pad_l}" y1="{base_y - frac * plot_h:.1f}" x2="{width - pad_r}" y2="{base_y - frac * plot_h:.1f}" '
            f'stroke="#E7E5E4" stroke-dasharray="{"3 3" if frac > 0 else ""}" />'
            f'<text x="{pad_l - 6}" y="{base_y - frac * plot_h + 3:.1f}" text-anchor="end" font-size="10" fill="#78716C">{round(frac * max_val * 100)}%</text>'
            for frac in (0.0, 0.5, 1.0)
        )

        return f"""
        <div class="chart-card emotion-chart-box">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
            <h3 style="margin:0;">Tren Suasana Hangat vs Tegang</h3>
            <div class="chart-tooltip" style="font-size:0.8rem;color:#57534E;background:#FAF9F6;border:1px solid rgba(28,25,23,0.09);padding:4px 10px;border-radius:8px;">Sentuh / arahkan kursor ke grafik</div>
          </div>
          <svg viewBox="0 0 {width} {height}" class="chart-svg" role="img" aria-label="Tren Afek Bulanan">
            <defs>
              <linearGradient id="pyPosGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#15803D" stop-opacity="0.18"/><stop offset="100%" stop-color="#15803D" stop-opacity="0.0"/></linearGradient>
              <linearGradient id="pyNegGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#B45309" stop-opacity="0.18"/><stop offset="100%" stop-color="#B45309" stop-opacity="0.0"/></linearGradient>
            </defs>
            {grid_svg}
            <path d="{pos_area}" fill="url(#pyPosGrad)" />
            <path d="{neg_area}" fill="url(#pyNegGrad)" />
            <path d="{pos_line}" fill="none" stroke="#15803D" stroke-width="2.5" stroke-linecap="round" />
            <path d="{neg_line}" fill="none" stroke="#B45309" stroke-width="2.5" stroke-linecap="round" />
            <line class="chart-guide" x1="0" y1="{pad_t}" x2="0" y2="{base_y}" stroke="#A8A29E" stroke-dasharray="3 3" style="opacity:0;" />
            <circle class="dot-pos" cx="0" cy="0" r="4.5" fill="#15803D" stroke="#fff" stroke-width="1.5" style="opacity:0;" />
            <circle class="dot-neg" cx="0" cy="0" r="4.5" fill="#B45309" stroke="#fff" stroke-width="1.5" style="opacity:0;" />
            {''.join(x_labels_svg)}
            {''.join(hits_svg)}
          </svg>
          <div class="legend">
            <span><i class="dot" style="background:#15803D"></i> Nada Hangat</span>
            <span><i class="dot" style="background:#B45309"></i> Nada Tegang</span>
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
            "personal_pronouns": "Kata Ganti Orang",
            "impersonal_pronouns": "Kata Tunjuk",
            "prepositions": "Kata Depan",
            "conjunctions": "Kata Penghubung",
            "negations": "Kata Negasi",
            "quantifiers_adverbs": "Penekanan & Keterangan",
        }
        rows = []
        for k, v in cats.items():
            pct = max(0.0, min(100.0, float(v) * 100.0))
            label = labels_map.get(k, k)
            rows.append(
                f'<div class="bar-row"><span class="bar-label">{self._esc(label)}</span>'
                f'<div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%"></div></div>'
                f'<span class="bar-val">{round(pct)}%</span></div>'
            )
        return f"""
        <div class="chart-card">
          <h3>Keselarasan Gaya Bahasa (LSM)</h3>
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
            items_html.append(
                f'<div class="quote-item"><div class="quote-meta"><strong>{sender}</strong> · {ts}</div>'
                f'<div class="quote-text">"{snippet}"</div></div>'
            )

        for ref in (result.evidence_refs or [])[:5]:
            snippet = self._esc(ref.snippet or "[Teks disembunyikan oleh kebijakan privasi]")
            items_html.append(
                f'<div class="quote-item"><div class="quote-meta"><strong>{self._esc(ref.sender)}</strong> · {self._esc(ref.timestamp)}</div>'
                f'<div class="quote-text">"{snippet}"</div></div>'
            )

        if not items_html:
            return ""
        return f"""
        <details class="details-box">
          <summary>Contoh Kutipan Pesan ({len(items_html)})</summary>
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
            refs_html.append(f'<div class="ref-item"><strong>{citation}</strong><p>{finding}</p></div>')
        return f"""
        <details class="details-box">
          <summary>Dasar Ilmiah &amp; Referensi ({len(refs_html)})</summary>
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

            lim_list = (r.findings or {}).get("limitations") or []
            lim_html = ""
            if isinstance(lim_list, list) and lim_list:
                lim_items = "".join(f"<li>{self._esc(li)}</li>" for li in lim_list[:3])
                lim_html = f'<details class="details-box"><summary>Batasan Metodologis</summary><ul>{lim_items}</ul></details>'

            cards_html.append(
                f"""
                <article class="var-card" data-title="{self._esc(r.name.lower())}">
                  <h2>{self._esc(r.name)}</h2>
                  <p class="var-desc">{self._esc(r.description)}</p>
                  <p class="insight-text">{self._esc(r.insight)}</p>
                  <div class="rec-box"><strong>Bahan Refleksi:</strong> {self._esc(r.recommendation)}</div>
                  {self._render_evidence_items(r)}
                  {self._render_research_box(r)}
                  {lim_html}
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
<title>Jurnal Refleksi Chat — {self._esc(src_name)}</title>
<style>
  :root {{ --paper:#FAF9F6; --card:#FFFFFF; --ink:#1C1917; --ink2:#57534E; --muted:#78716C; --line:rgba(28,25,23,0.09); --accent:#B45309; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--paper); color:var(--ink); line-height:1.68; font-size:16px; }}
  .container {{ max-width:720px; margin:0 auto; padding:32px 20px 64px; }}
  .hero {{ padding-bottom:22px; border-bottom:1px solid var(--line); margin-bottom:22px; }}
  .eyebrow {{ font-size:0.8rem; text-transform:uppercase; letter-spacing:0.06em; color:var(--accent); font-weight:700; margin-bottom:6px; }}
  .hero h1 {{ margin:0 0 8px; font-size:1.7rem; line-height:1.25; }}
  .meta-line {{ display:flex; flex-wrap:wrap; gap:14px; font-size:0.9rem; color:var(--ink2); margin-top:10px; }}
  .disclaimer {{ background:#F5F5F4; border-left:3px solid var(--accent); padding:14px 16px; border-radius:8px; font-size:0.9rem; color:var(--ink2); margin-bottom:22px; }}
  .toolbar {{ display:flex; gap:10px; margin-bottom:20px; flex-wrap:wrap; }}
  .search-input {{ flex:1; min-width:200px; padding:11px 14px; border:1px solid var(--line); border-radius:10px; font-size:0.95rem; background:#fff; }}
  .btn {{ background:var(--ink); color:#fff; border:none; padding:11px 16px; border-radius:10px; cursor:pointer; font-weight:600; }}
  .chart-card, .var-card, .bib-card {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:24px; margin-bottom:18px; }}
  .chart-card h3 {{ margin:0 0 12px; font-size:1.05rem; }}
  .chart-svg {{ width:100%; height:auto; }}
  .legend {{ display:flex; gap:16px; font-size:0.85rem; color:var(--ink2); margin-top:8px; }}
  .dot {{ display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; }}
  .bar-list {{ display:flex; flex-direction:column; gap:10px; }}
  .bar-row {{ display:grid; grid-template-columns:150px 1fr 44px; align-items:center; gap:10px; font-size:0.88rem; }}
  .bar-track {{ background:#F5F5F4; height:9px; border-radius:999px; overflow:hidden; }}
  .bar-fill {{ background:var(--accent); height:100%; border-radius:999px; }}
  .var-card h2 {{ margin:0 0 4px; font-size:1.18rem; }}
  .var-desc {{ color:var(--muted); font-size:0.9rem; margin:0 0 12px; }}
  .insight-text {{ font-size:1rem; color:var(--ink); margin:0 0 12px; white-space:pre-line; }}
  .rec-box {{ background:var(--paper); padding:12px 14px; border-radius:10px; font-size:0.92rem; color:var(--ink2); margin-bottom:10px; }}
  .details-box {{ margin-top:8px; font-size:0.88rem; color:var(--ink2); }}
  .details-box summary {{ cursor:pointer; font-weight:600; color:var(--accent); padding:4px 0; }}
  .quote-item, .ref-item {{ padding:8px 0; border-bottom:1px solid var(--line); }}
  .quote-item:last-child, .ref-item:last-child {{ border-bottom:none; }}
  .quote-text {{ font-style:italic; color:var(--ink2); }}
  @media print {{ .toolbar {{ display:none; }} }}
</style>
</head>
<body>
<div class="container">
  <header class="hero">
    <div class="eyebrow">Jurnal Refleksi Komunikasi</div>
    <h1>Pola Konflik &amp; Keakraban Percakapan</h1>
    <div class="meta-line">
      <span><strong>Sumber:</strong> {self._esc(src_name)}</span>
      <span><strong>Periode:</strong> {self._esc(period_str)}</span>
      <span><strong>Peserta:</strong> {self._esc(participants)} ({n_msgs} pesan)</span>
    </div>
  </header>

  <div class="disclaimer">
    <strong>Catatan:</strong> Ringkasan ini bersifat cermin refleksi berbasis teks untuk membantu obrolan pasangan, bukan diagnosis klinis.
  </div>

  <div class="toolbar">
    <input id="filterInput" class="search-input" type="search" placeholder="Cari topik atau kata kunci..." />
    <button class="btn" onclick="window.print()">Cetak / PDF</button>
  </div>

  {emotion_svg}
  {lsm_svg}

  <main id="cardsContainer">
    {''.join(cards_html)}
  </main>

  <section class="bib-card">
    <h2>Daftar Pustaka Ilmiah</h2>
    <ol>{bib_html}</ol>
    <p style="font-size:0.82rem;color:#78716C;">Dibuat pada {datetime.now().strftime('%d %b %Y %H:%M')} · Local-First Chat Analyzer</p>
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
      c.style.display = (!q || c.textContent.toLowerCase().includes(q)) ? '' : 'none';
    }});
  }});
}})();
</script>
</body>
</html>
"""
