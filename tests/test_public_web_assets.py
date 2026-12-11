"""Tests for zero-dependency public GitHub Pages web assets."""

from pathlib import Path
import shutil
import subprocess


PUBLIC_DIR = Path("public_web")


def test_public_web_assets_exist_and_zero_cdn():
    index_html = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
    analyzer_js = (PUBLIC_DIR / "analyzer.js").read_text(encoding="utf-8")
    exporters_js = (PUBLIC_DIR / "exporters.js").read_text(encoding="utf-8")

    assert "<!DOCTYPE html>" in index_html
    assert "./analyzer.js" in index_html
    assert "./exporters.js" in index_html
    assert '<script src="http' not in index_html
    assert '<link href="http' not in index_html

    assert "conflict_repair_ratio" in analyzer_js
    assert "linguistic_style_matching" in analyzer_js
    assert "responsiveness_closeness" in analyzer_js
    assert "inspectParticipants" in analyzer_js
    assert "dropBackdatedBlocks" in analyzer_js
    assert "escHtml" in index_html
    assert "catmullRomToBezierPath" in exporters_js
    assert "buildBalanceMeter" in exporters_js
    assert "bindChartTooltips" in exporters_js
    assert "buildSocialSummary" in analyzer_js
    assert "EXTERNAL_STRESSOR_RE" in analyzer_js
    assert "generateShareCardPngBlob" in exporters_js
    assert "shareCardPreview" in index_html
    assert "Sedang membaca chat" in index_html
    assert "generateStandaloneHtml" in exporters_js
    assert "generateDocxBlob" in exporters_js


