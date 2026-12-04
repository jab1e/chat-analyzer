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

  function buildEmotionSvg(timelineResult) {
    if (!timelineResult || !timelineResult.findings || !Array.isArray(timelineResult.findings.monthly_data)) return "";
    const monthly = timelineResult.findings.monthly_data;
    if (monthly.length < 2) return "";
    const w = 640, h = 190, pl = 38, pr = 18, pt = 18, pb = 30;
    const pw = w - pl - pr, ph = h - pt - pb;
    let maxV = 0.05;
    for (const m of monthly) maxV = Math.max(maxV, m.positive_rate || 0, m.negative_rate || 0);
    const posPts = [], negPts = [], xLabels = [];
    monthly.forEach((m, idx) => {
      const x = pl + (idx / Math.max(monthly.length - 1, 1)) * pw;
      const yp = pt + ph - ((m.positive_rate || 0) / maxV) * ph;
      const yn = pt + ph - ((m.negative_rate || 0) / maxV) * ph;
      posPts.push(`${x.toFixed(1)},${yp.toFixed(1)}`);
      negPts.push(`${x.toFixed(1)},${yn.toFixed(1)}`);
      if (monthly.length <= 12 || idx % Math.max(1, Math.floor(monthly.length / 7)) === 0 || idx === monthly.length - 1) {
        xLabels.push(`<text x="${x.toFixed(1)}" y="${h - 8}" text-anchor="middle" font-size="10" fill="#78716C">${esc(m.month)}</text>`);
      }
    });
    return `<div class="chart-card"><h3>Tren Suasana Hangat vs Tegang</h3>
      <svg viewBox="0 0 ${w} ${h}" class="chart-svg">
        <line x1="${pl}" y1="${pt}" x2="${pl}" y2="${pt + ph}" stroke="#E7E5E4" />
        <line x1="${pl}" y1="${pt + ph}" x2="${w - pr}" y2="${pt + ph}" stroke="#E7E5E4" />
        <polyline fill="none" stroke="#15803D" stroke-width="2.5" stroke-linecap="round" points="${posPts.join(" ")}" />
        <polyline fill="none" stroke="#B45309" stroke-width="2.5" stroke-linecap="round" points="${negPts.join(" ")}" />
        ${xLabels.join("")}
      </svg>
      <div class="legend"><span><i class="dot" style="background:#15803D"></i>Nada Hangat</span><span><i class="dot" style="background:#B45309"></i>Nada Tegang</span></div>
    </div>`;
  }

  function buildLsmBars(lsmResult) {
    if (!lsmResult || !lsmResult.findings || !lsmResult.findings.available) return "";
    const cats = lsmResult.findings.category_scores || {};
    const labels = {
      personal_pronouns: "Kata Ganti Orang",
      impersonal_pronouns: "Kata Tunjuk",
      prepositions: "Kata Depan",
      conjunctions: "Kata Penghubung",
      negations: "Kata Negasi",
      quantifiers_adverbs: "Penekanan & Keterangan"
    };
    const rows = Object.entries(cats).map(([k, v]) => {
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
          <p class="cite-p">${esc(r.citation)} · DOI: <a href="https://doi.org/${esc(r.doi)}" target="_blank" rel="noopener">${esc(r.doi)}</a></p>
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
  :root { --paper:#FAF9F6; --card:#FFFFFF; --ink:#1C1917; --ink2:#57534E; --muted:#78716C; --line:rgba(28,25,23,0.09); --accent:#B45309; --accent-bg:#FEF3C7; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--paper); color:var(--ink); line-height:1.68; font-size:16px; }
  .wrap { max-width:720px; margin:0 auto; padding:32px 20px 64px; }
  .hero { padding-bottom:24px; border-bottom:1px solid var(--line); margin-bottom:24px; }
  .eyebrow { font-size:0.82rem; text-transform:uppercase; letter-spacing:0.06em; color:var(--accent); font-weight:700; margin-bottom:6px; }
  .hero h1 { margin:0 0 8px; font-size:1.75rem; line-height:1.25; letter-spacing:-0.02em; }
  .meta { display:flex; flex-wrap:wrap; gap:16px; margin-top:14px; font-size:0.9rem; color:var(--ink2); }
  .disclaimer { background:#F5F5F4; border-left:3px solid var(--accent); padding:14px 16px; border-radius:8px; font-size:0.9rem; color:var(--ink2); margin-bottom:24px; }
  .chart-card, .var-card, .bib-card { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:24px; margin-bottom:20px; }
  .chart-card h3 { margin:0 0 12px; font-size:1.05rem; }
  .chart-svg { width:100%; height:auto; }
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
</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <div class="eyebrow">Jurnal Refleksi Komunikasi</div>
    <h1>Pola Konflik &amp; Keakraban Percakapan</h1>
    <div class="meta">
      <span><strong>Sumber:</strong> ${esc(summary.filename)}</span>
      <span><strong>Periode:</strong> ${esc(summary.period)}</span>
      <span><strong>Peserta:</strong> ${esc((summary.participants || []).join(", "))} (${esc(summary.total_messages)} pesan)</span>
      ${summary.total_filtered ? `<span><strong>Disaring:</strong> ${esc(summary.total_filtered)} pesan pihak ke-3 / copy-paste</span>` : ""}
    </div>
  </header>
  <div class="disclaimer"><strong>Catatan:</strong> Ringkasan ini bersifat cermin refleksi berbasis pola teks, bukan diagnosis psikologis. Teks chat tidak memuat nada suara atau ekspresi wajah.</div>
  ${emotionSvg}
  ${lsmBars}
  <main>${cards}</main>
  <section class="bib-card"><h2>Daftar Pustaka Ilmiah</h2><ol>${bib}</ol></section>
</div>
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

  global.ChatExporters = {
    generateStandaloneHtml,
    generateDocxBlob,
    buildEmotionSvg,
    buildLsmBars
  };
})(window);
