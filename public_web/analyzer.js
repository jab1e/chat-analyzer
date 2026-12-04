/* 100% Client-Side WhatsApp Chat Parser & Scientific Analyzer (Zero External Dependencies) */
(function (global) {
  "use strict";

  const VARIABLE_CATALOG = [
    {
      key: "conflict_repair_ratio",
      name: "Rasio Afek Positif–Negatif & Perbaikan Konflik",
      category: "Konflik & Perbaikan",
      description: "Mengukur keseimbangan ekspresi positif vs negatif (acuan Gottman 5:1 vs 0.8:1), episode konflik, upaya perbaikan (repair attempts), dan pemulihan pascakonflik.",
      citation: "Gottman & Levenson (2004/1999); Meunier & Bumberry (2017); Gottman & Tabares (2017)",
      doi: "10.1111/j.1545-5300.1999.00143.x",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "linguistic_style_matching",
      name: "Linguistic Style Matching (Sinkronisasi Gaya Bahasa)",
      category: "Keakraban & Sinkronisasi",
      description: "Mengukur keselarasan penggunaan kata fungsi (kata ganti, preposisi, konjungsi, negasi) antar pasangan sebagai indeks keterlibatan & keakraban.",
      citation: "Gonzales, Hancock, & Pennebaker (2010) dalam Ireland & Henderson (2014); Gonzales & Hancock (2011)",
      doi: "10.1111/ncmr.12025",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "responsiveness_closeness",
      name: "Responsivitas Emosional & Keakraban (Bids & Peak-End)",
      category: "Keakraban & Sinkronisasi",
      description: "Mengukur keterbukaan diri (emotional bids), responsivitas pasangan ('turning toward'), serta selisih puncak vs akhir emosi saat konflik.",
      citation: "Sels, Ceulemans, & Kuppens (2018); Reis & Shaver (1988)",
      doi: "10.1002/ejsp.2547",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "emotion_timeline",
      name: "Timeline Emosi & Pergeseran Afek Bulanan",
      category: "Konflik & Perbaikan",
      description: "Melacak tren ekspresi emosi positif dan negatif per bulan untuk melihat periode hangat vs periode tegang.",
      citation: "Christensen & Malae (2026); Hampel & Dailey (2010)",
      doi: "10.1177/0093650210362678",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "validation_seeking",
      name: "Pencarian Validasi & Kepastian Emosional",
      category: "Konflik & Perbaikan",
      description: "Mendeteksi frekuensi permintaan kepastian/validasi emosional dan ketidakpastian relasional.",
      citation: "Freedman et al. (2020); Riggs (2010)",
      doi: "10.3390/ijerph17031116",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "initiation_balance",
      name: "Keseimbangan Inisiasi Percakapan",
      category: "Pola Komunikasi Dasar",
      description: "Menghitung siapa yang lebih sering memulai percakapan setelah jeda hening antar sesi (>= 6 jam).",
      citation: "Zhang & Zheng (2021)",
      doi: "10.1080/0092623x.2020.1869125",
      default_enabled: true,
      focus_conflict_closeness: false
    },
    {
      key: "response_time",
      name: "Waktu Respons & Variabilitas Balasan",
      category: "Pola Komunikasi Dasar",
      description: "Menghitung rata-rata dan median waktu balas antar pasangan.",
      citation: "Coyne et al. (2017); Zhang & Zheng (2021)",
      doi: "10.1080/0092623x.2020.1869125",
      default_enabled: true,
      focus_conflict_closeness: false
    },
    {
      key: "message_length",
      name: "Panjang Pesan & Rasio Usaha Menulis",
      category: "Pola Komunikasi Dasar",
      description: "Membandingkan rata-rata jumlah kata per pesan tiap pengirim.",
      citation: "Zhang & Zheng (2021)",
      doi: "10.1080/0092623x.2020.1869125",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "question_patterns",
      name: "Pola Pertanyaan & Tingkat Jawaban",
      category: "Pola Komunikasi Dasar",
      description: "Mengukur seberapa sering masing-masing pihak bertanya dan seberapa sering pertanyaan dijawab.",
      citation: "Linder et al. (2002)",
      doi: "10.1111/1467-9507.00187",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "repetition_patterns",
      name: "Pola Kata/Frasa Berulang",
      category: "Pola Komunikasi Dasar",
      description: "Menghitung pengulangan frasa kunci (permintaan maaf, kepastian, kelelahan, dll.).",
      citation: "Riggs (2010)",
      doi: "10.1080/10926770903475968",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "double_text",
      name: "Pola Double-Text (Pesan Berturut-turut)",
      category: "Pola Komunikasi Dasar",
      description: "Mengukur frekuensi pengiriman pesan beruntun sebelum pasangan membalas.",
      citation: "Navarro et al. (2021); Freedman et al. (2020)",
      doi: "10.24310/espsiescpsi.v13i2.9960",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "relationship_stage",
      name: "Ringkasan Pola Komunikasi Hubungan (Komposit)",
      category: "Keakraban & Sinkronisasi",
      description: "Menggabungkan metrik dasar untuk menggambarkan profil pola komunikasi secara menyeluruh (deskriptif, bukan diagnosis).",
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
  const REPAIR_RE = /(?<!\w)(?:maaf|maap|sorry|minta\s+maaf|salahku|aku\s+salah|jangan\s+marah|damai|peluk|sayang|ngerti\s+kok|iya\s+deh|my\s+bad|forgive|it'?s\s+okay|gapapa|gak\s+papa)(?!\w)/i;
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

  function parseWhatsAppText(rawText, anonymize) {
    const cleaned = String(rawText || "").replace(/[\u200b-\u200f\ufeff]/g, "");
    const lines = cleaned.split(/\r?\n/);

    const headerBracket = /^\[(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4}),\s+(\d{1,2})[:.](\d{2})(?::(\d{2}))?(?:\s*(AM|PM))?\]\s+([^:]+):\s*(.*)$/i;
    const headerDash = /^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4}),?\s+(\d{1,2})[:.](\d{2})(?:\s*(AM|PM))?\s+-\s+([^:]+):\s*(.*)$/i;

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
        const hasSec = m.length === 10;
        const yearRaw = parseInt(m[3], 10);
        const year = yearRaw < 100 ? 2000 + yearRaw : yearRaw;
        let hour = parseInt(m[4], 10);
        const minute = parseInt(m[5], 10);
        const ampm = (hasSec ? m[7] : m[6]) || "";
        const sender = (hasSec ? m[8] : m[7]).trim();
        const content = hasSec ? m[9] : m[8];
        if (ampm.toUpperCase() === "PM" && hour < 12) hour += 12;
        if (ampm.toUpperCase() === "AM" && hour === 12) hour = 0;

        rawRecords.push({ p1, p2, year, hour, minute, sender, content });
      } else if (rawRecords.length > 0 && line.trim() !== "") {
        rawRecords[rawRecords.length - 1].content += "\n" + line;
      }
    }

    const useMonthFirst = !firstGt12 && secondGt12;
    const senderMap = new Map();
    const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
    const messages = [];

    for (const r of rawRecords) {
      if (SYSTEM_PATTERNS.some((re) => re.test(r.content))) continue;
      const isMedia = MEDIA_PATTERNS.some((re) => re.test(r.content.trim()));
      const day = useMonthFirst ? r.p2 : r.p1;
      const month = (useMonthFirst ? r.p1 : r.p2) - 1;
      const ts = new Date(r.year, month, day, r.hour, r.minute, 0);
      if (Number.isNaN(ts.getTime())) continue;

      let senderName = r.sender;
      if (anonymize) {
        if (!senderMap.has(senderName)) {
          const idx = senderMap.size;
          senderMap.set(senderName, idx < letters.length ? letters[idx] : `P${idx + 1}`);
        }
        senderName = senderMap.get(senderName);
      }

      const words = isMedia ? [] : r.content.trim().split(/\s+/).filter(Boolean);
      messages.push({
        timestamp: ts,
        sender: senderName,
        content: r.content,
        isMedia,
        isQuestion: !isMedia && r.content.includes("?"),
        wordCount: words.length,
        charCount: r.content.length
      });
    }

    messages.sort((a, b) => a.timestamp - b.timestamp);
    const participants = Array.from(new Set(messages.map((m) => m.sender))).sort();
    return { messages, participants };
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

    function wrap(key, findings, insight, recommendation, sampleEvidence) {
      const meta = metaMap.get(key) || { name: key, description: "", citation: "", doi: "" };
      return {
        key,
        name: meta.name,
        description: meta.description,
        citation: meta.citation,
        doi: meta.doi,
        findings,
        insight,
        recommendation,
        sample_evidence: sampleEvidence || []
      };
    }

    // 1. Conflict & Repair Ratio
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
              if (REPAIR_RE.test(textMsgs[k].content)) { hasRepair = true; break; }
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
      const repairRate = totalEps > 0 ? +(episodes.filter((e) => e.hasRepair).length / totalEps * 100).toFixed(1) : 100;
      const reboundRate = totalEps > 0 ? +(episodes.filter((e) => e.hasRebound).length / totalEps * 100).toFixed(1) : 100;
      const status = neg === 0 && pos > 0 ? "Sangat Positif"
        : ratio >= 5 ? "Di atas acuan 5:1 (hangat/stabil)"
        : ratio >= 2 ? "Moderat (2:1 – 4.9:1)"
        : ratio >= 0.8 ? "Rentan (0.8:1 – 1.9:1)" : "Di bawah 0.8:1 (tekanan afek negatif tinggi)";
      byKey.conflict_repair_ratio = wrap(
        "conflict_repair_ratio",
        { positive_messages: pos, negative_messages: neg, neutral_messages: neu, positive_negative_ratio: ratio, conflict_episodes_count: totalEps, repair_attempt_rate_pct: repairRate, post_conflict_rebound_rate_pct: reboundRate, ratio_status: status },
        `Rasio afek positif terhadap negatif: ${ratio}:1 (${pos} positif vs ${neg} negatif) — ${status}. Terdeteksi ${totalEps} episode ketegangan dengan tingkat repair ${repairRate}% dan rebound ${reboundRate}%.`,
        "Perjelas sinyal perbaikan saat berselisih (akui perasaan pasangan atau beri jeda tenang) jika rasio berada di bawah acuan 5:1.",
        evidence
      );
    }

    // 2. Linguistic Style Matching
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
          "LSM membutuhkan tepat 2 peserta aktif dalam percakapan.",
          "Pastikan file export merupakan chat pribadi dua orang."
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
        const level = overall >= 0.85 ? "Tinggi (sinkronisasi kuat)" : overall >= 0.70 ? "Sedang–Cukup Selaras" : "Rendah–Berbeda Gaya";
        byKey.linguistic_style_matching = wrap(
          "linguistic_style_matching",
          { available: true, overall_lsm: overall, interpretation_level: level, category_scores: catScores },
          `Skor Linguistic Style Matching (LSM): ${overall.toFixed(3)} (${level}).`,
          "LSM tinggi mencerminkan atensi dan keterlibatan bersama; penurunan tajam bisa menandakan jarak emosional sementara."
        );
      }
    }

    // 3. Responsiveness & Closeness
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
            evidence.push({ sender: m.sender, timestamp: m.timestamp.toISOString().slice(0, 16).replace("T", " "), snippet: m.content.slice(0, 95), note: "Bid keterbukaan tanpa respons substantif segera" });
          }
        }
      }
      const pct = bids > 0 ? +(turned / bids * 100).toFixed(1) : 0;
      byKey.responsiveness_closeness = wrap(
        "responsiveness_closeness",
        { total_bids: bids, total_turned_toward: turned, overall_responsiveness_pct: pct },
        `Responsivitas terhadap emotional bids & pertanyaan (turning toward): ${pct}% (${turned} dari ${bids} bids).`,
        "Menanggapi cerita atau keresahan kecil pasangan secara hangat memperkuat rasa aman dalam hubungan.",
        evidence
      );
    }

    // 4. Emotion Timeline
    if (selectedKeys.includes("emotion_timeline")) {
      const byMonth = {};
      for (const m of textMsgs) {
        const key = m.timestamp.toISOString().slice(0, 7);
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
        `Timeline emosi dihitung across ${monthly.length} bulan percakapan.`,
        "Gunakan grafik bulanan untuk melihat fase hangat vs periode penuh tekanan."
      );
    }

    // 5. Validation Seeking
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
        `Terdeteksi ${total} pesan indikasi pencarian validasi/kepastian emosional.`,
        "Jika pencarian validasi tinggi, diskusikan kebutuhan kepastian secara terbuka dan tenang."
      );
    }

    // 6. Initiation Balance
    if (selectedKeys.includes("initiation_balance")) {
      const init = {};
      for (const p of participants) init[p] = 0;
      for (let i = 1; i < messages.length; i++) {
        const gapHrs = (messages[i].timestamp - messages[i - 1].timestamp) / 3600000;
        if (gapHrs >= 6) init[messages[i].sender] = (init[messages[i].sender] || 0) + 1;
      }
      const totalInit = Object.values(init).reduce((a, b) => a + b, 0);
      const summary = participants.map((p) => `${p}: ${init[p]}x (${totalInit ? ((init[p] / totalInit) * 100).toFixed(0) : 0}%)`).join(", ");
      byKey.initiation_balance = wrap(
        "initiation_balance",
        { total_episode_openings: totalInit, per_sender: init },
        totalInit > 0 ? `Pembukaan percakapan setelah jeda >= 6 jam: ${summary}.` : "Belum ada jeda >= 6 jam antar sesi untuk mengukur inisiasi.",
        "Perbedaan inisiasi dapat mencerminkan ritme kesibukan atau gaya attachment yang berbeda."
      );
    }

    // 7. Response Time
    if (selectedKeys.includes("response_time")) {
      const times = {};
      for (const p of participants) times[p] = [];
      for (let i = 1; i < messages.length; i++) {
        if (messages[i].sender !== messages[i - 1].sender) {
          const mins = (messages[i].timestamp - messages[i - 1].timestamp) / 60000;
          if (mins >= 0 && mins <= 1440) times[messages[i].sender].push(mins);
        }
      }
      const stats = {};
      const parts = [];
      for (const p of participants) {
        const arr = times[p].slice().sort((a, b) => a - b);
        const avg = arr.length ? +(arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(1) : 0;
        const med = arr.length ? +arr[Math.floor(arr.length / 2)].toFixed(1) : 0;
        stats[p] = { count: arr.length, avg_minutes: avg, median_minutes: med };
        parts.push(`${p}: rata-rata ${avg} menit (median ${med} menit)`);
      }
      byKey.response_time = wrap(
        "response_time",
        stats,
        parts.join("; ") || "Data waktu respons belum cukup.",
        "Bandingkan median daripada rata-rata karena balasan tertunda semalaman sering menggeser rata-rata."
      );
    }

    // 8. Message Length
    if (selectedKeys.includes("message_length")) {
      const stats = {};
      const parts = [];
      for (const p of participants) {
        const ms = textMsgs.filter((m) => m.sender === p);
        const avgW = ms.length ? +(ms.reduce((a, m) => a + m.wordCount, 0) / ms.length).toFixed(1) : 0;
        stats[p] = { messages: ms.length, avg_words: avgW };
        parts.push(`${p}: ${avgW} kata/pesan`);
      }
      byKey.message_length = wrap("message_length", stats, `Rata-rata panjang pesan: ${parts.join(", ")}.`, "Perbedaan panjang pesan yang sangat jauh bisa menunjukkan perbedaan gaya ekspresi (detail vs ringkas).");
    }

    // 9. Question Patterns
    if (selectedKeys.includes("question_patterns")) {
      const stats = {};
      const parts = [];
      for (const p of participants) {
        const qs = textMsgs.filter((m) => m.sender === p && m.isQuestion).length;
        stats[p] = { questions: qs };
        parts.push(`${p}: ${qs} pertanyaan`);
      }
      byKey.question_patterns = wrap("question_patterns", stats, `Jumlah pertanyaan: ${parts.join(", ")}.`, "Pertanyaan terbuka membantu menjaga rasa ingin tahu terhadap dunia pasangan.");
    }

    // 10. Repetition Patterns
    if (selectedKeys.includes("repetition_patterns")) {
      const kw = { maaf: ["maaf", "maap", "sorry"], ya_udah: ["ya udah", "yaudah", "ok deh"], sibuk: ["sibuk", "bz"] };
      const stats = {};
      for (const p of participants) {
        const joined = textMsgs.filter((m) => m.sender === p).map((m) => m.content.toLowerCase()).join(" ");
        stats[p] = {};
        for (const [k, list] of Object.entries(kw)) {
          stats[p][k] = list.reduce((acc, w) => acc + (joined.split(w).length - 1), 0);
        }
      }
      byKey.repetition_patterns = wrap("repetition_patterns", stats, "Frekuensi pengulangan kata kunci (maaf, pasrah/yaudah, sibuk) dihitung per pengirim.", "Pengulangan kata 'yaudah' atau 'maaf' berlebih sering muncul saat kelelahan emosional.");
    }

    // 11. Double Text
    if (selectedKeys.includes("double_text")) {
      const dt = {};
      for (const p of participants) dt[p] = 0;
      for (let i = 1; i < messages.length; i++) {
        if (messages[i].sender === messages[i - 1].sender) {
          const gapMins = (messages[i].timestamp - messages[i - 1].timestamp) / 60000;
          if (gapMins >= 15) dt[messages[i].sender] = (dt[messages[i].sender] || 0) + 1;
        }
      }
      const parts = participants.map((p) => `${p}: ${dt[p]}x`).join(", ");
      byKey.double_text = wrap("double_text", dt, `Double-text (jeda >= 15 menit tanpa balasan): ${parts}.`, "Double-text sesekali wajar, namun bila berulang disertai kecemasan perlu dibicarakan ekspektasi waktu balas.");
    }

    // 12. Relationship Stage (Composite Descriptive)
    if (selectedKeys.includes("relationship_stage")) {
      const summaryLabel = participants.length === 2
        ? "Pola Komunikasi Diadik (Deskriptif, Bukan Diagnosis)"
        : "Data bukan pasangan 2 orang";
      byKey.relationship_stage = wrap(
        "relationship_stage",
        { participants_count: participants.length, total_messages: messages.length, label: summaryLabel },
        `${summaryLabel} berdasarkan ${messages.length} pesan dari ${participants.length} peserta.`,
        "Gunakan ringkasan ini hanya sebagai bahan refleksi bersama pasangan, bukan label status hubungan."
      );
    }

    return selectedKeys.filter((k) => byKey[k]).map((k) => byKey[k]);
  }

  global.ChatAnalyzerWeb = {
    VARIABLE_CATALOG,
    parseWhatsAppText,
    analyzeSelected
  };
})(window);
