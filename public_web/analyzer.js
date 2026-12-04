/* 100% Client-Side WhatsApp Chat Parser & Scientific Analyzer (Zero External Dependencies) */
(function (global) {
  "use strict";

  const VARIABLE_CATALOG = [
    {
      key: "conflict_repair_ratio",
      name: "Keseimbangan Hangat vs Tegang & Perbaikan Konflik",
      category: "Konflik & Perbaikan",
      description: "Melihat seberapa sering momen hangat muncul dibanding momen tegang, serta bagaimana kalian berdua berbaikan setelah berselisih.",
      citation: "Gottman & Levenson (2004/1999); Meunier & Bumberry (2017); Gottman & Tabares (2017)",
      doi: "10.1111/j.1545-5300.1999.00143.x",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "linguistic_style_matching",
      name: "Keselarasan Gaya Bahasa (Sinkronisasi)",
      category: "Keakraban & Sinkronisasi",
      description: "Mengukur seberapa mirip ritme kata-kata kecil kalian saat mengobrol — tanda alami bahwa dua orang sedang sefrekuensi.",
      citation: "Gonzales, Hancock, & Pennebaker (2010) dalam Ireland & Henderson (2014); Gonzales & Hancock (2011)",
      doi: "10.1111/ncmr.12025",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "responsiveness_closeness",
      name: "Kepekaan & Responsivitas Emosional",
      category: "Keakraban & Sinkronisasi",
      description: "Menilai seberapa hadir pasangan menanggapi cerita atau keresahan kecil (turning toward), serta bagaimana konflik biasanya berakhir.",
      citation: "Sels, Ceulemans, & Kuppens (2018); Reis & Shaver (1988)",
      doi: "10.1002/ejsp.2547",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "emotion_timeline",
      name: "Perubahan Suasana Hati dari Bulan ke Bulan",
      category: "Konflik & Perbaikan",
      description: "Memetakan naik-turunnya nada hangat dan nada tegang tiap bulan agar terlihat fase paling akrab maupun masa yang berat.",
      citation: "Christensen & Malae (2026); Hampel & Dailey (2010)",
      doi: "10.1177/0093650210362678",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "validation_seeking",
      name: "Kebutuhan Kepastian & Validasi",
      category: "Konflik & Perbaikan",
      description: "Melihat seberapa sering muncul pertanyaan untuk memastikan perasaan, rasa aman, atau kepastian dalam hubungan.",
      citation: "Freedman et al. (2020); Riggs (2010)",
      doi: "10.3390/ijerph17031116",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "initiation_balance",
      name: "Siapa yang Lebih Sering Memulai Obrolan",
      category: "Pola Komunikasi Dasar",
      description: "Menghitung siapa yang lebih dulu menyapa kembali setelah obrolan sempat terhenti cukup lama (6 jam atau lebih).",
      citation: "Zhang & Zheng (2021)",
      doi: "10.1080/0092623x.2020.1869125",
      default_enabled: true,
      focus_conflict_closeness: false
    },
    {
      key: "response_time",
      name: "Ritme & Kecepatan Membalas",
      category: "Pola Komunikasi Dasar",
      description: "Melihat rata-rata dan nilai tengah (median) waktu tunggu balasan antar kalian berdua.",
      citation: "Coyne et al. (2017); Zhang & Zheng (2021)",
      doi: "10.1080/0092623x.2020.1869125",
      default_enabled: true,
      focus_conflict_closeness: false
    },
    {
      key: "message_length",
      name: "Panjang Pesan & Gaya Bercerita",
      category: "Pola Komunikasi Dasar",
      description: "Membandingkan kebiasaan menulis panjang-lebar versus singkat-padat di antara kalian.",
      citation: "Zhang & Zheng (2021)",
      doi: "10.1080/0092623x.2020.1869125",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "question_patterns",
      name: "Rasa Ingin Tahu & Pertanyaan",
      category: "Pola Komunikasi Dasar",
      description: "Mengukur seberapa sering masing-masing melontarkan pertanyaan dalam percakapan sehari-hari.",
      citation: "Linder et al. (2002)",
      doi: "10.1111/1467-9507.00187",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "repetition_patterns",
      name: "Ungkapan yang Sering Diulang",
      category: "Pola Komunikasi Dasar",
      description: "Menghitung kata kunci yang berulang seperti permintaan maaf, rasa pasrah, atau kabar sibuk.",
      citation: "Riggs (2010)",
      doi: "10.1080/10926770903475968",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "double_text",
      name: "Kebiasaan Mengirim Pesan Beruntun",
      category: "Pola Komunikasi Dasar",
      description: "Melihat seberapa sering seseorang mengirim pesan lanjutan sebelum pesan sebelumnya dibalas.",
      citation: "Navarro et al. (2021); Freedman et al. (2020)",
      doi: "10.24310/espsiescpsi.v13i2.9960",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "relationship_stage",
      name: "Gambaran Umum Dinamika Chat",
      category: "Keakraban & Sinkronisasi",
      description: "Ringkasan deskriptif mengenai cakupan percakapan kalian sebagai bahan refleksi bersama (bukan diagnosis).",
      citation: "Rathode & Bhad (2023); Christensen & Malae (2026)",
      doi: "10.1111/soc4.70260",
      default_enabled: true,
      focus_conflict_closeness: true
    }
  ];

  const POS_WORDS_RE = /(?<!\w)(?:terima\s+kasih|senang|bahagia|syukur|cinta|sayang|love|happy|great|good|mantap|keren|bagus|hebat|makasih|thanks|senyum|tawa|ha(?:ha)+h?|wk(?:wk)+w?k?)(?!\w)/gi;
  const NEG_WORDS_RE = /(?<!\w)(?:sedih|kecewa|marah|sakit|pusing|stress|capek|lelah|bosan|jenuh|benci|munyak|tolol|bodoh|goblok|anjing|bangsat|fuck|shit|damn)(?!\w)/gi;
  const POS_EMOJI_RE = /(?:\u2764\ufe0f?|😊|😍|🥰|😘)/g;
  const NEG_EMOJI_RE = /(?:😭|😢|😡|😤|💔|😞|😔)/g;
  const NEGATION_WORDS = new Set(["tidak", "tak", "ga", "gak", "nggak", "enggak", "tdk", "bukan", "jangan", "kurang", "belum", "not", "no", "never", "don't", "dont"]);
  const REPAIR_RE = /(?<!\w)(?:maaf|maap|sorry|minta\s+maaf|salahku|aku\s+salah|jangan\s+marah|damai|peluk|ngerti\s+kok|iya\s+deh|my\s+bad|forgive|it'?s\s+okay|gapapa|gak\s+papa)(?!\w)/i;
  const DISCLOSURE_RE = /(?<!\w)(?:aku\s+(?:merasa|rasa|lagi|sedih|senang|capek|takut|khawatir|kangen|bingung|stress)|hari\s+ini\s+aku|cerita\s+dong|jujur\s+aku|i\s+feel|i'?m\s+(?:sad|happy|tired|worried|stressed)|miss\s+you|kangen\s+kamu)(?!\w)/i;
  const LOW_EFFORT_RE = /^(?:ok|oke|y|ya|oh|hm+|hmm+|sip|k)\.?$/i;
  const VALIDATION_RES = [
    /(?:sayang|cinta|love).*?(?:kan\?|yah\?|right\?)/i,
    /(?:kamu|you).*?(?:sayang|cinta|love).*?(?:aku|me|saya)/i,
    /(?:benar|betul|ya).*?(?:kan|yah|right)\?/i,
    /(?:janji|promise).*?(?:tidak|not).*?(?:pergi|leave|putus)/i,
    /(?:percaya|trust).*?(?:aku|me|saya)/i,
    /(?:penting|importan).*?(?:bagi|for).*?(?:aku|me|saya)/i
  ];
  const SYSTEM_PATTERNS = [
    /end-to-end encrypted/i,
    /terenkripsi secara end-to-end/i,
    /created group/i,
    /membuat grup/i,
    /changed the subject/i,
    /security code changed/i
  ];
  const MEDIA_PATTERNS = [
    /^<Media omitted>$/i,
    /^<Media tidak disertakan>$/i,
    /^image omitted$/i,
    /^video omitted$/i,
    /^sticker omitted$/i
  ];

  function extractRawRecords(rawText) {
    const cleaned = String(rawText || "")
      .replace(/[\u200b-\u200f\ufeff\u202a-\u202e\u2066-\u2069]/g, "")
      .replace(/[\u00a0\u202f\u2000-\u200a\u205f\u3000]/g, " ");
    const lines = cleaned.split(/\r?\n/);

    const headerBracket = /^\[(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4}),?\s+(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?(?:\s*(AM|PM))?\]\s+([^:]+):\s*(.*)$/i;
    const headerDash = /^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4}),?\s+(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?(?:\s*(AM|PM))?\s+-\s+([^:]+):\s*(.*)$/i;

    const rawRecords = [];
    let firstGt12 = false;
    let secondGt12 = false;

    for (const line of lines) {
      const m = line.match(headerBracket) || line.match(headerDash);
      if (m) {
        const p1 = parseInt(m[1], 10);
        const p2 = parseInt(m[2], 10);
        if (p1 > 12) firstGt12 = true;
        if (p2 > 12) secondGt12 = true;
        const yearRaw = parseInt(m[3], 10);
        const year = yearRaw < 100 ? 2000 + yearRaw : yearRaw;
        let hour = parseInt(m[4], 10);
        const minute = parseInt(m[5], 10);
        const ampm = m[7] || "";
        const sender = m[8].trim();
        const content = m[9];
        if (ampm.toUpperCase() === "PM" && hour < 12) hour += 12;
        if (ampm.toUpperCase() === "AM" && hour === 12) hour = 0;

        rawRecords.push({ p1, p2, year, hour, minute, sender, content });
      } else if (rawRecords.length > 0 && line.trim() !== "") {
        rawRecords[rawRecords.length - 1].content += "\n" + line;
      }
    }

    const useMonthFirst = !firstGt12 && secondGt12;
    const normalized = [];
    let runningMaxMs = null;
    const oneDayMs = 24 * 3600 * 1000;

    for (const r of rawRecords) {
      if (SYSTEM_PATTERNS.some((re) => re.test(r.content))) continue;
      const isMedia = MEDIA_PATTERNS.some((re) => re.test(r.content.trim()));
      const day = useMonthFirst ? r.p2 : r.p1;
      const month = (useMonthFirst ? r.p1 : r.p2) - 1;
      const ts = new Date(r.year, month, day, r.hour, r.minute, 0);
      if (Number.isNaN(ts.getTime())) continue;

      const tsMs = ts.getTime();
      const isBackdated = normalized.length >= 3 && runningMaxMs !== null && (runningMaxMs - tsMs) > oneDayMs;
      if (!isBackdated && (runningMaxMs === null || tsMs > runningMaxMs)) {
        runningMaxMs = tsMs;
      }

      normalized.push({ ts, sender: r.sender, content: r.content, isMedia, isBackdated });
    }
    return normalized;
  }

  function inspectParticipants(rawText) {
    const records = extractRawRecords(rawText);
    const counts = new Map();
    let backdatedCount = 0;
    for (const r of records) {
      if (r.isBackdated) backdatedCount++;
      counts.set(r.sender, (counts.get(r.sender) || 0) + 1);
    }
    const sorted = Array.from(counts.entries())
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .map(([name, count], idx) => ({ name, count, isTopTwo: idx < 2 }));
    return {
      participants: sorted,
      backdatedCount,
      totalRecords: records.length
    };
  }

  function parseWhatsAppText(rawText, anonymize, options) {
    const opts = options || {};
    const dropBackdatedBlocks = opts.dropBackdatedBlocks !== false;
    const allowedSet = Array.isArray(opts.allowedParticipants) && opts.allowedParticipants.length
      ? new Set(opts.allowedParticipants)
      : null;

    const records = extractRawRecords(rawText);
    const senderMap = new Map();
    const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
    const messages = [];
    let filteredBackdatedCount = 0;
    let filteredOtherSendersCount = 0;

    for (const r of records) {
      if (dropBackdatedBlocks && r.isBackdated) {
        filteredBackdatedCount++;
        continue;
      }
      if (allowedSet && !allowedSet.has(r.sender)) {
        filteredOtherSendersCount++;
        continue;
      }

      let senderName = r.sender;
      if (anonymize) {
        if (!senderMap.has(senderName)) {
          const idx = senderMap.size;
          senderMap.set(senderName, idx < letters.length ? letters[idx] : `P${idx + 1}`);
        }
        senderName = senderMap.get(senderName);
      }

      const words = r.isMedia ? [] : r.content.trim().split(/\s+/).filter(Boolean);
      messages.push({
        timestamp: r.ts,
        sender: senderName,
        content: r.content,
        isMedia: r.isMedia,
        isQuestion: !r.isMedia && r.content.includes("?"),
        wordCount: words.length,
        charCount: r.content.length
      });
    }

    messages.sort((a, b) => a.timestamp - b.timestamp);
    const participants = Array.from(new Set(messages.map((m) => m.sender))).sort();
    return {
      messages,
      participants,
      filterStats: {
        filteredBackdatedCount,
        filteredOtherSendersCount,
        totalFiltered: filteredBackdatedCount + filteredOtherSendersCount
      }
    };
  }

  function countLexicalSentiment(text) {
    const countUnnegated = (re) => {
      re.lastIndex = 0;
      let count = 0;
      let match;
      while ((match = re.exec(text)) !== null) {
        const prefix = text.slice(0, match.index).split(/[.!?,;:\n]+/).pop() || "";
        const toks = prefix.toLowerCase().match(/[\w']+/g) || [];
        const tail = toks.slice(-2);
        if (tail.some((t) => NEGATION_WORDS.has(t))) continue;
        count += 1;
      }
      return count;
    };
    const pos = countUnnegated(POS_WORDS_RE) + (text.match(POS_EMOJI_RE) || []).length;
    const neg = countUnnegated(NEG_WORDS_RE) + (text.match(NEG_EMOJI_RE) || []).length;
    return { pos, neg };
  }

  function analyzeSelected(parsed, selectedKeys) {
    const { messages, participants } = parsed;
    const textMsgs = messages.filter((m) => !m.isMedia);
    const byKey = {};
    const metaMap = new Map(VARIABLE_CATALOG.map((v) => [v.key, v]));

    const lowSampleBase = textMsgs.length < 30
      ? `Catatan sampel kecil (${textMsgs.length} pesan teks; disarankan >= 30 pesan agar pola lebih stabil).`
      : null;

    function wrap(key, findings, headlineMetric, headlineLabel, tone, insight, recommendation, sampleEvidence, extraLimitations) {
      const meta = metaMap.get(key) || { name: key, description: "", citation: "", doi: "" };
      const lims = [
        "Analisis berbasis pola teks saja; tidak menangkap intonasi suara, ekspresi wajah, atau konteks tatap muka.",
        ...(extraLimitations || [])
      ];
      return {
        key,
        name: meta.name,
        description: meta.description,
        citation: meta.citation,
        doi: meta.doi,
        headline_metric: headlineMetric,
        headline_label: headlineLabel,
        tone: tone || "neutral",
        low_sample_warning: lowSampleBase,
        limitations: lims,
        findings,
        insight,
        recommendation,
        sample_evidence: sampleEvidence || []
      };
    }

    if (selectedKeys.includes("conflict_repair_ratio")) {
      let pos = 0, neg = 0, neu = 0;
      const sentiments = [];
      for (const m of textMsgs) {
        const s = countLexicalSentiment(m.content);
        if (s.pos > s.neg) { pos++; sentiments.push(1); }
        else if (s.neg > s.pos) { neg++; sentiments.push(-1); }
        else { neu++; sentiments.push(0); }
      }
      const ratio = neg > 0 ? +(pos / neg).toFixed(2) : (pos > 0 ? pos : 0);
      const episodes = [];
      const evidence = [];
      for (let i = 0; i < textMsgs.length; i++) {
        if (sentiments[i] === -1) {
          const epIdx = [i];
          let j = i + 1;
          while (j < textMsgs.length) {
            const gapHrs = (textMsgs[j].timestamp - textMsgs[epIdx[epIdx.length - 1]].timestamp) / 3600000;
            if (gapHrs <= 3 && (sentiments[j] === -1 || j - epIdx[epIdx.length - 1] <= 3)) {
              if (sentiments[j] === -1) epIdx.push(j);
              j++;
            } else break;
          }
          if (epIdx.length >= 2) {
            const startIdx = epIdx[0], endIdx = epIdx[epIdx.length - 1];
            const winEnd = Math.min(endIdx + 5, textMsgs.length - 1);
            let hasRepair = false;
            for (let k = startIdx; k <= winEnd; k++) {
              if (sentiments[k] >= 0 && REPAIR_RE.test(textMsgs[k].content)) { hasRepair = true; break; }
            }
            let hasRebound = false;
            for (let k = endIdx + 1; k < Math.min(endIdx + 8, textMsgs.length); k++) {
              if (sentiments[k] === 1) { hasRebound = true; break; }
            }
            episodes.push({ hasRepair, hasRebound });
            if (evidence.length < 5) {
              evidence.push({
                sender: textMsgs[startIdx].sender,
                timestamp: textMsgs[startIdx].timestamp.toISOString().slice(0, 16).replace("T", " "),
                snippet: textMsgs[startIdx].content.slice(0, 95),
                repair_detected: hasRepair
              });
            }
            i = endIdx;
          }
        }
      }
      const totalEps = episodes.length;
      const repairRate = totalEps > 0 ? +(episodes.filter((e) => e.hasRepair).length / totalEps * 100).toFixed(1) : null;
      const reboundRate = totalEps > 0 ? +(episodes.filter((e) => e.hasRebound).length / totalEps * 100).toFixed(1) : null;
      const tone = (neg === 0 || ratio >= 5) ? "good" : ratio >= 2 ? "warm" : "caution";
      const insightText = neg === 0 && pos > 0
        ? `Suasana obrolan kalian sangat hangat: ada ${pos} pesan bernada positif dan tidak ditemukan penanda ketegangan.`
        : `Dalam chat ini, setiap 1 pesan bernada tegang diimbangi sekitar ${ratio} pesan bernada hangat (${pos} positif vs ${neg} negatif). ` +
          (totalEps > 0
            ? `Ada ${totalEps} momen ketegangan yang muncul, dan ${repairRate}% di antaranya langsung disusul upaya berbaikan (meminta maaf atau menenangkan).`
            : `Tidak ada rangkaian konflik panjang yang terdeteksi.`);
      byKey.conflict_repair_ratio = wrap(
        "conflict_repair_ratio",
        { positive_messages: pos, negative_messages: neg, neutral_messages: neu, positive_negative_ratio: ratio, conflict_episodes_count: totalEps, repair_attempt_rate_pct: repairRate, post_conflict_rebound_rate_pct: reboundRate },
        `${ratio} : 1`,
        "Rasio Hangat vs Tegang",
        tone,
        insightText,
        "Riset Gottman melihat bahwa hubungan yang tenang umumnya menjaga rasio 5:1. Saat emosi mulai naik, kalimat sederhana seperti mengakui perasaan pasangan membantu meredakan suasana lebih cepat.",
        evidence
      );
    }

    if (selectedKeys.includes("linguistic_style_matching")) {
      const cats = {
        personal_pronouns: new Set(["aku","saya","gue","gw","kamu","kau","lu","lo","kita","kami","mereka","dia","i","me","my","you","your","we","our","they"]),
        impersonal_pronouns: new Set(["ini","itu","yang","apa","siapa","it","that","this","what","which"]),
        prepositions: new Set(["di","ke","dari","untuk","buat","pada","sama","dengan","tentang","in","on","at","to","for","from","with","about"]),
        conjunctions: new Set(["dan","atau","tapi","tetapi","karena","soalnya","kalau","kalo","jadi","terus","trus","and","or","but","because","so","if"]),
        negations: new Set(["tidak","tak","ga","gak","nggak","enggak","tdk","bukan","jangan","belum","blm","no","not","never","dont","don't"]),
        quantifiers_adverbs: new Set(["banget","bgt","sangat","sekali","semua","banyak","sedikit","cuma","hanya","lagi","masih","sudah","udah","very","really","too","all","some","just"])
      };
      const tokensBySender = {};
      for (const m of textMsgs) {
        const toks = (m.content.toLowerCase().match(/[a-z0-9']+/g) || []);
        if (!tokensBySender[m.sender]) tokensBySender[m.sender] = [];
        tokensBySender[m.sender].push(...toks);
      }
      const active = Object.keys(tokensBySender).sort();
      if (active.length !== 2) {
        byKey.linguistic_style_matching = wrap(
          "linguistic_style_matching",
          { available: false },
          "—",
          "Perlu 2 Peserta",
          "neutral",
          "Keselarasan gaya bahasa hanya bisa dihitung jika percakapan berisi dua orang yang sama-sama aktif menulis pesan.",
          "Gunakan export chat pribadi berdua untuk melihat skor sinkronisasi ini."
        );
      } else {
        const [a, b] = active;
        const wA = Math.max(tokensBySender[a].length, 1);
        const wB = Math.max(tokensBySender[b].length, 1);
        const catScores = {};
        let sum = 0;
        for (const [cName, vocab] of Object.entries(cats)) {
          const pA = tokensBySender[a].filter((t) => vocab.has(t)).length / wA;
          const pB = tokensBySender[b].filter((t) => vocab.has(t)).length / wB;
          const lsm = +(Math.max(0, Math.min(1, 1 - Math.abs(pA - pB) / (pA + pB + 0.0001)))).toFixed(3);
          catScores[cName] = lsm;
          sum += lsm;
        }
        const overall = +(sum / Object.keys(cats).length).toFixed(3);
        const tone = overall >= 0.85 ? "good" : overall >= 0.70 ? "warm" : "caution";
        const descLevel = overall >= 0.85
          ? "Gaya bahasa kalian sangat selaras — kalian tanpa sadar sering memakai ritme kata yang mirip."
          : overall >= 0.70
          ? "Ritme bahasa kalian cukup nyambung, meski tetap punya gaya masing-masing."
          : "Gaya menulis kalian cukup berbeda; salah satu mungkin lebih ekspresif atau lebih ringkas.";
        byKey.linguistic_style_matching = wrap(
          "linguistic_style_matching",
          { available: true, overall_lsm: overall, category_scores: catScores },
          `${Math.round(overall * 100)}%`,
          `Skor LSM (${overall.toFixed(2)})`,
          tone,
          descLevel,
          "Sinkronisasi bahasa yang tinggi biasanya muncul saat kedua pihak benar-benar menyimak satu sama lain."
        );
      }
    }

    if (selectedKeys.includes("responsiveness_closeness")) {
      let bids = 0, turned = 0;
      const evidence = [];
      for (let i = 0; i < textMsgs.length; i++) {
        const m = textMsgs[i];
        if (DISCLOSURE_RE.test(m.content) || m.isQuestion) {
          bids++;
          let ok = false;
          for (let j = i + 1; j < Math.min(i + 8, textMsgs.length); j++) {
            if (textMsgs[j].sender !== m.sender) {
              const gapHrs = (textMsgs[j].timestamp - m.timestamp) / 3600000;
              if (gapHrs <= 6 && !LOW_EFFORT_RE.test(textMsgs[j].content.trim())) ok = true;
              break;
            }
          }
          if (ok) turned++;
          else if (evidence.length < 4 && DISCLOSURE_RE.test(m.content)) {
            evidence.push({ sender: m.sender, timestamp: m.timestamp.toISOString().slice(0, 16).replace("T", " "), snippet: m.content.slice(0, 95) });
          }
        }
      }
      const pct = bids > 0 ? +(turned / bids * 100).toFixed(1) : 0;
      const tone = pct >= 75 ? "good" : pct >= 50 ? "warm" : "caution";
      byKey.responsiveness_closeness = wrap(
        "responsiveness_closeness",
        { total_bids: bids, total_turned_toward: turned, overall_responsiveness_pct: pct },
        `${pct}%`,
        "Merespons Cerita & Tanya",
        tone,
        bids > 0
          ? `Dari ${bids} momen berbagi cerita atau pertanyaan, ${turned} di antaranya (${pct}%) disambut dengan balasan yang utuh dan nyambung.`
          : "Belum banyak momen keterbukaan emosi atau pertanyaan yang terdeteksi di potongan chat ini.",
        "Menyambut hal-hal kecil yang diceritakan pasangan — meski sekadar menanggapi keluhan harian — adalah fondasi rasa dekat.",
        evidence
      );
    }

    if (selectedKeys.includes("emotion_timeline")) {
      const byMonth = {};
      for (const m of textMsgs) {
        const dt = m.timestamp;
        const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}`;
        if (!byMonth[key]) byMonth[key] = { month: key, pos: 0, neg: 0, total: 0 };
        const s = countLexicalSentiment(m.content);
        if (s.pos > s.neg) byMonth[key].pos++;
        else if (s.neg > s.pos) byMonth[key].neg++;
        byMonth[key].total++;
      }
      const monthly = Object.values(byMonth).sort((a, b) => a.month.localeCompare(b.month)).map((x) => ({
        month: x.month,
        positive_rate: +(x.pos / Math.max(x.total, 1)).toFixed(3),
        negative_rate: +(x.neg / Math.max(x.total, 1)).toFixed(3),
        total: x.total
      }));
      byKey.emotion_timeline = wrap(
        "emotion_timeline",
        { months_count: monthly.length, monthly_data: monthly },
        `${monthly.length} bln`,
        "Rentang Terpantau",
        "neutral",
        `Suasana obrolan kalian dipetakan sepanjang ${monthly.length} bulan untuk melihat kapan ritme terasa paling hangat dan kapan mulai menegang.`,
        "Gunakan grafik bulanan sebagai bahan obrolan santai: apa yang membuat bulan tertentu terasa lebih ringan?"
      );
    }

    if (selectedKeys.includes("validation_seeking")) {
      const counts = {};
      let total = 0;
      for (const p of participants) counts[p] = 0;
      for (const m of textMsgs) {
        if (VALIDATION_RES.some((re) => re.test(m.content))) {
          counts[m.sender] = (counts[m.sender] || 0) + 1;
          total++;
        }
      }
      byKey.validation_seeking = wrap(
        "validation_seeking",
        { total_validation_messages: total, per_sender: counts },
        `${total}x`,
        "Permintaan Kepastian",
        total <= 3 ? "good" : "warm",
        total > 0
          ? `Muncul ${total} pesan yang bernada meminta kepastian perasaan atau rasa aman.`
          : "Tidak muncul pola pertanyaan berulang yang meminta kepastian perasaan.",
        "Meminta kepastian itu manusiawi. Jika mulai sering muncul, bicarakan kebutuhan rasa aman kalian tanpa saling menyalahkan."
      );
    }

    if (selectedKeys.includes("initiation_balance")) {
      const init = {};
      for (const p of participants) init[p] = 0;
      for (let i = 1; i < messages.length; i++) {
        const gapHrs = (messages[i].timestamp - messages[i - 1].timestamp) / 3600000;
        if (gapHrs >= 6) init[messages[i].sender] = (init[messages[i].sender] || 0) + 1;
      }
      const totalInit = Object.values(init).reduce((a, b) => a + b, 0);
      const summary = participants.map((p) => `${p} ${init[p]}x (${totalInit ? ((init[p] / totalInit) * 100).toFixed(0) : 0}%)`).join(" · ");
      byKey.initiation_balance = wrap(
        "initiation_balance",
        { total_episode_openings: totalInit, per_sender: init },
        `${totalInit}x`,
        "Sesi Obrolan Baru",
        "neutral",
        totalInit > 0
          ? `Setelah jeda hening 6 jam atau lebih, pembuka obrolan tercatat: ${summary}.`
          : "Belum ada jeda panjang (>= 6 jam) di file chat ini untuk membandingkan siapa yang lebih sering menyapa duluan.",
        "Ketidakseimbangan menyapa duluan sering kali hanya soal jam sibuk yang berbeda, bukan soal kurang peduli."
      );
    }

    if (selectedKeys.includes("response_time")) {
      const times = {};
      for (const p of participants) times[p] = [];
      for (let i = 1; i < messages.length; i++) {
        if (messages[i].sender !== messages[i - 1].sender) {
          const mins = (messages[i].timestamp - messages[i - 1].timestamp) / 60000;
          if (mins >= 0 && mins <= 1440) times[messages[i].sender].push(mins);
        }
      }
      const fmtMin = (v) => (v < 1 ? "< 1 menit" : `${v} menit`);
      const stats = {};
      const parts = [];
      const allMeds = [];
      const allAvgs = [];
      for (const p of participants) {
        const arr = times[p].slice().sort((a, b) => a - b);
        const avg = arr.length ? +(arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(1) : 0;
        const med = arr.length
          ? +(arr.length % 2 === 1 ? arr[Math.floor(arr.length / 2)] : (arr[arr.length / 2 - 1] + arr[arr.length / 2]) / 2).toFixed(1)
          : 0;
        stats[p] = { count: arr.length, avg_minutes: avg, median_minutes: med };
        if (arr.length) {
          allMeds.push(med);
          allAvgs.push(avg);
          parts.push(`${p} biasanya membalas dalam ${fmtMin(med)} (rata-rata ${avg} menit)`);
        }
      }
      const overallMed = allMeds.length ? +(allMeds.reduce((a, b) => a + b, 0) / allMeds.length).toFixed(0) : 0;
      const overallAvg = allAvgs.length ? +(allAvgs.reduce((a, b) => a + b, 0) / allAvgs.length).toFixed(1) : 0;
      const badgeText = overallMed < 1 && allMeds.length ? `${overallAvg} mnt` : `${overallMed} mnt`;
      const badgeLabel = overallMed < 1 && allMeds.length ? "Rata-rata Balas (Median < 1 mnt)" : "Median Waktu Balas";
      byKey.response_time = wrap(
        "response_time",
        stats,
        badgeText,
        badgeLabel,
        "neutral",
        parts.length ? `${parts.join("; ")}.` : "Data waktu balas belum cukup.",
        "Jika median di bawah 1 menit, artinya sebagian besar obrolan kalian berlangsung real-time. Angka rata-rata menunjukkan jeda saat sedang tidak aktif berbalas."
      );
    }

    if (selectedKeys.includes("message_length")) {
      const stats = {};
      const parts = [];
      for (const p of participants) {
        const ms = textMsgs.filter((m) => m.sender === p);
        const avgW = ms.length ? +(ms.reduce((a, m) => a + m.wordCount, 0) / ms.length).toFixed(1) : 0;
        stats[p] = { messages: ms.length, avg_words: avgW };
        parts.push(`${p} rata-rata ${avgW} kata/pesan`);
      }
      byKey.message_length = wrap("message_length", stats, `${textMsgs.length}`, "Pesan Teks", "neutral", parts.join(" · "), "Gaya mengetik panjang vs singkat itu wajar — yang penting pesannya tetap saling sampai.");
    }

    if (selectedKeys.includes("question_patterns")) {
      const stats = {};
      const parts = [];
      let sumQ = 0;
      for (const p of participants) {
        const qs = textMsgs.filter((m) => m.sender === p && m.isQuestion).length;
        stats[p] = { questions: qs };
        sumQ += qs;
        parts.push(`${p} bertanya ${qs}x`);
      }
      byKey.question_patterns = wrap("question_patterns", stats, `${sumQ}`, "Total Pertanyaan", "neutral", parts.join(" · "), "Pertanyaan ringan tentang keseharian membantu pasangan merasa diperhatikan.");
    }

    if (selectedKeys.includes("repetition_patterns")) {
      const kw = { maaf: ["maaf", "maap", "sorry"], ya_udah: ["ya udah", "yaudah", "ok deh"], sibuk: ["sibuk", "bz"] };
      const stats = {};
      let sumR = 0;
      for (const p of participants) {
        const joined = textMsgs.filter((m) => m.sender === p).map((m) => m.content.toLowerCase()).join(" ");
        stats[p] = {};
        for (const [k, list] of Object.entries(kw)) {
          const c = list.reduce((acc, w) => acc + (joined.split(w).length - 1), 0);
          stats[p][k] = c;
          sumR += c;
        }
      }
      byKey.repetition_patterns = wrap("repetition_patterns", stats, `${sumR}x`, "Frasa Berulang", "neutral", "Menghitung seberapa sering kata maaf, pasrah ('ya udah'), atau sibuk muncul.", "Jika kata 'ya udah' muncul berulang kali, bisa jadi ada hal yang sebenarnya masih mengganjal.");
    }

    if (selectedKeys.includes("double_text")) {
      const dt = {};
      let sumD = 0;
      for (const p of participants) dt[p] = 0;
      for (let i = 1; i < messages.length; i++) {
        if (messages[i].sender === messages[i - 1].sender) {
          const gapMins = (messages[i].timestamp - messages[i - 1].timestamp) / 60000;
          if (gapMins >= 15) { dt[messages[i].sender] = (dt[messages[i].sender] || 0) + 1; sumD++; }
        }
      }
      const parts = participants.map((p) => `${p} ${dt[p]}x`).join(" · ");
      byKey.double_text = wrap("double_text", dt, `${sumD}x`, "Pesan Susulan", "neutral", `Mengirim pesan susulan setelah menunggu >= 15 menit: ${parts}.`, "Pesan susulan sesekali hal biasa; bicarakan saja ritme kesibukan masing-masing bila terasa bikin cemas.");
    }

    if (selectedKeys.includes("relationship_stage")) {
      const label = participants.length === 2 ? "Percakapan Berdua" : `${participants.length} Peserta`;
      byKey.relationship_stage = wrap(
        "relationship_stage",
        { participants_count: participants.length, total_messages: messages.length, label },
        `${messages.length}`,
        "Total Pesan Terbaca",
        "neutral",
        `Analisis merangkum ${messages.length} pesan dalam ${label.toLowerCase()}. Ingat, angka di sini bersifat cermin refleksi, bukan penilaian mutlak.`,
        "Jadikan hasil ini pembuka obrolan yang hangat dengan pasangan, bukan alat untuk menghakimi."
      );
    }

    return selectedKeys.filter((k) => byKey[k]).map((k) => byKey[k]);
  }

  global.ChatAnalyzerWeb = {
    VARIABLE_CATALOG,
    inspectParticipants,
    parseWhatsAppText,
    analyzeSelected
  };
})(window);
