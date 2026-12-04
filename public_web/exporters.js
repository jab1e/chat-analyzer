/* 100% Client-Side Standalone HTML & OOXML (.docx) Exporters (Zero External Dependencies) */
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
    const w = 680, h = 200, pl = 40, pr = 20, pt = 20, pb = 32;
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
      if (monthly.length <= 12 || idx % Math.max(1, Math.floor(monthly.length / 8)) === 0 || idx === monthly.length - 1) {
        xLabels.push(`<text x="${x.toFixed(1)}" y="${h - 8}" text-anchor="middle" font-size="10" fill="#64748b">${esc(m.month)}</text>`);
      }
    });
    return `<div class="chart-card"><h3>Tren Afek Positif vs Negatif per Bulan</h3>
      <svg viewBox="0 0 ${w} ${h}" class="chart-svg">
        <line x1="${pl}" y1="${pt}" x2="${pl}" y2="${pt + ph}" stroke="#cbd5e1" />
        <line x1="${pl}" y1="${pt + ph}" x2="${w - pr}" y2="${pt + ph}" stroke="#cbd5e1" />
        <polyline fill="none" stroke="#10b981" stroke-width="2.5" points="${posPts.join(" ")}" />
        <polyline fill="none" stroke="#ef4444" stroke-width="2.5" points="${negPts.join(" ")}" />
        ${xLabels.join("")}
      </svg></div>`;
  }

  function buildLsmBars(lsmResult) {
    if (!lsmResult || !lsmResult.findings || !lsmResult.findings.available) return "";
    const cats = lsmResult.findings.category_scores || {};
    const rows = Object.entries(cats).map(([k, v]) => {
      const pct = Math.max(0, Math.min(100, Number(v) * 100));
      return `<div class="bar-row"><span>${esc(k.replace(/_/g, " "))}</span><div class="bar-track"><div class="bar-fill" style="width:${pct.toFixed(1)}%"></div></div><strong>${Number(v).toFixed(3)}</strong></div>`;
    });
    return `<div class="chart-card"><h3>Sinkronisasi Gaya Bahasa (LSM)</h3><div class="bar-list">${rows.join("")}</div></div>`;
  }

  function generateStandaloneHtml(summary, results) {
    const byKey = Object.fromEntries(results.map((r) => [r.key, r]));
    const emotionSvg = buildEmotionSvg(byKey.emotion_timeline);
    const lsmBars = buildLsmBars(byKey.linguistic_style_matching);

    const cards = results.map((r) => {
      const evHtml = (r.sample_evidence && r.sample_evidence.length)
        ? `<details class="details-box"><summary>Lihat Bukti Kutipan Pesan (${r.sample_evidence.length})</summary>${r.sample_evidence.map((e) => `<div class="quote-item"><strong>${esc(e.sender)}</strong> · ${esc(e.timestamp)}<div class="quote-text">"${esc(e.snippet)}"</div></div>`).join("")}</details>`
        : "";
      return `<article class="var-card">
        <h2>${esc(r.name)}</h2>
        <p class="var-desc">${esc(r.description)}</p>
        <div class="insight-box">${esc(r.insight)}</div>
        <div class="rec-box"><strong>Saran Refleksi:</strong> ${esc(r.recommendation)}</div>
        <div class="cite-box"><strong>Sumber Ilmiah:</strong> ${esc(r.citation)} · DOI: <a href="https://doi.org/${esc(r.doi)}" target="_blank" rel="noopener">${esc(r.doi)}</a></div>
        ${evHtml}
      </article>`;
    }).join("");

    const bib = results.map((r) => `<li>${esc(r.citation)} (DOI: ${esc(r.doi)})</li>`).join("");

    return `<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Laporan Analisis Chat — ${esc(summary.filename)}</title>
<style>
  body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:#f8fafc; color:#0f172a; line-height:1.6; }
  .wrap { max-width:960px; margin:0 auto; padding:26px 18px 56px; }
  .hero { background:linear-gradient(135deg,#312e81,#4f46e5); color:#fff; border-radius:16px; padding:24px; margin-bottom:18px; }
  .hero h1 { margin:0 0 6px; font-size:1.5rem; }
  .meta { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:10px; margin-top:12px; }
  .meta div { background:rgba(255,255,255,0.14); padding:9px 12px; border-radius:10px; font-size:0.86rem; }
  .disclaimer { background:#fffbeb; border:1px solid #fde68a; color:#92400e; padding:12px 16px; border-radius:10px; font-size:0.88rem; margin-bottom:16px; }
  .charts { display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:14px; margin-bottom:18px; }
  .chart-card, .var-card, .bib-card { background:#fff; border:1px solid #e2e8f0; border-radius:14px; padding:18px; margin-bottom:14px; }
  .chart-svg { width:100%; height:auto; }
  .bar-list { display:flex; flex-direction:column; gap:8px; }
  .bar-row { display:grid; grid-template-columns:140px 1fr 48px; align-items:center; gap:8px; font-size:0.84rem; }
  .bar-track { background:#e2e8f0; height:10px; border-radius:999px; overflow:hidden; }
  .bar-fill { background:#4f46e5; height:100%; }
  .var-desc { color:#475569; font-size:0.9rem; margin:4px 0 10px; }
  .insight-box { background:#eef2ff; border-left:4px solid #4f46e5; padding:10px 12px; border-radius:8px; margin-bottom:10px; }
  .rec-box { font-size:0.9rem; margin-bottom:8px; }
  .cite-box { font-size:0.82rem; color:#475569; }
  .details-box { margin-top:10px; border:1px solid #e2e8f0; border-radius:10px; padding:8px 12px; background:#fafafa; }
  .quote-item { padding:6px 0; border-bottom:1px solid #e2e8f0; font-size:0.85rem; }
  .quote-text { font-style:italic; color:#334155; }
</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <h1>Laporan Analisis Pola Komunikasi Chat</h1>
    <div>Berbasis Riset Komunikasi Diadik · Diproses 100% Lokal di Browser</div>
    <div class="meta">
      <div><strong>Sumber:</strong><br>${esc(summary.filename)}</div>
      <div><strong>Periode:</strong><br>${esc(summary.period)}</div>
      <div><strong>Peserta & Pesan:</strong><br>${esc((summary.participants || []).join(", "))} (${esc(summary.total_messages)} pesan)</div>
      <div><strong>Variabel:</strong><br>${results.length} variabel</div>
    </div>
  </header>
  <div class="disclaimer"><strong>Catatan Refleksi:</strong> Hasil ini bersifat deskriptif/heuristik untuk membantu refleksi pola konflik dan keakraban, bukan diagnosis klinis.</div>
  <section class="charts">${emotionSvg}${lsmBars}</section>
  <main>${cards}</main>
  <section class="bib-card"><h2>Daftar Pustaka Ilmiah</h2><ol>${bib}</ol></section>
</div>
</body>
</html>`;
  }

  // Minimal zero-dependency CRC32 + Stored ZIP builder for valid .docx generation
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
      lv.setUint16(8, 0, true); // store (uncompressed)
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
      xmlParagraph("Laporan Analisis Pola Komunikasi Chat", true, 32),
      xmlParagraph(`Sumber: ${summary.filename} | Periode: ${summary.period}`, false, 22),
      xmlParagraph(`Peserta: ${(summary.participants || []).join(", ")} | Total Pesan: ${summary.total_messages}`, false, 22),
      xmlParagraph("Catatan: Hasil bersifat deskriptif/heuristik untuk refleksi hubungan, bukan diagnosis klinis.", false, 20),
      xmlParagraph("", false, 20)
    ];

    for (const r of results) {
      bodyParts.push(xmlParagraph(r.name, true, 26));
      bodyParts.push(xmlParagraph(r.description, false, 20));
      bodyParts.push(xmlParagraph(`Temuan: ${r.insight}`, true, 22));
      bodyParts.push(xmlParagraph(`Saran Refleksi: ${r.recommendation}`, false, 22));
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
    generateDocxBlob
  };
})(window);
