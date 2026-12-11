/* 100% Client-Side Standalone HTML & OOXML (.docx) Exporters (Editorial Warm Paper) */
(function (global) {
  "use strict";

  function esc(val) {
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function catmullRomToBezierPath(pts, minY, maxY) {
    if (!pts.length) return "";
    if (pts.length === 1) return `M ${pts[0].x.toFixed(1)},${pts[0].y.toFixed(1)}`;
    const clampY = (y) => Math.max(minY, Math.min(maxY, y));
    let d = `M ${pts[0].x.toFixed(1)},${pts[0].y.toFixed(1)}`;
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[i === 0 ? 0 : i - 1];
      const p1 = pts[i];
      const p2 = pts[i + 1];
      const p3 = pts[i + 2 < pts.length ? i + 2 : pts.length - 1];
      const cp1x = p1.x + (p2.x - p0.x) / 6;
      const cp1y = clampY(p1.y + (p2.y - p0.y) / 6);
      const cp2x = p2.x - (p3.x - p1.x) / 6;
      const cp2y = clampY(p2.y - (p3.y - p1.y) / 6);
      d += ` C ${cp1x.toFixed(1)},${cp1y.toFixed(1)} ${cp2x.toFixed(1)},${cp2y.toFixed(1)} ${p2.x.toFixed(1)},${p2.y.toFixed(1)}`;
    }
    return d;
  }

  function buildEmotionSvg(timelineResult) {
    if (!timelineResult || !timelineResult.findings || !Array.isArray(timelineResult.findings.monthly_data)) return "";
    const monthly = timelineResult.findings.monthly_data;
    if (monthly.length < 2) {
      return `<div class="chart-card"><h3>Tren Penanda Leksikal</h3><p style="margin:0;font-size:0.86rem;color:#57534E;">Minimal butuh 2 bulan dengan pesan teks untuk menggambar tren hitungan.</p></div>`;
    }
    const w = 640, h = 215, pl = 44, pr = 18, pt = 20, pb = 32;
    const pw = w - pl - pr, ph = h - pt - pb;
    const baseY = pt + ph;
    let maxV = 0.05;
    for (const m of monthly) maxV = Math.max(maxV, m.positive_rate || 0, m.negative_rate || 0);
    maxV = Math.ceil(maxV * 100) / 100;

    const posPts = [], negPts = [], xLabels = [], hits = [];
    const stepW = pw / Math.max(monthly.length - 1, 1);

    monthly.forEach((m, idx) => {
      const x = pl + idx * stepW;
      const yp = baseY - ((m.positive_rate || 0) / maxV) * ph;
      const yn = baseY - ((m.negative_rate || 0) / maxV) * ph;
      posPts.push({ x, y: yp });
      negPts.push({ x, y: yn });
      if (monthly.length <= 10 || idx % Math.max(1, Math.floor(monthly.length / 6)) === 0 || idx === monthly.length - 1) {
        xLabels.push(`<text x="${x.toFixed(1)}" y="${h - 8}" text-anchor="middle" font-size="10" fill="#57534E">${esc(m.month)}</text>`);
      }
      const hitX = Math.max(pl, x - stepW / 2);
      const hitW = (idx === 0 || idx === monthly.length - 1) ? stepW / 2 + 4 : stepW;
      hits.push(`<rect class="chart-hit" tabindex="0" role="button" aria-label="${esc(m.month)}: penanda positif ${((m.positive_rate || 0) * 100).toFixed(1)}%, penanda negatif ${((m.negative_rate || 0) * 100).toFixed(1)}%" x="${hitX.toFixed(1)}" y="${pt}" width="${hitW.toFixed(1)}" height="${ph}" fill="transparent" data-x="${x.toFixed(1)}" data-yp="${yp.toFixed(1)}" data-yn="${yn.toFixed(1)}" data-month="${esc(m.month)}" data-pos="${((m.positive_rate || 0) * 100).toFixed(1)}" data-neg="${((m.negative_rate || 0) * 100).toFixed(1)}" data-total="${esc(m.total || 0)}" />`);
    });

    const posLine = catmullRomToBezierPath(posPts, pt, baseY);
    const negLine = catmullRomToBezierPath(negPts, pt, baseY);
    const posArea = `${posLine} L ${posPts[posPts.length - 1].x.toFixed(1)},${baseY} L ${posPts[0].x.toFixed(1)},${baseY} Z`;
    const negArea = `${negLine} L ${negPts[negPts.length - 1].x.toFixed(1)},${baseY} L ${negPts[0].x.toFixed(1)},${baseY} Z`;

    const gridLines = [0, 0.5, 1].map((frac) => {
      const gy = baseY - frac * ph;
      const label = `${Math.round(frac * maxV * 100)}%`;
      return `<line x1="${pl}" y1="${gy.toFixed(1)}" x2="${w - pr}" y2="${gy.toFixed(1)}" stroke="#E7E5E4" stroke-dasharray="${frac === 0 ? "" : "3 3"}" /><text x="${pl - 6}" y="${(gy + 3).toFixed(1)}" text-anchor="end" font-size="10" fill="#57534E">${label}</text>`;
    }).join("");

    const uid = Math.random().toString(36).slice(2, 8);
    return `<div class="chart-card emotion-chart-box">
      <div class="chart-head-row">
        <h3>Tren Penanda Leksikal</h3>
        <div class="chart-tooltip" aria-live="polite">Sentuh / arahkan kursor ke grafik untuk detail bulan</div>
      </div>
      <svg viewBox="0 0 ${w} ${h}" class="chart-svg">
        <defs>
          <linearGradient id="posGrad_${uid}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#15803D" stop-opacity="0.18" />
            <stop offset="100%" stop-color="#15803D" stop-opacity="0.0" />
          </linearGradient>
          <linearGradient id="negGrad_${uid}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#B45309" stop-opacity="0.18" />
            <stop offset="100%" stop-color="#B45309" stop-opacity="0.0" />
          </linearGradient>
        </defs>
        ${gridLines}
        <path d="${posArea}" fill="url(#posGrad_${uid})" />
        <path d="${negArea}" fill="url(#negGrad_${uid})" />
        <path d="${posLine}" fill="none" stroke="#15803D" stroke-width="2.5" stroke-linecap="round" />
        <path d="${negLine}" fill="none" stroke="#B45309" stroke-width="2.5" stroke-linecap="round" />
        <line class="chart-guide" x1="0" y1="${pt}" x2="0" y2="${baseY}" stroke="#A8A29E" stroke-dasharray="3 3" style="opacity:0;" />
        <circle class="dot-pos" cx="0" cy="0" r="4.5" fill="#15803D" stroke="#fff" stroke-width="1.5" style="opacity:0;" />
        <circle class="dot-neg" cx="0" cy="0" r="4.5" fill="#B45309" stroke="#fff" stroke-width="1.5" style="opacity:0;" />
        ${xLabels.join("")}
        ${hits.join("")}
      </svg>
      <div class="legend"><span><i class="dot" style="background:#15803D"></i>Penanda positif</span><span><i class="dot" style="background:#B45309"></i>Penanda negatif</span></div>
    </div>`;
  }

  function buildBalanceMeter(conflictResult) {
    if (!conflictResult || !conflictResult.findings) return "";
    const f = conflictResult.findings;
    if (!f.total_text_messages) return `<div class="chart-card"><h3>Hitungan Penanda Kata/Emoji</h3><p>Tidak ada pesan teks yang tersedia.</p></div>`;
    const pos = f.positive_messages || 0;
    const neu = f.neutral_messages || 0;
    const neg = f.negative_messages || 0;
    const total = Math.max(pos + neu + neg, 1);
    const hasMessages = pos + neu + neg > 0;
    const pPos = hasMessages ? (pos / total * 100).toFixed(1) : "0.0";
    const pNeu = hasMessages ? (neu / total * 100).toFixed(1) : "0.0";
    const pNeg = hasMessages ? (neg / total * 100).toFixed(1) : "0.0";
    const ctxPills = [];
    if (f.relational_friction_messages != null) ctxPills.push(`Pesan bertanda negatif: ${esc(f.relational_friction_messages)}`);
    if (f.external_stress_messages) ctxPills.push(`Pesan cocok aturan konteks eksternal: ${esc(f.external_stress_messages)}`);
    if (f.dramatic_playful_messages) ctxPills.push(`Pesan yang dapet label emoji drama: ${esc(f.dramatic_playful_messages)}`);
    const ctxLine = ctxPills.length
      ? `<div style="margin-top:8px;padding-top:8px;border-top:1px solid rgba(28,25,23,0.08);font-size:0.78rem;color:#57534E;">Kategori hitungan heuristik: ${ctxPills.join(" · ")}</div>`
      : "";
    return `<div class="chart-card">
      <h3>Hitungan Penanda Kata/Emoji</h3>
      <p>Jumlah pesan dengan penanda leksikal cocok; satu pesan masuk satu kategori berdasarkan dominasi.</p>
      <div class="seg-track">
        <div class="seg-pos" style="width:${pPos}%" title="Penanda positif: ${pos}"></div>
        <div class="seg-neu" style="width:${pNeu}%" title="Tanpa dominasi penanda positif/negatif: ${neu}"></div>
        <div class="seg-neg" style="width:${pNeg}%" title="Penanda negatif: ${neg}"></div>
      </div>
      <div class="legend" style="justify-content:space-between;flex-wrap:wrap;">
        <span><i class="dot" style="background:#15803D"></i>Penanda positif ${pos} (${pPos}%)</span>
        <span><i class="dot" style="background:#D6D3D1"></i>Tanpa dominasi ${neu} (${pNeu}%)</span>
        <span><i class="dot" style="background:#B45309"></i>Penanda negatif ${neg} (${pNeg}%)</span>
      </div>
      ${ctxLine}
    </div>`;
  }

  function buildResponsivenessMeter(respResult) {
    if (!respResult || !respResult.findings || !respResult.findings.total_bids) return "";
    const f = respResult.findings;
    const pct = Math.max(0, Math.min(100, Number(f.overall_responsiveness_pct || 0)));
    return `<div class="chart-card">
      <h3>Balasan dalam jendela aturan</h3>
      <div class="bar-row" style="grid-template-columns:1fr 48px;">
        <div class="bar-track" style="height:12px;"><div class="bar-fill" style="width:${pct.toFixed(1)}%;background:#15803D;"></div></div>
        <strong>${pct}%</strong>
      </div>
      <div style="font-size:0.82rem;color:#57534E;margin-top:6px;">${esc(f.total_turned_toward)} dari ${esc(f.total_bids)} pesan diikuti pesan dari peserta lain dalam jendela hitung. Isi balasan tidak dinilai.</div>
    </div>`;
  }

  function bindChartTooltips(root) {
    const scope = root || document;
    scope.querySelectorAll(".emotion-chart-box").forEach((box) => {
      const tip = box.querySelector(".chart-tooltip");
      const guide = box.querySelector(".chart-guide");
      const dotP = box.querySelector(".dot-pos");
      const dotN = box.querySelector(".dot-neg");
      if (!tip || !guide || !dotP || !dotN) return;
      const show = (hit) => {
        const x = hit.getAttribute("data-x");
        const yp = hit.getAttribute("data-yp");
        const yn = hit.getAttribute("data-yn");
        guide.setAttribute("x1", x); guide.setAttribute("x2", x); guide.style.opacity = "1";
        dotP.setAttribute("cx", x); dotP.setAttribute("cy", yp); dotP.style.opacity = "1";
        dotN.setAttribute("cx", x); dotN.setAttribute("cy", yn); dotN.style.opacity = "1";
        tip.textContent = `${hit.getAttribute("data-month")}: penanda positif ${hit.getAttribute("data-pos")}% · penanda negatif ${hit.getAttribute("data-neg")}% (${hit.getAttribute("data-total")} pesan)`;
      };
      box.querySelectorAll(".chart-hit").forEach((hit) => {
        hit.addEventListener("mouseenter", () => show(hit));
        hit.addEventListener("focus", () => show(hit));
        hit.addEventListener("touchstart", () => show(hit), { passive: true });
        hit.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            show(hit);
          }
        });
      });
    });
  }

  function buildLsmBars(lsmResult) {
    if (!lsmResult || !lsmResult.findings || !lsmResult.findings.available) return "";
    const cats = lsmResult.findings.category_scores || {};
    const entries = Object.entries(cats);
    if (!entries.length) {
      return `<div class="chart-card"><h3>Keselarasan Gaya Bahasa (LSM)</h3><p style="margin:0;font-size:0.86rem;color:#57534E;">Belum cukup data kata fungsi untuk menghitung rincian per kategori.</p></div>`;
    }
    const labels = {
      personal_pronouns: "Kata Ganti Orang",
      impersonal_pronouns: "Kata Tunjuk",
      prepositions: "Kata Depan",
      conjunctions: "Kata Penghubung",
      negations: "Kata Negasi",
      quantifiers_adverbs: "Penekanan & Keterangan"
    };
    const rows = entries.map(([k, v]) => {
      const pct = Math.max(0, Math.min(100, Number(v) * 100));
      return `<div class="bar-row"><span>${esc(labels[k] || k)}</span><div class="bar-track"><div class="bar-fill" style="width:${pct.toFixed(1)}%"></div></div><strong>${Math.round(pct)}%</strong></div>`;
    });
    return `<div class="chart-card"><h3>Keselarasan Gaya Bahasa (LSM)</h3><div class="bar-list">${rows.join("")}</div></div>`;
  }

  function generateStandaloneHtml(summary, results) {
    const byKey = Object.fromEntries(results.map((r) => [r.key, r]));
    const emotionSvg = buildEmotionSvg(byKey.emotion_timeline);
    const lsmBars = buildLsmBars(byKey.linguistic_style_matching);

    const cards = results.map((r) => {
      const evHtml = (r.sample_evidence && r.sample_evidence.length)
        ? `<details class="details-box"><summary>Contoh Kutipan Pesan (${r.sample_evidence.length})</summary>${r.sample_evidence.map((e) => `<div class="quote-item"><strong>${esc(e.sender)}</strong> · ${esc(e.timestamp)}<div class="quote-text">"${esc(e.snippet)}"</div></div>`).join("")}</details>`
        : "";
      return `<article class="var-card">
        <div class="card-top">
          <div>
            <h2>${esc(r.name)}</h2>
            <p class="var-desc">${esc(r.description)}</p>
          </div>
          <div class="metric-pill">
            <strong>${esc(r.headline_metric || "")}</strong>
            <span>${esc(r.headline_label || "")}</span>
          </div>
        </div>
        <p class="insight-text">${esc(r.insight)}</p>
        <div class="rec-box"><strong>Bahan Refleksi:</strong> ${esc(r.recommendation)}</div>
        <details class="details-box">
          <summary>Dasar Ilmiah &amp; Referensi</summary>
          <p class="cite-p">${esc(r.citation)} · DOI: <a href="https://doi.org/${esc(r.doi)}" target="_blank" rel="noopener noreferrer">${esc(r.doi)}</a></p>
        </details>
        ${evHtml}
      </article>`;
    }).join("");

    const bib = results.map((r) => `<li>${esc(r.citation)} (DOI: ${esc(r.doi)})</li>`).join("");

    return `<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Jurnal Refleksi Chat — ${esc(summary.filename)}</title>
<style>
  :root { --paper:#FAF9F6; --card:#FFFFFF; --ink:#1C1917; --ink2:#57534E; --muted:#57534E; --line:rgba(28,25,23,0.09); --accent:#B45309; --accent-bg:#FEF3C7; }
  * { box-sizing:border-box; }
  :focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
  body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--paper); color:var(--ink); line-height:1.68; font-size:16px; }
  .wrap { max-width:720px; margin:0 auto; padding:32px 20px 64px; }
  .hero { padding-bottom:24px; border-bottom:1px solid var(--line); margin-bottom:24px; }
  .eyebrow { font-size:0.82rem; text-transform:uppercase; letter-spacing:0.06em; color:var(--accent); font-weight:700; margin-bottom:6px; }
  .hero h1 { margin:0 0 8px; font-size:1.75rem; line-height:1.25; letter-spacing:-0.02em; }
  .meta { display:flex; flex-wrap:wrap; gap:16px; margin-top:14px; font-size:0.9rem; color:var(--ink2); }
  .disclaimer { background:#F5F5F4; border-left:3px solid var(--accent); padding:14px 16px; border-radius:8px; font-size:0.9rem; color:var(--ink2); margin-bottom:24px; }
  .chart-card, .var-card, .bib-card { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:24px; margin-bottom:20px; }
  .chart-head-row { display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:10px; }
  .chart-card h3 { margin:0; font-size:1.05rem; }
  .chart-tooltip { font-size:0.82rem; color:var(--ink2); background:#FAF9F6; border:1px solid var(--line); padding:4px 10px; border-radius:8px; }
  .chart-svg { width:100%; height:auto; }
  .seg-track { display:flex; height:12px; border-radius:999px; overflow:hidden; background:#F5F5F4; margin:10px 0 8px; }
  .seg-pos { background:#15803D; } .seg-neu { background:#D6D3D1; } .seg-neg { background:#B45309; }
  .legend { display:flex; gap:16px; font-size:0.85rem; color:var(--ink2); margin-top:8px; }
  .dot { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; }
  .bar-list { display:flex; flex-direction:column; gap:10px; }
  .bar-row { display:grid; grid-template-columns:150px 1fr 44px; align-items:center; gap:10px; font-size:0.88rem; }
  .bar-track { background:#F5F5F4; height:9px; border-radius:999px; overflow:hidden; }
  .bar-fill { background:var(--accent); height:100%; border-radius:999px; }
  .card-top { display:flex; justify-content:space-between; align-items:flex-start; gap:16px; flex-wrap:wrap; }
  .var-card h2 { margin:0 0 4px; font-size:1.18rem; line-height:1.35; }
  .var-desc { color:var(--muted); font-size:0.9rem; margin:0; }
  .metric-pill { background:#FAF9F6; border:1px solid var(--line); border-radius:10px; padding:10px 14px; text-align:right; min-width:110px; }
  .metric-pill strong { display:block; font-size:1.25rem; color:var(--accent); line-height:1.2; }
  .metric-pill span { font-size:0.76rem; color:var(--muted); }
  .insight-text { margin:16px 0 12px; font-size:1.02rem; color:var(--ink); }
  .rec-box { background:#FAF9F6; padding:12px 14px; border-radius:10px; font-size:0.93rem; color:var(--ink2); margin-bottom:12px; }
  .details-box { margin-top:10px; font-size:0.88rem; color:var(--ink2); }
  .details-box summary { cursor:pointer; font-weight:600; color:var(--accent); padding:4px 0; }
  .cite-p { margin:8px 0 0; font-size:0.85rem; }
  .quote-item { padding:8px 0; border-bottom:1px solid var(--line); }
  .quote-item:last-child { border-bottom:none; }
  .quote-text { font-style:italic; color:var(--ink2); margin-top:2px; }
  .bib-card h2 { margin:0 0 12px; font-size:1.1rem; }
  .bib-card ol { margin:0; padding-left:20px; font-size:0.86rem; color:var(--ink2); }
  .bib-card li { margin-bottom:6px; }
  @media (max-width: 520px) { .bar-row { grid-template-columns:1fr; gap:4px; } }
</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <div class="eyebrow">Jurnal Refleksi Komunikasi</div>
    <h1>Ringkasan Pola Pesan Kalian</h1>
    <div class="meta">
      <span><strong>Sumber:</strong> ${esc(summary.filename)}</span>
      <span><strong>Periode:</strong> ${esc(summary.period)}</span>
      <span><strong>Peserta:</strong> ${esc((summary.participants || []).join(", "))} (${esc(summary.total_messages)} pesan)</span>
      ${summary.total_filtered ? `<span><strong>Disaring:</strong> ${esc(summary.total_filtered)} pesan pihak ke-3 / copy-paste</span>` : ""}
    </div>
  </header>
  <div class="disclaimer"><strong>Catatan Kecil:</strong> Angka-angka di sini cuma cermin ringan buat bahan ngobrol bareng pasangan, bukan diagnosis psikologis ya. Teks chat nggak merekam nada suara atau ekspresi wajah.</div>
  ${emotionSvg}
  ${lsmBars}
  <main>${cards}</main>
  <section class="bib-card"><h2>Daftar Pustaka Ilmiah</h2><ol>${bib}</ol></section>
</div>
<script>(${bindChartTooltips.toString()})(document);</script>
</body>
</html>`;
  }

  const CRC_TABLE = (() => {
    const t = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let c = i;
      for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
      t[i] = c >>> 0;
    }
    return t;
  })();

  function crc32(bytes) {
    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  }

  function buildZip(files) {
    const encoder = new TextEncoder();
    const localParts = [];
    const centralParts = [];
    let offset = 0;
    for (const f of files) {
      const nameBytes = encoder.encode(f.name);
      const dataBytes = typeof f.content === "string" ? encoder.encode(f.content) : f.content;
      const crc = crc32(dataBytes);
      const lh = new Uint8Array(30 + nameBytes.length);
      const lv = new DataView(lh.buffer);
      lv.setUint32(0, 0x04034b50, true);
      lv.setUint16(4, 20, true);
      lv.setUint16(8, 0, true);
      lv.setUint32(14, crc, true);
      lv.setUint32(18, dataBytes.length, true);
      lv.setUint32(22, dataBytes.length, true);
      lv.setUint16(26, nameBytes.length, true);
      lh.set(nameBytes, 30);
      localParts.push(lh, dataBytes);

      const ch = new Uint8Array(46 + nameBytes.length);
      const cv = new DataView(ch.buffer);
      cv.setUint32(0, 0x02014b50, true);
      cv.setUint16(4, 20, true);
      cv.setUint16(6, 20, true);
      cv.setUint32(16, crc, true);
      cv.setUint32(20, dataBytes.length, true);
      cv.setUint32(24, dataBytes.length, true);
      cv.setUint16(28, nameBytes.length, true);
      cv.setUint32(42, offset, true);
      ch.set(nameBytes, 46);
      centralParts.push(ch);
      offset += lh.length + dataBytes.length;
    }
    const centralSize = centralParts.reduce((s, a) => s + a.length, 0);
    const eocd = new Uint8Array(22);
    const ev = new DataView(eocd.buffer);
    ev.setUint32(0, 0x06054b50, true);
    ev.setUint16(8, files.length, true);
    ev.setUint16(10, files.length, true);
    ev.setUint32(12, centralSize, true);
    ev.setUint32(16, offset, true);
    return new Blob([...localParts, ...centralParts, eocd], {
      type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    });
  }

  function xmlParagraph(text, bold, sizeHalfPt) {
    const sz = sizeHalfPt ? `<w:sz w:val="${sizeHalfPt}"/>` : "";
    const b = bold ? "<w:b/>" : "";
    const rPr = (sz || b) ? `<w:rPr>${b}${sz}</w:rPr>` : "";
    return `<w:p><w:r>${rPr}<w:t xml:space="preserve">${esc(text)}</w:t></w:r></w:p>`;
  }

  function generateDocxBlob(summary, results) {
    const bodyParts = [
      xmlParagraph("Jurnal Refleksi Komunikasi Chat", true, 32),
      xmlParagraph(`Sumber: ${summary.filename} | Periode: ${summary.period}`, false, 22),
      xmlParagraph(`Peserta: ${(summary.participants || []).join(", ")} | Total Pesan: ${summary.total_messages}${summary.total_filtered ? ` | Disaring: ${summary.total_filtered} pesan copy-paste/pihak ke-3` : ""}`, false, 22),
      xmlParagraph("Catatan: Ringkasan ini bersifat cermin refleksi berbasis teks, bukan diagnosis klinis.", false, 20),
      xmlParagraph("", false, 20)
    ];
    for (const r of results) {
      bodyParts.push(xmlParagraph(`${r.name} (${r.headline_metric || ""})`, true, 26));
      bodyParts.push(xmlParagraph(r.insight, false, 22));
      bodyParts.push(xmlParagraph(`Bahan Refleksi: ${r.recommendation}`, false, 22));
      bodyParts.push(xmlParagraph(`Sumber Ilmiah: ${r.citation} (DOI: ${r.doi})`, false, 20));
      bodyParts.push(xmlParagraph("", false, 20));
    }
    const contentTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>`;
    const rels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>`;
    const docXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>${bodyParts.join("")}<w:sectPr/></w:body>
</w:document>`;
    return buildZip([
      { name: "[Content_Types].xml", content: contentTypes },
      { name: "_rels/.rels", content: rels },
      { name: "word/document.xml", content: docXml }
    ]);
  }

  function drawRoundedRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function generateShareCardPngBlob(socialSummary, theme) {
    return new Promise((resolve) => {
      const isDark = theme === "wrapped";
      const pal = isDark
        ? { outer: "#141210", card: "#1C1917", border: "rgba(255,255,255,0.12)", accent: "#F59E0B", ink: "#FAF9F6", ink2: "#D6D3D1", tile: "#262320", divider: "rgba(255,255,255,0.12)" }
        : { outer: "#FAF9F6", card: "#FFFFFF", border: "rgba(28,25,23,0.1)", accent: "#B45309", ink: "#1C1917", ink2: "#57534E", tile: "#FAF9F6", divider: "rgba(28,25,23,0.08)" };

      const canvas = document.createElement("canvas");
      canvas.width = 1080;
      canvas.height = 1350;
      const ctx = canvas.getContext("2d");
      if (!ctx) { resolve(null); return; }

      ctx.fillStyle = pal.outer;
      ctx.fillRect(0, 0, 1080, 1350);

      // Rounded editorial card frame + warm top accent strip
      drawRoundedRect(ctx, 48, 48, 984, 1254, 32);
      ctx.fillStyle = pal.card;
      ctx.fill();
      ctx.strokeStyle = pal.border;
      ctx.lineWidth = 3;
      ctx.stroke();

      ctx.fillStyle = pal.accent;
      drawRoundedRect(ctx, 96, 104, 84, 8, 4);
      ctx.fill();

      // Eyebrow
      ctx.fillStyle = pal.accent;
      ctx.font = "700 22px system-ui, -apple-system, sans-serif";
      ctx.fillText("CHAT WRAPPED · EDISI BERDUA", 96, 156);

      // Archetype title in warm editorial serif
      ctx.fillStyle = pal.ink;
      ctx.font = "700 62px Georgia, 'Times New Roman', serif";
      const words = String(socialSummary.archetype || "").split(" ");
      let line = "";
      let y = 242;
      for (const w of words) {
        const test = line ? `${line} ${w}` : w;
        if (ctx.measureText(test).width > 880 && line) {
          ctx.fillText(line, 96, y);
          line = w;
          y += 76;
        } else {
          line = test;
        }
      }
      if (line) { ctx.fillText(line, 96, y); y += 54; }

      // Subtitle
      ctx.fillStyle = pal.ink2;
      ctx.font = "400 30px system-ui, -apple-system, sans-serif";
      const subWords = String(socialSummary.subtitle || "").split(" ");
      line = "";
      y += 16;
      const maxSubY = 590;
      for (const w of subWords) {
        const test = line ? `${line} ${w}` : w;
        if (ctx.measureText(test).width > 880 && line) {
          if (y + 44 > maxSubY) {
            line = `${line.slice(0, Math.max(0, line.length - 3))}...`;
            break;
          }
          ctx.fillText(line, 96, y);
          line = w;
          y += 44;
        } else {
          line = test;
        }
      }
      if (line && y <= maxSubY + 44) { ctx.fillText(line, 96, y, 888); y += 72; }
      y = Math.min(Math.max(y, 440), 630);

      // Highlight boxes (2x2 rounded cards)
      const items = socialSummary.highlights || [];
      items.slice(0, 4).forEach((item, idx) => {
        const col = idx % 2;
        const row = Math.floor(idx / 2);
        const bx = 96 + col * 452;
        const by = y + row * 220;
        drawRoundedRect(ctx, bx, by, 424, 192, 20);
        ctx.fillStyle = pal.tile;
        ctx.fill();
        ctx.strokeStyle = pal.border;
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.fillStyle = pal.ink2;
        ctx.font = "600 24px system-ui, -apple-system, sans-serif";
        ctx.fillText(String(item.label || "").slice(0, 26), bx + 28, by + 58, 368);

        ctx.fillStyle = pal.accent;
        ctx.font = "800 54px system-ui, -apple-system, sans-serif";
        ctx.fillText(String(item.value || "—"), bx + 28, by + 134, 368);
      });

      if (socialSummary.funFact) {
        ctx.fillStyle = pal.ink2;
        ctx.font = "500 23px system-ui, -apple-system, sans-serif";
        ctx.fillText(String(socialSummary.funFact), 96, 1112, 888);
      }

      // Privacy-safe footer
      ctx.strokeStyle = pal.divider;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(96, 1154);
      ctx.lineTo(984, 1154);
      ctx.stroke();

      ctx.fillStyle = pal.ink2;
      ctx.font = "600 24px system-ui, -apple-system, sans-serif";
      ctx.fillText(`Periode: ${socialSummary.period}  ·  ${socialSummary.totalMessages} pesan dianalisis`, 96, 1206, 888);
      ctx.fillStyle = pal.ink2;
      ctx.font = "400 22px system-ui, -apple-system, sans-serif";
      ctx.fillText("100% lokal tanpa nama & isi chat · jab1e.github.io/chat-analyzer", 96, 1248);

      canvas.toBlob((blob) => resolve(blob), "image/png");
    });
  }

  global.ChatExporters = {
    generateStandaloneHtml,
    generateDocxBlob,
    generateShareCardPngBlob,
    buildEmotionSvg,
    buildLsmBars,
    buildBalanceMeter,
    buildResponsivenessMeter,
    bindChartTooltips
  };
})(window);