def test_public_web_external_stressor_curhat_excluded_from_conflict():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '01/04/25 09.00 - A: Aku capek banget sama kerjaan dan bos di kantor hari ini',
      '01/04/25 09.02 - B: Semangat ya, istirahat dulu',
      '01/04/25 09.05 - A: Makasih sayang, senang banget didengerin'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, false);
    const res = analyzeSelected(parsed, ['conflict_repair_ratio'])[0];
    if (res.findings.negative_messages !== 0 || res.findings.external_stress_messages !== 1) {
      throw new Error('Unexpected counts: ' + JSON.stringify(res.findings));
    }
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_conflict_marker_ratio_is_undefined_without_negative_hits():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const cases = [
      ['05/04/25 19.00 - A: Senang sekali, terima kasih ya\\n05/04/25 19.01 - B: Aku ikut senang dan makasih', 2],
      ['05/04/25 19.00 - A: Pesan biasa tentang jadwal\\n05/04/25 19.01 - B: Oke, sampai nanti', 0]
    ];
    for (const [chat, expectedPositive] of cases) {
      const parsed = parseWhatsAppText(chat, false);
      const result = analyzeSelected(parsed, ['conflict_repair_ratio'])[0];
      if (result.findings.negative_messages !== 0) throw new Error('Expected no negative markers');
      if (result.findings.positive_negative_ratio !== null) throw new Error('Expected undefined ratio');
      if (result.findings.positive_messages !== expectedPositive) throw new Error('Unexpected positive marker count');
      if (/nyaman|stabil|gottman|5:1/i.test(result.insight + result.status)) throw new Error('Unsupported relationship inference remained');
    }
    const empty = analyzeSelected({ messages: [], participants: [], filterStats: {} }, ['conflict_repair_ratio'])[0];
    if (empty.findings.positive_negative_ratio !== null) throw new Error('Empty input ratio should be undefined');
    if (!empty.low_sample_warning) throw new Error('Empty text warning missing');
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_new_social_research_variables():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '05/04/25 19.00 - A: Kenapa sih kamu diem?',
      '05/04/25 19.01 - A: Aku kecewa nih',
      '05/04/25 19.02 - B: ok',
      '05/04/25 21.00 - A: Aku lulus sidang alhamdulillah!',
      '05/04/25 21.01 - B: Selamat ya keren banget ikut senang!',
      '05/04/25 21.02 - A: wkwkwk makasih ya',
      '05/04/25 21.03 - B: hahaha sama-sama sayang'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, false);
    const res = analyzeSelected(parsed, ['demand_withdraw_dry_text', 'responsiveness_closeness', 'shared_humor_affection']);
    const byKey = Object.fromEntries(res.map(r => [r.key, r.findings]));
    if (byKey.demand_withdraw_dry_text.demand_withdraw_episodes !== 1) throw new Error('DW mismatch');
    if (byKey.responsiveness_closeness.capitalization_celebrated !== 1) throw new Error('Cap mismatch');
    if (byKey.shared_humor_affection.reciprocal_laughter_count !== 1) throw new Error('Humor mismatch');
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_date_range_filtering():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { inspectParticipants, parseWhatsAppText } = window.ChatAnalyzerWeb;
    const chat = [
      '01/03/25 09.00 - Budi: Awal Maret',
      '15/03/25 10.00 - Ani: Pertengahan Maret',
      '16/03/25 10.05 - Budi: Masih Maret',
      '01/04/25 11.00 - Ani: Awal April'
    ].join('\\n');
    const info = inspectParticipants(chat);
    if (info.minDate !== '2025-03-01' || info.maxDate !== '2025-04-01') {
      throw new Error('Unexpected min/maxDate: ' + JSON.stringify(info));
    }
    const parsed = parseWhatsAppText(chat, false, { startDate: '2025-03-10', endDate: '2025-03-20' });
    if (parsed.messages.length !== 2 || parsed.filterStats.filteredByDateCount !== 2) {
      throw new Error('Unexpected date filter result: ' + JSON.stringify({ len: parsed.messages.length, stats: parsed.filterStats }));
    }
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_anonymize_redacts_evidence():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '01/04/25 09.00 - Budi: Aku marah dan kesal sama Budi hubungi 081234567890 aja',
      '01/04/25 09.01 - Ani: Aku kecewa dan marah banget nih',
      '01/04/25 09.02 - Ani: Maaf ya Budi aku salah'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, true);
    const res = analyzeSelected(parsed, ['conflict_repair_ratio'])[0];
    const snip = res.sample_evidence[0].snippet;
    if (snip.includes('Budi') || snip.includes('081234567890')) {
      throw new Error('PII leaked into anonymized snippet: ' + snip);
    }
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_parser_edge_cases():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '01/04/25 09.00.45 - Budi: Halo pagi',
      '01/04/25 09.01.00 - Pesan dan panggilan terenkripsi secara end-to-end.',
      '01/04/25 09.05.00 - Budi: Lanjut ya',
      '01/04/25 09.06.00 - Ani: Pesan ini telah dihapus',
      '01/04/25 09.10.00 - Ani: Pagi juga!'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, false);
    if (parsed.messages.length !== 4) throw new Error('Expected 4 messages, got ' + parsed.messages.length);
    if (parsed.messages[0].timestamp.getSeconds() !== 45) throw new Error('Seconds discarded');
    if (parsed.messages[0].content !== 'Halo pagi') throw new Error('System line leaked into content: ' + parsed.messages[0].content);
    if (!parsed.messages[2].isMedia) throw new Error('Deleted message not marked isMedia');
    const dt = analyzeSelected(parsed, ['double_text'])[0];
    if (dt.findings.total_burst_sequences !== 2) throw new Error('Expected 2 burst sequences, got ' + JSON.stringify(dt.findings));
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_validation_and_moment_evidence():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '05/04/25 21.00 - Budi: Kamu masih sayang aku kan? Hubungi Budi 081234567890',
      '05/04/25 21.02 - Ani: Sayang dong, sini peluk',
      '05/04/25 21.05 - Budi: wkwkwk makasih ya',
      '05/04/25 21.06 - Ani: hahaha sama-sama',
      '05/04/25 21.10 - Budi: Lagi ngapain?',
      '05/04/25 21.16 - Budi: Kok diem?',
      '05/04/25 21.20 - Ani: ok'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, true);
    const res = analyzeSelected(parsed, ['validation_seeking', 'shared_humor_affection', 'double_text', 'demand_withdraw_dry_text']);
    const byKey = Object.fromEntries(res.map(r => [r.key, r]));
    const valEv = byKey.validation_seeking.sample_evidence;
    if (!valEv || valEv.length !== 1) throw new Error('Expected 1 validation evidence');
    if (!valEv[0].timestamp.includes('05 Apr 2025, 21.00')) throw new Error('Unexpected local timestamp: ' + valEv[0].timestamp);
    if (valEv[0].snippet.includes('Budi') || valEv[0].snippet.includes('081234567890')) throw new Error('PII leaked in validation evidence: ' + valEv[0].snippet);
    if (!byKey.shared_humor_affection.sample_evidence.length) throw new Error('Missing humor evidence');
    if (!byKey.double_text.sample_evidence.length) throw new Error('Missing double_text evidence');
    if (!byKey.demand_withdraw_dry_text.sample_evidence.length) throw new Error('Missing demand_withdraw evidence');
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_question_without_question_mark():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '05/04/25 19.00 - Budi: udah makan blm',
      '05/04/25 19.01 - Ani: belum',
      '05/04/25 19.02 - Budi: kamu lagi dimana',
      '05/04/25 19.03 - Ani: lagi di rumah aja, apa adanya kok',
      '05/04/25 19.04 - Budi: jadi pergi ga',
      '05/04/25 19.05 - Ani: nggak',
      '05/04/25 19.06 - Budi: kamu masih sayang kan',
      '05/04/25 19.07 - Ani: aku nggak tau kenapa dia gitu',
      '05/04/25 19.08 - Budi: sayang km tau carefoor ga'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, false);
    const flags = parsed.messages.map(m => m.isQuestion);
    // Expected: [true, false, true, false, true, false, true, false, true]
    const expected = [true, false, true, false, true, false, true, false, true];
    if (JSON.stringify(flags) !== JSON.stringify(expected)) {
      throw new Error('Unexpected isQuestion flags: ' + JSON.stringify(flags));
    }
    const res = analyzeSelected(parsed, ['validation_seeking'])[0];
    if (res.findings.total_validation_messages !== 1) {
      throw new Error('Expected 1 validation message without ?, got ' + res.findings.total_validation_messages);
    }
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_social_slang_lexicon():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '05/04/25 19.00 - Budi: Beb, maafin ya tadi aku ngeselin, jgn ngambek lagi ya',
      '05/04/25 19.01 - Ani: yaudah',
      '05/04/25 19.02 - Budi: Ati2 di jalan, nanti kabarin ya kalau udah sampai ayang',
      '05/04/25 19.05 - Ani: Makasi bgt sayang',
      '05/04/25 19.06 - Ani: Aku lagi bete dan kesel dikit aja kok'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, false);
    const res = analyzeSelected(parsed, ['conflict_repair_ratio', 'demand_withdraw_dry_text', 'shared_humor_affection']);
    const byKey = Object.fromEntries(res.map(r => [r.key, r.findings]));
    if (byKey.demand_withdraw_dry_text.total_dry_texts < 1) throw new Error('yaudah not detected as dry text');
    if (byKey.shared_humor_affection.affection_messages < 3) throw new Error('slang affection not detected: ' + byKey.shared_humor_affection.affection_messages);
    if (byKey.conflict_repair_ratio.negative_messages < 2) throw new Error('ngeselin/bete not detected: ' + byKey.conflict_repair_ratio.negative_messages);
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_emotional_situation_and_calibration():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '05/04/25 19.00 - Budi: wkkw lucu bgt syg 😭',
      '05/04/25 19.01 - Ani: awokawok lov u bub',
      '05/04/25 19.02 - Budi: bt besok makan apa ya',
      '05/04/25 19.03 - Ani: Perut sakit banget abis makan pedes',
      '05/04/25 19.04 - Budi: ini bukan gasi yg km cari https://example.com',
      '05/04/25 19.05 - Ani: kamu nya to sayangku cintaku',
      '05/04/25 19.06 - Budi: km percaya ga be pas aku kls 11 pernah kerja',
      '05/04/25 19.06 - Budi: sayang aku dh di jogja',
      '05/04/25 19.06 - Budi: sayang aku dh sempro',
      '05/04/25 19.07 - Ani: Aku marah dan kesal sama kamu sekarang https://bad.example.com',
      '05/04/25 19.08 - Ani: Serius aku kecewa banget sama kamu',
      '05/04/25 19.15 - Ani: Kok belum dibales sih?'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, false);
    if (!parsed.messages[4].isQuestion) throw new Error('gasi question not detected');
    const res = analyzeSelected(parsed, ['conflict_repair_ratio', 'validation_seeking', 'shared_humor_affection', 'double_text']);
    const byKey = Object.fromEntries(res.map(r => [r.key, r.findings]));
    if (byKey.conflict_repair_ratio.negative_messages !== 2) throw new Error('Expected 2 relational negative msgs, got ' + byKey.conflict_repair_ratio.negative_messages);
    if (byKey.conflict_repair_ratio.external_stress_messages !== 1) throw new Error('Expected 1 physical/external stress msg');
    if (byKey.conflict_repair_ratio.top_tense_words.includes('https')) throw new Error('https leaked into top_tense_words');
    if (byKey.validation_seeking.total_validation_messages !== 0) throw new Error('False positive in validation_seeking: ' + byKey.validation_seeking.total_validation_messages);
    if (byKey.shared_humor_affection.reciprocal_laughter_count !== 1) throw new Error('wkkw/awokawok not detected');
    if (byKey.double_text.total_wait_followup !== 1) throw new Error('Expected 1 wait_followup (>=5m), got ' + byKey.double_text.total_wait_followup);
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_exporters_runtime():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    eval(fs.readFileSync('public_web/exporters.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const { generateStandaloneHtml, buildEmotionSvg, generateDocxBlob } = window.ChatExporters;
    const chat = [
      '05/03/25 19.00 - Budi: Halo sayang aku senang banget hari ini ❤️',
      '05/03/25 19.05 - Ani: Aku juga senang! wkwkwk',
      '06/04/25 20.00 - Budi: Aku lulus sidang alhamdulillah!',
      '06/04/25 20.02 - Ani: Selamat ya keren banget ikut senang!'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, false);
    const results = analyzeSelected(parsed, ['emotion_timeline', 'responsiveness_closeness', 'shared_humor_affection']);
    const emoRes = results.find(r => r.key === 'emotion_timeline');
    const svg = buildEmotionSvg(emoRes);
    if (!svg.includes('<svg') || !svg.includes('</svg>')) {
      throw new Error('buildEmotionSvg did not return valid SVG');
    }
    const summary = {
      filename: 'chat.txt',
      period: '05 Mar 2025 - 06 Apr 2025',
      participants: parsed.participants,
      total_messages: parsed.messages.length,
      total_filtered: 0
    };
    const html = generateStandaloneHtml(summary, results);
    if (!html.includes('<!DOCTYPE html>') || !html.includes('Jurnal Refleksi Chat')) {
      throw new Error('generateStandaloneHtml missing expected HTML structure');
    }
    if (!html.includes('noopener noreferrer')) {
      throw new Error('generateStandaloneHtml missing rel=noopener noreferrer on DOI links');
    }
    const blob = generateDocxBlob(summary, results);
    blob.arrayBuffer().then(buf => {
      const header = Buffer.from(buf).slice(0, 2).toString('ascii');
      if (header !== 'PK') {
        throw new Error('generateDocxBlob did not produce PK zip header: ' + header);
      }
    }).catch(err => {
      console.error(err);
      process.exit(1);
    });
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_empirical_false_positive_regressions():
    node = shutil.which("node")
    if not node:
        return
    script = """
    const fs = require('fs');
    global.window = {};
    eval(fs.readFileSync('public_web/analyzer.js', 'utf8'));
    const { parseWhatsAppText, analyzeSelected } = window.ChatAnalyzerWeb;
    const chat = [
      '05/04/25 19.00 - Budi: g percaya aku',
      '05/04/25 19.01 - Ani: bawa cinta mau ya',
      '05/04/25 19.02 - Budi: kalo naspad e jatoh sayang ga?',
      '05/04/25 19.03 - Ani: km gpo kn sayang aku tinggal',
      '05/04/25 19.04 - Budi: sampe akhirnya aku nangis',
      '05/04/25 19.05 - Ani: liat deh https://vt.tiktok.com/ZSBz12345/ sama https://www.instagram.com/reel/ABCbzXYZ/',
      '05/04/25 19.06 - Budi: link lagi https://vt.tiktok.com/ZSBz99999/ dan https://www.instagram.com/reel/DEFbz111/'
    ].join('\\n');
    const parsed = parseWhatsAppText(chat, false);
    const res = analyzeSelected(parsed, ['validation_seeking', 'responsiveness_closeness', 'repetition_patterns']);
    const byKey = Object.fromEntries(res.map(r => [r.key, r.findings]));
    if (byKey.validation_seeking.total_validation_messages !== 0) {
      throw new Error('Expected 0 validation_seeking false positives, got ' + JSON.stringify(byKey.validation_seeking));
    }
    if (byKey.responsiveness_closeness.capitalization_bids !== 0) {
      throw new Error('Expected 0 capitalization_bids for sampe akhirnya aku nangis, got ' + byKey.responsiveness_closeness.capitalization_bids);
    }
    const budiVals = Object.values(byKey.repetition_patterns.Budi || {});
    const aniVals = Object.values(byKey.repetition_patterns.Ani || {});
    if (budiVals.some(v => v !== 0) || aniVals.some(v => v !== 0)) {
      throw new Error('Expected 0 repetition hits from URLs, got ' + JSON.stringify(byKey.repetition_patterns));
    }
    """
    res = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


def test_public_web_js_syntax_if_node_available():
    node = shutil.which("node")
    if not node:
        return
    for js_file in ("analyzer.js", "exporters.js"):
        res = subprocess.run([node, "--check", str(PUBLIC_DIR / js_file)], capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
