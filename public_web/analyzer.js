/* 100% Client-Side WhatsApp Chat Parser & Scientific Analyzer (Zero External Dependencies) */
(function (global) {
  "use strict";

  const VARIABLE_CATALOG = [
    {
      key: "conflict_repair_ratio",
      name: "Hangat vs Tegang (dan Cara Baikan)",
      category: "Konflik & Perbaikan",
      description: "Ngintip perbandingan momen manis vs lagi kesel, plus gimana kalian berdua baikan setelah beda pendapat.",
      citation: "Gottman & Levenson (2004/1999); Meunier & Bumberry (2017); Gottman & Tabares (2017)",
      doi: "10.1111/j.1545-5300.1999.00143.x",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "linguistic_style_matching",
      name: "Seberapa Sefrekuensi Gaya Ngetik Kalian?",
      category: "Keakraban & Sinkronisasi",
      description: "Tanpa sadar, orang yang lagi nyambung sering pakai kata kecil yang mirip. Ini ngukur seberapa sinkron ritme bahasa kalian.",
      citation: "Gonzales, Hancock, & Pennebaker (2010) dalam Ireland & Henderson (2014); Gonzales & Hancock (2011)",
      doi: "10.1111/ncmr.12025",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "responsiveness_closeness",
      name: "Hadir Nggak Pas Pasangan Lagi Cerita?",
      category: "Keakraban & Sinkronisasi",
      description: "Nggak cuma 'udah makan belum?', ini ngelihat seberapa nyambung pasangan nangkep cerita atau keluhan kecilmu.",
      citation: "Reis & Shaver (1988); Gable et al. (2004); De Netto et al. (2026)",
      doi: "10.1037/0022-3514.87.2.228",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "emotion_timeline",
      name: "Naik-Turun Suasana Chat per Bulan",
      category: "Konflik & Perbaikan",
      description: "Biar kelihatan bulan mana obrolan kalian paling adem dan bulan mana yang lagi banyak ujiannya.",
      citation: "Christensen & Malae (2026); Hampel & Dailey (2010)",
      doi: "10.1177/0093650210362678",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "validation_seeking",
      name: "Butuh Ditenangin & Kepastian Perasaan",
      category: "Konflik & Perbaikan",
      description: "Ngelihat seberapa sering muncul pertanyaan buat mastiin perasaan atau rasa aman di hubungan.",
      citation: "Freedman et al. (2020); Riggs (2010)",
      doi: "10.3390/ijerph17031116",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "initiation_balance",
      name: "Siapa yang Sering Nyapa Duluan?",
      category: "Pola Komunikasi Dasar",
      description: "Menghitung siapa yang paling sering buka obrolan lagi setelah sempat hening cukup lama (6 jam+).",
      citation: "Zhang & Zheng (2021)",
      doi: "10.1080/0092623x.2020.1869125",
      default_enabled: true,
      focus_conflict_closeness: false
    },
    {
      key: "response_time",
      name: "Ritme & Kecepatan Balas Chat",
      category: "Pola Komunikasi Dasar",
      description: "Ngintip seberapa cepat kalian saling balas, apakah sering ngobrol live atau santai nunggu jeda.",
      citation: "Coyne et al. (2017); Zhang & Zheng (2021)",
      doi: "10.1080/0092623x.2020.1869125",
      default_enabled: true,
      focus_conflict_closeness: false
    },
    {
      key: "message_length",
      name: "Tim Cerita Panjang vs Tim Balas Singkat",
      category: "Pola Komunikasi Dasar",
      description: "Membandingkan siapa yang hobi ngetik panjang lebar dan siapa yang tim hemat kata.",
      citation: "Zhang & Zheng (2021)",
      doi: "10.1080/0092623x.2020.1869125",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "question_patterns",
      name: "Seberapa Kepo & Peduli Lewat Pertanyaan",
      category: "Pola Komunikasi Dasar",
      description: "Mengukur seberapa sering kalian saling lempar pertanyaan buat ngikutin keseharian masing-masing.",
      citation: "Linder et al. (2002)",
      doi: "10.1111/1467-9507.00187",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "repetition_patterns",
      name: "Kata yang Sering Keulang (Maaf, Yaudah, Sibuk)",
      category: "Pola Komunikasi Dasar",
      description: "Ngitung frasa yang sering banget muncul di chat. Kadang kata 'yaudah' yang keseringan nyimpen rasa yang belum kelar.",
      citation: "Riggs (2010)",
      doi: "10.1080/10926770903475968",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "double_text",
      name: "Double-Text: Kirim Chat Susulan Sebelum Dibalas",
      category: "Pola Komunikasi Dasar",
      description: "Melihat kebiasaan ngirim pesan beruntun saat pesan sebelumnya belum sempat dibales.",
      citation: "Navarro et al. (2021); Freedman et al. (2020)",
      doi: "10.24310/espsiescpsi.v13i2.9960",
      default_enabled: false,
      focus_conflict_closeness: false
    },
    {
      key: "relationship_stage",
      name: "Potret Besar Dinamika Chat Kalian",
      category: "Keakraban & Sinkronisasi",
      description: "Rangkuman santai keseluruhan obrolan kalian sebagai cermin refleksi bareng, bukan buat nge-judge ya.",
      citation: "Rathode & Bhad (2023); Christensen & Malae (2026)",
      doi: "10.1111/soc4.70260",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "demand_withdraw_dry_text",
      name: "Dry Text & Pola Kejar-Tarik",
      category: "Konflik & Perbaikan",
      description: "Ngelihat seberapa sering balasan singkat ('y', 'oh', 'ok') muncul dan momen satu pihak ngejar sementara satunya lagi narik diri.",
      citation: "Mosley, Yoshida, & Turner (2025); Pollmann et al. (2020)",
      doi: "10.1111/jmft.70053",
      default_enabled: true,
      focus_conflict_closeness: true
    },
    {
      key: "shared_humor_affection",
      name: "Humor Bersama & Kehangatan Ringan",
      category: "Keakraban & Sinkronisasi",
      description: "Mengukur tawa berbalas (wkwk/haha barengan) dan pesan afeksi hangat yang bikin obrolan nggak terasa kaku.",
      citation: "Hall (2017); Coyne et al. (2011)",
      doi: "10.1111/pere.12183",
      default_enabled: true,
      focus_conflict_closeness: true
    }
  ];

  const POS_WORDS_RE = /(?<!\w)(?:terima\s+kasih|senang|bahagia|syukur|cinta|sayang+|syg+|sygku|lov|luv|lucu+|gemes|rindu|kangen|kgn|happy|great|good|mantap|keren|bagus|hebat|makasih+|makasi|mksh|mksih|thanks|tq|ty|senyum|tawa|semangat|hati-?hati|ati2|kabarin\s+ya|selamat\s+sampai|jangan\s+lupa\s+makan)(?!\w)/gi;
  const NEG_WORDS_RE = /(?<!\w)(?:sedih|kecewa|marah|sakit|pusing|stress|capek|lelah|bosan|jenuh|benci|munyak|bete|bt(?!\s+(?:apa|makan|beli|besok|aku|ak|km|kamu|dia|itu|ini|yg|yang|klo|kalau|bikin|bayar|cari|ngapain)\b)|kesel|kesal|ngambek|pundung|ngeselin|nyebelin|sebel|sebal|terserah|serah|males|malas|badmood|bad\s+mood|overthinking|ovt|cuek|jutek|read\s+doang|sibuk\s+terus|tolol|bodoh|goblok|anjing|bangsat|fuck|shit|damn)(?!\w)/gi;
  const POS_EMOJI_RE = /(?:\u2764\ufe0f?|😊|😍|🥰|😘)/g;
  const NEG_EMOJI_RE = /(?:😢|😡|😤|💔|😞|😔)/g;
  const DRAMATIC_EMOJI_RE = /😭/g;
  const CASUAL_EXCLAMATION_RE = /(?<!\w)(?:anjing|anjir|njir|bejir|goblok|tolol|bodoh|bangsat|fuck|shit|damn)(?!\w)/i;
  const NEGATION_WORDS = new Set(["tidak", "tak", "ga", "gak", "nggak", "enggak", "tdk", "bukan", "jangan", "kurang", "belum", "not", "no", "never", "don't", "dont", "didn't", "didnt", "isn't", "isnt", "wasn't", "wasnt", "won't", "wont"]);
  const EXTERNAL_STRESSOR_RE = /(?<!\w)(?:kerjaan|kantor|bos|atasan|klien|client|meeting|deadline|tugas|skripsi|kuliah|dosen|macet|hujan|lembur|revisi|ujian|office|work|traffic|exam|laptop|error|perut|kepala|badan|demam|batuk|pilek|flu|ngantuk|lapar|laper|obat|dokter|haid|mens|pms|pegel|pegal|mandi|bangun)(?!\w)/i;
  const RELATIONAL_YOU_RE = /(?<!\w)(?:kamu|km|kau|lu|lo|kmu|you|kita|kalian)(?!\w)/i;
  const REPAIR_RE = /(?<!\w)(?:maaf+|maap+|maafin|maapin|maafkan|sorry|minta\s+maaf|salahku|salah\s+aku|aku\s+salah|aku\s+khilaf|jangan\s+marah|jgn\s+marah|jangan\s+ngambek|jgn\s+ngambek|damai|baikan|peluk|sini\s+peluk|ngerti\s+kok|iya\s+deh|my\s+bad|forgive|it'?s\s+okay|gapapa|gak\s+papa|ga\s+papa|nggak\s+papa|gpp+)(?!\w)/i;
  const DISCLOSURE_RE = /(?<!\w)(?:aku\s+(?:merasa|rasa|lagi|sedih|senang|capek|takut|khawatir|kangen|bingung|stress)|hari\s+ini\s+aku|cerita\s+dong|jujur\s+aku|i\s+feel|i'?m\s+(?:sad|happy|tired|worried|stressed)|miss\s+you|kangen\s+kamu)(?!\w)/i;
  const LOW_EFFORT_RE = /^(?:ok|oke|y|ya|oh|hm+|hmm+|sip|k)\.?$/i;
  const DRY_TEXT_RE = /^(?:y|ya|oh|o|oo+|ok|oke|oke\s+deh|hm+|hmm+|sip|sip\s+deh|k|iya|iya\s+deh|gt|oh\s+gitu|o\s+gt|emg|gpp|ywdh|yaudah|ydh|yowes|terserah|serah)\.?$/i;
  const CAPITALIZATION_RE = /(?<!\w)(?:berhasil|lulus|diterima|dapet|dapat\s+kerja|menang|(?:akhirnya|alhamdulillah)\s+(?:\S+\s+){0,2}(?:lulus|diterima|dapet|dapat|berhasil|menang|acc|wisuda|sempro|sidang|kelar|selesai|nikah|tunangan|naik\s+gaji|promosi)|yeay|yay|seneng\s+banget|senang\s+banget|got\s+the\s+job|promoted|passed|accepted)(?!\w)/i;
  const CELEBRATION_RE = /(?<!\w)(?:selamat|congrats|keren|hebat|bangga|ikut\s+senang|ikut\s+seneng|mantap|proud|awesome|yay)(?!\w)|🎉|🥳|👏|❤️/i;
  const HUMOR_RE = /(?<!\w)(?:w[wk]{3,}|ha(?:ha)+h?|he(?:he)+h?|hi(?:hi)+h?|xi(?:xi)+|kwkw+|awok(?:awok)+|ngakak+)(?!\w)|😂|🤣|😆/i;
  const AFFECTION_RE = /(?<!\w)(?:sayang+|syng+|syg+|sygku|ayang|ay|beb|bebe|bub|say|babe|yank|cinta|lov|luv|love|kangen|kgn|rindu|gemes|lucu+|makasih+|makasi|mksh|mksih|terima\s+kasih|tq|ty|semangat|peluk|hug|miss\s+you|hati-?hati|ati2|kabarin\s+ya|selamat\s+sampai|jangan\s+lupa\s+makan)(?!\w)|❤️|🥰|😘|🤗/i;
  const VALIDATION_RES = [
    /(?<!\w)(?:masih|beneran|serius|emang|km|kamu|kmu|you)\s+(?:masih\s+)?(?:sayang|cinta|love)(?:\s+(?!km\b|kamu\b|kmu\b|lu\b|lo\b)\S+){0,2}\s+(?:kan|yah|ya|ga|gak|nggak|enggak|right)\b(?:\s*\?|\s*$)|^\s*(?:masih\s+)?(?:sayang|cinta|love)\s+(?:kan|yah|ya|ga|gak|nggak|enggak|right)\b\s*\??\s*$/i,
    /(?<!\w)(?:sayang|cinta|love)\s+(?:sama\s+)?(?:aku|ak|aq|gue|gw|saya|me)(?:\s+(?:kan|yah|ya|ga|gak|nggak|enggak|right)\b(?:\s*\?|\s*$)|\s*\?)/i,
    /(?<!\w)(?:kamu|km|kmu|you)\s+(?:(?:masih|beneran|serius|emang|tetep|tetap|juga|jg)\s+){0,2}(?:sayang|cinta|love)\s+(?:sama\s+|ke\s+)?(?:aku|ak|aq|me|saya)(?!\w)(?:\s*(?:kan|kah|ga|gak|nggak|enggak|ya|yah|sih|right)){0,2}\s*(?:\?|$)/i,
    /(?<!\w)(?:beneran|serius)\s+(?:kan|yah|ya|ga|gak|nggak|sih)\b(?:\s*\?|\s*$)|(?<!\w)(?:benar|betul)\s+(?:kan|yah)\b(?:\s*\?|\s*$)/i,
    /(?<!\w)(?:janji|promise)\b.*?\b(?:tidak|tak|ga|gak|nggak|not)\b.*?\b(?:pergi|leave|putus|ninggalin)\b/i,
    /(?<!\w)(?:knp|kenapa|mengapa)\b[^.?!]{0,40}?\b(?:percaya|trust)\s+(?:sama\s+|ke\s+)?(?:aku|ak|aq|me|saya)(?!\w)(?:\s*(?:kan|kah|ga|gak|nggak|enggak|ya|yah|sih|right)){0,2}\s*(?:\?|$)|(?<!\w)(?:(?:km|kamu|kmu|you)\s+(?:masih\s+|beneran\s+|serius\s+)?)?(?<!\b(?:ga|gak|nggak|enggak|gk|g|tdk|tidak|tak|bukan|blm|belum|gabisa|don't|dont|not)\s+)(?<!\b(?:ga|gak|nggak|enggak|gk|g|tdk|tidak|tak)\s+(?:bisa|mau|pernah)\s+)(?:percaya|trust)\s+(?:sama\s+|ke\s+)?(?:aku|ak|aq|me|saya)(?!\w)(?:\s*(?:kan|kah|ga|gak|nggak|enggak|ya|yah|sih|right)){0,2}\s*(?:\?|$)/i,
    /(?<!\w)(?:penting|importan)\b.*?\b(?:bagi|buat|for)\b.*?(?<!\w)(?:aku|ak|aq|me|saya)(?!\w)/i,
    /(?<!\w)(?:kita\s+ini\s+apa|sebenernya\s+kita|status\s+kita)\b/i
  ];
  const NON_QUESTION_IDIOM_RE = /^(?:apa\s+adanya|kapan[\s-]+kapan|siapa\s+(?:saja|aja|pun)|mana\s+aja)\b/i;
  const QUESTION_START_RE = /^(?:apakah|apa|siapa|kapan|di\s*mana|dimana|ke\s*mana|kemana|dari\s*mana|mengapa|kenapa|knp|bagaimana|gimana|gmn|berapa|brp|ngapain|kok|what|who|when|where|why|how|which)\b/i;
  const QUESTION_POLAR_RE = /\b(?:udah|sudah|masih|jadi|bisa|mau|boleh|ada|suka|kangen|sayang|beneran|serius|pernah|lagi|nyampe|sampai)\b.+\b(?:ga|gak|nggak|enggak|tdk|tidak|belum|blm|kan|tah)\s*$/i;
  const QUESTION_GASI_RE = /\S+\s+(?:gasi|gasih|ga\s+sih|gak\s+sih|nggak\s+sih|bukan\s+sih|iyakah)\b/i;
  const QUESTION_KAH_RE = /\b[a-z]{3,}kah\s*$/i;
  const QUESTION_PHRASE_RE = /\b(?:lagi\s+apa|apa\s+kabar|gimana\s+tadi|gimana\s+kabarmu|udah\s+nyampe|sudah\s+sampai)\b|\b(?:kamu|kmu|lu|lo|kalian)\s+(?:lagi\s+|mau\s+|udah\s+)?(?:dimana|di\s*mana|kemana|ke\s*mana|ngapain|kenapa|knp|gimana|gmn)\b|\b(?:lagi|mau)\s+(?:dimana|di\s*mana|kemana|ke\s*mana|ngapain)\s*$/i;

  function isQuestionText(content) {
    const cleaned = String(content || "")
      .replace(/https?:\/\/\S+/gi, "")
      .replace(/@\w+/g, "")
      .trim();
    if (!cleaned) return false;
    if (cleaned.includes("?")) return true;
    if (NON_QUESTION_IDIOM_RE.test(cleaned)) return false;
    return QUESTION_START_RE.test(cleaned) || QUESTION_POLAR_RE.test(cleaned) || QUESTION_GASI_RE.test(cleaned) || QUESTION_KAH_RE.test(cleaned) || QUESTION_PHRASE_RE.test(cleaned);
  }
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
    /^audio omitted$/i,
    /^sticker omitted$/i,
    /^document omitted$/i,
    /^GIF omitted$/i,
    /^<attached:.*>$/i,
    /\(file attached\)$/i,
    /^This message was deleted$/i,
    /^You deleted this message$/i,
    /^Pesan ini telah dihapus$/i,
    /^Anda telah menghapus pesan ini$/i
  ];

  function extractRawRecords(rawText) {
    const cleaned = String(rawText || "")
      .replace(/[\u200b-\u200f\ufeff\u202a-\u202e\u2066-\u2069]/g, "")
      .replace(/[\u00a0\u202f\u2000-\u200a\u205f\u3000]/g, " ");
    const lines = cleaned.split(/\r?\n/);

    const headerBracket = /^\[(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4}),?\s+(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?(?:\s*(AM|PM))?\]\s+([^:]+):\s*(.*)$/i;
    const headerDash = /^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4}),?\s+(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?(?:\s*(AM|PM))?\s+-\s+([^:]+):\s*(.*)$/i;
    const systemBracket = /^\[(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4}),?\s+\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?:\s*(?:AM|PM))?\]\s+/i;
    const systemDash = /^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4}),?\s+\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?:\s*(?:AM|PM))?\s+-\s+/i;

    const rawRecords = [];
    let firstGt12 = false;
    let secondGt12 = false;
    let lastWasSystem = false;

    for (const line of lines) {
      const m = line.match(headerBracket) || line.match(headerDash);
      if (m) {
        lastWasSystem = false;
        const p1 = parseInt(m[1], 10);
        const p2 = parseInt(m[2], 10);
        if (p1 > 12) firstGt12 = true;
        if (p2 > 12) secondGt12 = true;
        const yearRaw = parseInt(m[3], 10);
        const year = yearRaw < 100 ? 2000 + yearRaw : yearRaw;
        let hour = parseInt(m[4], 10);
        const minute = parseInt(m[5], 10);
        const second = m[6] ? parseInt(m[6], 10) : 0;
        const ampm = m[7] || "";
        const sender = m[8].trim();
        const content = m[9];
        if (ampm && (hour < 1 || hour > 12)) { lastWasSystem = true; continue; }
        if (ampm.toUpperCase() === "PM" && hour < 12) hour += 12;
        if (ampm.toUpperCase() === "AM" && hour === 12) hour = 0;

        rawRecords.push({ p1, p2, year, hour, minute, second, sender, content });
      } else if (systemBracket.test(line) || systemDash.test(line)) {
        lastWasSystem = true;
      } else if (!lastWasSystem && rawRecords.length > 0 && line.trim() !== "") {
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
      const ts = new Date(r.year, month, day, r.hour, r.minute, r.second);
      if (Number.isNaN(ts.getTime()) || ts.getFullYear() !== r.year || ts.getMonth() !== month || ts.getDate() !== day) continue;

      const tsMs = ts.getTime();
      const isBackdated = normalized.length >= 3 && runningMaxMs !== null && (runningMaxMs - tsMs) > oneDayMs;
      if (!isBackdated && (runningMaxMs === null || tsMs > runningMaxMs)) {
        runningMaxMs = tsMs;
      }

      normalized.push({ ts, sender: r.sender, content: r.content, isMedia, isBackdated });
    }
    return normalized;
  }

  function toLocalYmd(dt) {
    return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
  }

  function inspectParticipants(rawText, options) {
    const opts = options || {};
    const records = Array.isArray(opts.rawRecords) ? opts.rawRecords : extractRawRecords(rawText);
    const counts = new Map();
    let backdatedCount = 0;
    let minTs = null;
    let maxTs = null;
    for (const r of records) {
      if (r.isBackdated) backdatedCount++;
      if (!r.isBackdated) {
        if (minTs === null || r.ts < minTs) minTs = r.ts;
        if (maxTs === null || r.ts > maxTs) maxTs = r.ts;
      }
      counts.set(r.sender, (counts.get(r.sender) || 0) + 1);
    }
    const sorted = Array.from(counts.entries())
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .map(([name, count], idx) => ({ name, count, isTopTwo: idx < 2 }));
    return {
      participants: sorted,
      backdatedCount,
      totalRecords: records.length,
      minDate: minTs ? toLocalYmd(minTs) : null,
      maxDate: maxTs ? toLocalYmd(maxTs) : null
    };
  }

  function parseWhatsAppText(rawText, anonymize, options) {
    const opts = options || {};
    const dropBackdatedBlocks = opts.dropBackdatedBlocks !== false;
    const allowedSet = Array.isArray(opts.allowedParticipants) && opts.allowedParticipants.length
      ? new Set(opts.allowedParticipants)
      : null;
    const startMs = opts.startDate ? new Date(`${opts.startDate}T00:00:00`).getTime() : null;
    const endMs = opts.endDate ? new Date(`${opts.endDate}T23:59:59.999`).getTime() : null;

    const records = Array.isArray(opts.rawRecords) ? opts.rawRecords : extractRawRecords(rawText);
    const senderMap = new Map();
    const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
    const messages = [];
    let filteredBackdatedCount = 0;
    let filteredOtherSendersCount = 0;
    let filteredByDateCount = 0;

    for (const r of records) {
      if (dropBackdatedBlocks && r.isBackdated) {
        filteredBackdatedCount++;
        continue;
      }
      if (allowedSet && !allowedSet.has(r.sender)) {
        filteredOtherSendersCount++;
        continue;
      }
      const tsMs = r.ts.getTime();
      if ((startMs !== null && tsMs < startMs) || (endMs !== null && tsMs > endMs)) {
        filteredByDateCount++;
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
        isQuestion: !r.isMedia && isQuestionText(r.content),
        wordCount: words.length,
        charCount: r.content.length
      });
    }

    messages.sort((a, b) => a.timestamp - b.timestamp);
    const participants = Array.from(new Set(messages.map((m) => m.sender))).sort();
    return {
      messages,
      participants,
      anonymize,
      senderMap: anonymize ? Object.fromEntries(senderMap.entries()) : {},
      filterStats: {
        filteredBackdatedCount,
        filteredOtherSendersCount,
        filteredByDateCount,
        totalFiltered: filteredBackdatedCount + filteredOtherSendersCount
      }
    };
  }

  function formatEvidenceTimestamp(ts) {
    if (!(ts instanceof Date) || Number.isNaN(ts.getTime())) return "";
    const months = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
    const d = String(ts.getDate()).padStart(2, "0");
    const m = months[ts.getMonth()];
    const y = ts.getFullYear();
    const hh = String(ts.getHours()).padStart(2, "0");
    const mm = String(ts.getMinutes()).padStart(2, "0");
    return `${d} ${m} ${y}, ${hh}.${mm}`;
  }

  function redactSnippet(text, parsed) {
    if (!parsed || !parsed.anonymize) return text;
    let out = String(text || "");
    const map = parsed.senderMap || {};
    const names = Object.keys(map).filter(Boolean).sort((a, b) => b.length - a.length);
    if (names.length) {
      const escaped = names.map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
      const nameRe = new RegExp(escaped.join("|"), "gi");
      const lowerMap = Object.fromEntries(names.map((n) => [n.toLowerCase(), map[n]]));
      out = out.replace(nameRe, (m) => lowerMap[m.toLowerCase()] || "[PESERTA]");
    }
    out = out.replace(/\b[\w.+-]+@[\w-]+\.[\w.-]+\b/g, "[EMAIL]");
    out = out.replace(/(?<!\d)(?:\+?\d[\d\s-]{7,15}\d)(?!\d)/g, "[NOMOR]");
    return out;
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
    const rawNeg = countUnnegated(NEG_WORDS_RE) + (text.match(NEG_EMOJI_RE) || []).length;
    const dramatic = (text.match(DRAMATIC_EMOJI_RE) || []).length;
    const neg = rawNeg > 0 ? rawNeg + dramatic : 0;
    return { pos, neg, dramatic };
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
      let pos = 0, neg = 0, neu = 0, externalStress = 0, dramaticPlayful = 0;
      const sentiments = [];
      for (const m of textMsgs) {
        const s = countLexicalSentiment(m.content);
        if (s.pos > s.neg) {
          pos++;
          sentiments.push(1);
        } else if (s.neg > s.pos) {
          const isCasualSwear = CASUAL_EXCLAMATION_RE.test(m.content) && (HUMOR_RE.test(m.content) || AFFECTION_RE.test(m.content)) && !RELATIONAL_YOU_RE.test(m.content);
          const isExternalCurhat = EXTERNAL_STRESSOR_RE.test(m.content) && !RELATIONAL_YOU_RE.test(m.content);
          if (isCasualSwear) {
            dramaticPlayful++;
            neu++;
            sentiments.push(0);
          } else if (isExternalCurhat) {
            externalStress++;
            neu++;
            sentiments.push(0);
          } else {
            neg++;
            sentiments.push(-1);
          }
        } else {
          if (s.dramatic > 0) dramaticPlayful++;
          neu++;
          sentiments.push(0);
        }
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
                timestamp: formatEvidenceTimestamp(textMsgs[startIdx].timestamp),
                snippet: redactSnippet(textMsgs[startIdx].content.slice(0, 120), parsed),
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

      // Time-of-day mood windows & repair initiator & tense topic words
      const repairBySender = {};
      for (const p of participants) repairBySender[p] = 0;
      const windows = {
        "Pagi (05-11)": { warm: 0, tense: 0 },
        "Siang (11-15)": { warm: 0, tense: 0 },
        "Sore (15-18)": { warm: 0, tense: 0 },
        "Malam (18-23)": { warm: 0, tense: 0 },
        "Larut Malam (23-05)": { warm: 0, tense: 0 }
      };
      const stopWords = new Set(["yang","dan","di","ke","dari","ini","itu","aku","kamu","kita","gue","lu","ya","ga","gak","nggak","enggak","yg","nya","aja","kok","sih","deh","nih","dong","tapi","kalau","kalo","udah","lagi","sama","buat","untuk","juga","ada","bisa","mau","tau","tahu","apa","kenapa","banget","gitu","jadi","atau","kaya","kayak","emang","bukan","tidak","cuma","terus","malah","padahal","https","http","www","com","the","and","you","for","that","with","not","have","are"]);
      const tenseWordCounts = new Map();
      for (let idx = 0; idx < textMsgs.length; idx++) {
        const m = textMsgs[idx];
        const hr = m.timestamp.getHours();
        const win = hr >= 5 && hr < 11 ? "Pagi (05-11)" : hr >= 11 && hr < 15 ? "Siang (11-15)" : hr >= 15 && hr < 18 ? "Sore (15-18)" : hr >= 18 && hr < 23 ? "Malam (18-23)" : "Larut Malam (23-05)";
        if (sentiments[idx] === 1) windows[win].warm++;
        if (sentiments[idx] === -1) {
          windows[win].tense++;
          const noUrls = m.content.toLowerCase().replace(/https?:\/\/\S+/g, "");
          const toks = noUrls.match(/[a-z]{4,}/g) || [];
          for (const t of toks) {
            if (!stopWords.has(t)) tenseWordCounts.set(t, (tenseWordCounts.get(t) || 0) + 1);
          }
        }
        if (sentiments[idx] >= 0 && REPAIR_RE.test(m.content)) {
          repairBySender[m.sender] = (repairBySender[m.sender] || 0) + 1;
        }
      }
      const peakWarmEntry = Object.entries(windows).sort((a, b) => b[1].warm - a[1].warm)[0];
      const peakTenseEntry = Object.entries(windows).sort((a, b) => b[1].tense - a[1].tense)[0];
      const peakWarmWindow = peakWarmEntry && peakWarmEntry[1].warm > 0 ? peakWarmEntry[0] : null;
      const peakTenseWindow = peakTenseEntry && peakTenseEntry[1].tense > 0 ? peakTenseEntry[0] : null;
      const topTenseWords = Array.from(tenseWordCounts.entries()).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([w]) => w);
      const sortedRep = Object.entries(repairBySender).sort((a, b) => b[1] - a[1]);
      const topApologizer = sortedRep.length >= 2 && sortedRep[0][1] > sortedRep[1][1] ? sortedRep[0][0] : null;

      const tone = (neg === 0 || ratio >= 5) ? "good" : ratio >= 2 ? "warm" : "caution";
      let extraStory = "";
      if (peakWarmWindow && peakTenseWindow) {
        extraStory += ` Obrolan kalian paling sering adem di waktu ${peakWarmWindow}, sementara momen tegang paling sering muncul di jam ${peakTenseWindow}.`;
      } else if (peakWarmWindow) {
        extraStory += ` Suasana paling hangat sering muncul di waktu ${peakWarmWindow}.`;
      }
      if (topApologizer) {
        extraStory += ` Soal nurunin gengsi buat minta maaf duluan, ${topApologizer} tercatat lebih sering memulai duluan (${repairBySender[topApologizer]}x).`;
      }
      if (topTenseWords.length >= 2) {
        extraStory += ` Kata yang sering ikut muncul pas lagi kesel antara lain: ${topTenseWords.join(", ")}.`;
      }
      if (externalStress > 0 || dramaticPlayful > 0) {
        const partsCtx = [];
        if (externalStress > 0) partsCtx.push(`${externalStress} curhat fisik/kesibukan luar`);
        if (dramaticPlayful > 0) partsCtx.push(`${dramaticPlayful} ekspresi dramatis/bercanda (seperti 😭 atau candaan)`);
        extraStory += ` Supaya nggak salah baca situasi, sistem memisahkan ${partsCtx.join(" dan ")} dari hitungan gesekan relasional (${neg} pesan).`;
      }

      const insightText = neg === 0 && pos > 0
        ? `Ada ${pos} pesan bernada hangat di obrolan kalian tanpa satu pun penanda ketegangan yang nyangkut. Kalian kelihatan nyaman menikmati obrolan ringan sehari-hari tanpa banyak gesekan.${extraStory}`
        : `Bayangin obrolan kalian seperti tabungan kecil: setiap 1 momen yang agak tegang diimbangi sekitar ${ratio} momen hangat (${pos} positif vs ${neg} negatif). ` +
          (totalEps > 0
            ? `Dari ${totalEps} momen pas suasana sempat memanas, ${repairRate}% di antaranya langsung disusul langkah buat baikan—tanda kalian sama-sama nggak betah lama-lama diem-dieman.`
            : `Serunya, nggak ada rangkaian konflik panjang yang kebaca di sini; kalau pun ada kesel sesekali, biasanya cepat reda.`) + extraStory;
      byKey.conflict_repair_ratio = wrap(
        "conflict_repair_ratio",
        { positive_messages: pos, negative_messages: neg, neutral_messages: neu, relational_friction_messages: neg, external_stress_messages: externalStress, dramatic_playful_messages: dramaticPlayful, positive_negative_ratio: ratio, conflict_episodes_count: totalEps, repair_attempt_rate_pct: repairRate, post_conflict_rebound_rate_pct: reboundRate, peak_warm_window: peakWarmWindow, peak_tense_window: peakTenseWindow, top_tense_words: topTenseWords, repair_by_sender: repairBySender },
        neg === 0 ? (pos > 0 ? "Adem (0 tegang)" : "0 : 0") : `${ratio} : 1`,
        "Rasio Hangat vs Tegang",
        tone,
        insightText,
        "Riset Gottman nemuin kalau hubungan yang awet biasanya punya 'tabungan' momen hangat sekitar 5:1. Waktu lagi beda pendapat, hal kecil apa yang biasanya paling cepat bikin suasana kalian mencair lagi?",
        evidence
      );
    }

    if (selectedKeys.includes("linguistic_style_matching")) {
      const cats = {
        personal_pronouns: new Set(["aku","ak","aq","sy","saya","gue","gw","kamu","km","kmu","kau","lu","lo","kita","kami","mereka","mrk","dia","dy","kln","i","me","my","you","your","we","our","they"]),
        impersonal_pronouns: new Set(["ini","ni","itu","tu","yang","yg","apa","siapa","it","that","this","what","which"]),
        prepositions: new Set(["di","ke","dari","dr","untuk","utk","buat","bt","pada","pd","sama","sm","ama","dengan","tentang","in","on","at","to","for","from","with","about"]),
        conjunctions: new Set(["dan","atau","tapi","tp","tetapi","karena","krn","soalnya","slnya","kalau","kalo","klo","kl","jadi","jd","terus","trs","trus","and","or","but","because","so","if"]),
        negations: new Set(["tidak","tdk","tak","ga","gak","gk","ngga","nggak","enggak","bukan","jangan","jgn","belum","blm","no","not","never","dont","don't"]),
        quantifiers_adverbs: new Set(["banget","bgt","sangat","sekali","semua","banyak","sedikit","cuma","hanya","lagi","lg","masih","sudah","udah","udh","uda","dh","juga","jg","aja","aj","dlu","skrg","nnti","very","really","too","all","some","just"])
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
          ? `Tanpa sadar, dua orang yang beneran nyimak sering menyamakan kata-kata kecil—dari 'aku-kamu', 'tapi', sampai 'banget'. Skor keselarasan kalian tembus ${Math.round(overall * 100)}%, semacam frekuensi tak terlihat yang bikin obrolan terasa mengalir.`
          : overall >= 0.70
          ? `Skor keselarasan gaya bahasa kalian ada di ${Math.round(overall * 100)}%. Ritme kata-kata kecil kalian cukup sejalan, sambil tetap menyisakan ciri khas gaya ngetik masing-masing.`
          : `Skor keselarasan gaya bahasa kalian di angka ${Math.round(overall * 100)}%. Gaya ngetik kalian cukup kontras—misalnya satu orang suka bercerita panjang, satunya lagi ringkas—dan itu wajar banget karena kebiasaan ngetik tiap orang memang beda.`;
        byKey.linguistic_style_matching = wrap(
          "linguistic_style_matching",
          { available: true, overall_lsm: overall, category_scores: catScores },
          `${Math.round(overall * 100)}%`,
          `Skor LSM (${overall.toFixed(2)})`,
          tone,
          descLevel,
          "Sinkronisasi bahasa muncul saat dua orang sama-sama hadir menyimak. Kebiasaan ngetik atau kata apa yang tanpa sadar paling sering ketularan dari pasanganmu?"
        );
      }
    }

    if (selectedKeys.includes("responsiveness_closeness")) {
      let bids = 0, turned = 0, capBids = 0, capCelebrated = 0;
      const evidence = [];
      for (let i = 0; i < textMsgs.length; i++) {
        const m = textMsgs[i];
        if (CAPITALIZATION_RE.test(m.content)) {
          capBids++;
          for (let j = i + 1; j < Math.min(i + 8, textMsgs.length); j++) {
            if (textMsgs[j].sender !== m.sender) {
              const gapHrs = (textMsgs[j].timestamp - m.timestamp) / 3600000;
              if (gapHrs <= 6 && (CELEBRATION_RE.test(textMsgs[j].content) || (textMsgs[j].wordCount >= 4 && !LOW_EFFORT_RE.test(textMsgs[j].content.trim())))) {
                capCelebrated++;
              }
              break;
            }
          }
        }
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
          else if (evidence.length < 5 && DISCLOSURE_RE.test(m.content)) {
            evidence.push({ sender: m.sender, timestamp: formatEvidenceTimestamp(m.timestamp), snippet: redactSnippet(m.content.slice(0, 120), parsed) });
          }
        }
      }
      const pct = bids > 0 ? +(turned / bids * 100).toFixed(1) : 0;
      const capPct = capBids > 0 ? +(capCelebrated / capBids * 100).toFixed(1) : null;
      const tone = pct >= 75 ? "good" : pct >= 50 ? "warm" : "caution";
      const capStory = capBids > 0
        ? ` Selain itu, saat salah satu berbagi kabar baik atau pencapaian (${capBids}x), ${capPct}% langsung dirayakan balik dengan antusias.`
        : "";
      byKey.responsiveness_closeness = wrap(
        "responsiveness_closeness",
        { total_bids: bids, total_turned_toward: turned, overall_responsiveness_pct: pct, capitalization_bids: capBids, capitalization_celebrated: capCelebrated, capitalization_rate_pct: capPct },
        `${pct}%`,
        "Merespons Cerita & Tanya",
        tone,
        (bids > 0
          ? `Bukan cuma soal 'udah makan belum?', tapi saat salah satu mulai cerita isi kepala atau lempar pertanyaan (${bids}x), ${turned} di antaranya (${pct}%) langsung disambut dengan balasan yang utuh dan nyambung.`
          : "Belum banyak momen curhat emosi atau pertanyaan pribadi yang kebaca di potongan chat ini. Bisa jadi kalian lebih sering bahas hal teknis di chat atau langsung ngobrol lewat telepon.") + capStory,
        "Riset di Asia Tenggara (De Netto et al., 2026) nunjukin kalau ikut ngerayain kabar baik pasangan sama pentingnya dengan nemenin pas lagi susah. Kapan terakhir kali kalian ngerayain kemenangan kecil bareng?",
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
        `Setiap hubungan punya musimnya sendiri—ada bulan yang ringan dan penuh tawa, ada juga bulan yang penuh ujian. Grafik di bawah memetakan naik-turun suasana kalian sepanjang ${monthly.length} bulan.`,
        "Coba lihat grafik di bawah bareng pasangan: di bulan mana kalian merasa paling dekat, dan apa yang waktu itu bikin obrolan terasa lebih ringan?"
      );
    }

    if (selectedKeys.includes("validation_seeking")) {
      const counts = {};
      let total = 0;
      const evidence = [];
      for (const p of participants) counts[p] = 0;
      for (const m of textMsgs) {
        if (VALIDATION_RES.some((re) => re.test(m.content))) {
          counts[m.sender] = (counts[m.sender] || 0) + 1;
          total++;
          if (evidence.length < 5) {
            evidence.push({
              sender: m.sender,
              timestamp: formatEvidenceTimestamp(m.timestamp),
              snippet: redactSnippet(m.content.slice(0, 120), parsed)
            });
          }
        }
      }
      byKey.validation_seeking = wrap(
        "validation_seeking",
        { total_validation_messages: total, per_sender: counts },
        `${total}x`,
        "Permintaan Kepastian",
        total <= 3 ? "good" : "warm",
        total > 0
          ? `Kadang di tengah hari yang capek atau jarak yang jauh, muncul ${total} pesan yang diam-diam minta kepastian rasa aman. Sesekali butuh ditenangin lewat chat itu manusiawi banget, bukan tanda lemah.`
          : "Nggak muncul pola pertanyaan berulang yang minta kepastian perasaan. Kalian kelihatan cukup tenang dan yakin satu sama lain.",
        "Kalau rasa cemas itu lagi muncul, hal sederhana apa dari pasangan yang biasanya paling cepat bikin hati tenang?",
        evidence
      );
    }

    if (selectedKeys.includes("initiation_balance")) {
      const init = {};
      for (const p of participants) init[p] = 0;
      for (let i = 1; i < messages.length; i++) {
        const gapHrs = (messages[i].timestamp - messages[i - 1].timestamp) / 3600000;
        if (gapHrs >= 4) init[messages[i].sender] = (init[messages[i].sender] || 0) + 1;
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
          ? `Setelah jeda hening minimal 4 jam—misalnya habis tidur atau sibuk seharian—pembuka obrolan tercatat: ${summary}. Sering kali ritme ini cuma mengikuti jam kerja atau jadwal bangun tidur yang beda.`
          : "Belum ada jeda panjang (>= 4 jam) di file chat ini, jadi kelihatan kalian hampir terus terhubung sepanjang waktu.",
        "Kalau salah satu lebih sering nyapa duluan, apakah itu soal jadwal yang beda atau ada yang lagi nunggu disapa lebih dulu?"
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
        parts.length
          ? `${parts.join(", ")}. Angka median nunjukin ritme kalian pas lagi aktif ngobrol berdua, sementara rata-rata ikut nampung jeda pas lagi sibuk atau istirahat.`
          : "Data waktu balas belum cukup untuk dihitung.",
        "Apakah kalian berdua udah sama-sama nyaman dengan ekspektasi jam balas sekarang, terutama pas lagi jam sibuk?"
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
      byKey.message_length = wrap(
        "message_length",
        stats,
        `${textMsgs.length}`,
        "Pesan Teks",
        "neutral",
        `Ada yang suka merangkum cerita dalam satu paragraf utuh, ada juga yang lebih nyaman memecahnya jadi beberapa chat singkat (${parts.join(", ")}).`,
        "Gaya ngetik panjang vs pendek cuma soal kebiasaan—mana yang paling bikin kamu merasa didengerin saat lagi cerita?"
      );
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
      byKey.question_patterns = wrap(
        "question_patterns",
        stats,
        `${sumQ}`,
        "Total Pertanyaan",
        "neutral",
        `Rasa ingin tahu adalah cara paling sederhana buat bilang 'aku masih tertarik sama harimu'. Di sini tercatat ${parts.join(" dan ")}.`,
        "Selain tanya rutinitas harian, pertanyaan kecil apa yang paling pengen kamu denger dari pasangan minggu ini?"
      );
    }

    if (selectedKeys.includes("repetition_patterns")) {
      const kw = {
        maaf: /(?<!\w)(?:maaf|maap|sorry)(?!\w)/g,
        ya_udah: /(?<!\w)(?:ya\s+udah|yaudah|ok\s+deh)(?!\w)/g,
        sibuk: /(?<!\w)(?:sibuk|bz)(?!\w)/g
      };
      const stats = {};
      let sumR = 0;
      for (const p of participants) {
        const joined = textMsgs
          .filter((m) => m.sender === p)
          .map((m) => m.content.replace(/https?:\/\/\S+/gi, "").toLowerCase())
          .join(" ");
        stats[p] = {};
        for (const [k, re] of Object.entries(kw)) {
          const matches = joined.match(re);
          const c = matches ? matches.length : 0;
          stats[p][k] = c;
          sumR += c;
        }
      }
      byKey.repetition_patterns = wrap(
        "repetition_patterns",
        stats,
        `${sumR}x`,
        "Frasa Berulang",
        "neutral",
        `Kata-kata yang terus berulang—seperti minta maaf, 'yaudah', atau kabar sibuk (${sumR}x)—sering jadi jejak suasana hati yang nggak sempat terucap panjang.`,
        "Kalau kata 'yaudah' muncul berkali-kali pas lagi bahas sesuatu, kira-kira ada hal apa yang sebenarnya masih mengganjal tapi belum sempat diobrolin?"
      );
    }

    if (selectedKeys.includes("double_text")) {
      const waitFollowup = {};
      const burstSeqs = {};
      let sumWait = 0, sumBurst = 0;
      const evidence = [];
      for (const p of participants) { waitFollowup[p] = 0; burstSeqs[p] = 0; }
      let seqStart = 0;
      for (let i = 1; i <= messages.length; i++) {
        const sameSender = i < messages.length && messages[i].sender === messages[seqStart].sender;
        const gapMins = sameSender ? (messages[i].timestamp - messages[i - 1].timestamp) / 60000 : -1;
        if (!sameSender || gapMins < 0 || gapMins >= 180) {
          if (i - seqStart >= 2) {
            let maxGap = 0;
            for (let k = seqStart + 1; k < i; k++) {
              const g = (messages[k].timestamp - messages[k - 1].timestamp) / 60000;
              if (g > maxGap) maxGap = g;
            }
            const s = messages[seqStart].sender;
            if (maxGap >= 5) {
              waitFollowup[s] = (waitFollowup[s] || 0) + 1;
              sumWait++;
              if (evidence.length < 5) {
                const firstMsg = messages[seqStart];
                evidence.push({
                  sender: s,
                  timestamp: formatEvidenceTimestamp(firstMsg.timestamp),
                  snippet: redactSnippet(`${firstMsg.content.slice(0, 100)} (${i - seqStart} pesan, jeda ${Math.round(maxGap)} mnt)`, parsed)
                });
              }
            } else {
              burstSeqs[s] = (burstSeqs[s] || 0) + 1;
              sumBurst++;
            }
          }
          seqStart = i;
        }
      }
      const waitParts = participants.map((p) => `${p} ${waitFollowup[p]}x`).join(" · ");
      byKey.double_text = wrap(
        "double_text",
        { wait_followup: waitFollowup, burst_sequences: burstSeqs, total_wait_followup: sumWait, total_burst_sequences: sumBurst },
        `${sumWait}x`,
        "Susulan (Jeda >= 5 mnt)",
        "neutral",
        `Mengirim chat susulan setelah menunggu minimal 5 menit tanpa balasan tercatat: ${waitParts} (di luar ${sumBurst} rangkaian bubble ketik cepat < 5 menit yang memang gaya ngetik biasa).`,
        "Waktu nggak bisa langsung balas, sinyal singkat seperti apa yang paling bikin kalian sama-sama tenang?",
        evidence
      );
    }

    if (selectedKeys.includes("relationship_stage")) {
      const label = participants.length === 2 ? "Percakapan Berdua" : `${participants.length} Peserta`;
      byKey.relationship_stage = wrap(
        "relationship_stage",
        { participants_count: participants.length, total_messages: messages.length, label },
        `${messages.length}`,
        "Total Pesan Terbaca",
        "neutral",
        `Analisis ini merangkum ${messages.length} pesan dalam ${label.toLowerCase()}. Ingat ya, angka-angka di sini cuma cermin ringan buat bahan ngobrol bareng, bukan nilai rapor atau vonis hubungan kalian.`,
        "Jadikan hasil ini pembuka obrolan yang hangat dan santai bareng pasangan, bukan alat buat nyalahin siapa-siapa."
      );
    }

    if (selectedKeys.includes("demand_withdraw_dry_text")) {
      const dryCounts = {};
      const totCounts = {};
      for (const p of participants) { dryCounts[p] = 0; totCounts[p] = 0; }
      for (const m of textMsgs) {
        totCounts[m.sender] = (totCounts[m.sender] || 0) + 1;
        if (DRY_TEXT_RE.test(m.content.trim())) dryCounts[m.sender] = (dryCounts[m.sender] || 0) + 1;
      }
      let dwEpisodes = 0;
      const evidence = [];
      let i = 0;
      while (i < textMsgs.length - 1) {
        let j = i;
        let hasPush = false;
        while (j < textMsgs.length && textMsgs[j].sender === textMsgs[i].sender) {
          const s = countLexicalSentiment(textMsgs[j].content);
          if (textMsgs[j].isQuestion || s.neg > 0) hasPush = true;
          j++;
        }
        if (j - i >= 2 && hasPush && j < textMsgs.length) {
          const nxt = textMsgs[j];
          const gapHrs = (nxt.timestamp - textMsgs[j - 1].timestamp) / 3600000;
          if (DRY_TEXT_RE.test(nxt.content.trim()) || gapHrs >= 4) {
            dwEpisodes++;
            if (evidence.length < 5) {
              evidence.push({
                sender: textMsgs[i].sender,
                timestamp: formatEvidenceTimestamp(textMsgs[i].timestamp),
                snippet: redactSnippet(`${textMsgs[i].content.slice(0, 80)} -> dibalas ${nxt.sender}: "${nxt.content.slice(0, 30)}"`, parsed)
              });
            }
          }
        }
        i = j > i ? j : i + 1;
      }
      const totalDry = Object.values(dryCounts).reduce((a, b) => a + b, 0);
      const dryPct = +(totalDry / Math.max(textMsgs.length, 1) * 100).toFixed(1);
      const dryParts = participants.map((p) => `${p} ${dryCounts[p]}x`).join(", ");
      const tone = dryPct <= 10 && dwEpisodes <= 3 ? "good" : dryPct <= 22 ? "warm" : "caution";
      byKey.demand_withdraw_dry_text = wrap(
        "demand_withdraw_dry_text",
        { total_dry_texts: totalDry, overall_dry_text_pct: dryPct, demand_withdraw_episodes: dwEpisodes, per_sender: dryCounts },
        `${dryPct}%`,
        "Porsi Dry Text",
        tone,
        `Sekitar ${dryPct}% balasan di sini berupa pesan super singkat seperti 'y', 'oh', atau 'ok' (${dryParts}), ditambah ${dwEpisodes} momen kejar-tarik.`,
        "Saat energi sosial lagi habis, kalimat jujur pendek apa yang bisa kalian sepakati (misalnya 'aku lagi capek, bahas nanti ya') supaya nggak ada yang salah sangka?",
        evidence
      );
    }

    if (selectedKeys.includes("shared_humor_affection")) {
      let humorMsgs = 0, affMsgs = 0, reciprocal = 0;
      const evidence = [];
      for (let i = 0; i < textMsgs.length; i++) {
        const m = textMsgs[i];
        if (HUMOR_RE.test(m.content)) {
          humorMsgs++;
          for (let j = i + 1; j < Math.min(i + 4, textMsgs.length); j++) {
            if (textMsgs[j].sender !== m.sender && HUMOR_RE.test(textMsgs[j].content)) {
              reciprocal++;
              if (evidence.length < 5) {
                evidence.push({
                  sender: m.sender,
                  timestamp: formatEvidenceTimestamp(m.timestamp),
                  snippet: redactSnippet(m.content.slice(0, 120), parsed)
                });
              }
              break;
            }
          }
        }
        if (AFFECTION_RE.test(m.content)) affMsgs++;
      }
      const humorPct = +(humorMsgs / Math.max(textMsgs.length, 1) * 100).toFixed(1);
      const tone = reciprocal >= 5 || humorPct >= 8 ? "good" : "warm";
      byKey.shared_humor_affection = wrap(
        "shared_humor_affection",
        { humor_messages: humorMsgs, humor_pct: humorPct, reciprocal_laughter_count: reciprocal, affection_messages: affMsgs },
        `${reciprocal}x`,
        "Tawa Berbalas",
        tone,
        `Di sela obrolan harian, kalian punya ${humorMsgs} pesan bercanda (${humorPct}%), ${reciprocal} momen tawa yang langsung disambut balik, plus ${affMsgs} ungkapan hangat.`,
        "Meta-analisis Hall (2017) nemuin kalau tawa bersama adalah penjaga kepuasan hubungan paling kuat. Lelucon receh atau panggilan sayang apa yang paling khas 'kalian banget'?",
        evidence
      );
    }

    return selectedKeys.filter((k) => byKey[k]).map((k) => byKey[k]);
  }

  function buildSocialSummary(summary, results) {
    const byKey = Object.fromEntries(results.map((r) => [r.key, r]));
    const conflict = byKey.conflict_repair_ratio && byKey.conflict_repair_ratio.findings;
    const lsm = byKey.linguistic_style_matching && byKey.linguistic_style_matching.findings;
    const resp = byKey.responsiveness_closeness && byKey.responsiveness_closeness.findings;
    const humor = byKey.shared_humor_affection && byKey.shared_humor_affection.findings;
    const dw = byKey.demand_withdraw_dry_text && byKey.demand_withdraw_dry_text.findings;
    const dt = byKey.double_text && byKey.double_text.findings;
    const rt = byKey.response_time;
    const rtVals = rt && rt.findings ? Object.values(rt.findings) : [];
    const isFastReply = rtVals.length > 0 && rtVals.every((v) => Number(v.median_minutes || 0) <= 2);

    let archetype = "Partner Cerita Paling Konsisten";
    let subtitle = "Punya ritme obrolan sendiri yang pelan-pelan tumbuh bareng waktu dan rutinitas harian.";
    if (humor && humor.reciprocal_laughter_count >= 10 && conflict && conflict.positive_negative_ratio >= 3) {
      archetype = "Grup Komedi Berdua";
      subtitle = "Apa aja diketik, ujung-ujungnya tetap ketawa bareng. Tabungan momen hangat kalian jauh di atas tegangnya.";
    } else if (lsm && lsm.overall_lsm >= 0.85 && conflict && conflict.positive_negative_ratio >= 4) {
      archetype = "Satu Otak, Dua HP";
      subtitle = "Tanpa janjian, pilihan kata dan ritme ngetik kalian nyambung terus—kayak ngobrol sama versi lain diri sendiri.";
    } else if (conflict && conflict.repair_attempt_rate_pct !== null && conflict.repair_attempt_rate_pct >= 65) {
      archetype = "Berantem Bentar, Baikan Secepat Kilat";
      subtitle = "Boleh sesekali beda pendapat, tapi nggak betah lama-lama diem-dieman—selalu ada yang cepat mencairkan suasana.";
    } else if (conflict && conflict.peak_warm_window && conflict.peak_warm_window.includes("Larut")) {
      archetype = "Penghuni Jam Larut Malam";
      subtitle = "Dunia udah tidur, tapi obrolan kalian baru mulai seru-serunya. Jam larut malam jadi ruang cerita paling jujur.";
    } else if (isFastReply && resp && resp.overall_responsiveness_pct >= 75) {
      archetype = "Tim Fast-Reply Tanpa Gengsi";
      subtitle = "Sekali bunyi notifikasi, langsung sahut-sahutan. Nggak pake drama nunggu lama atau sok jual mahal.";
    } else if (resp && resp.overall_responsiveness_pct >= 80) {
      archetype = "Safe Space Paling Nyaman";
      subtitle = "Cerita sekecil apa pun selalu disambut utuh. Obrolan kalian bukan cuma basa-basi, tapi tempat pulang paling aman.";
    } else if (dt && dt.total_burst_sequences >= 200) {
      archetype = "Tim Spam Bubble Sejati";
      subtitle = "Chat kalian jalan kayak ngobrol langsung—nyambung lewat rentetan bubble cepat tanpa nunggu satu paragraf kelar.";
    } else if (lsm && lsm.overall_lsm >= 0.8) {
      archetype = "Satu Frekuensi Tanpa Briefing";
      subtitle = "Ritme kata-kata kecil kalian mirip banget, tanda dua orang yang beneran nyimak setiap detail cerita.";
    } else if (dw && dw.overall_dry_text_pct >= 15) {
      archetype = "Hemat Energi, Tapi Tetap Ada";
      subtitle = "Nggak selalu banyak kata di layar, kadang cukup 'ok' atau 'sip' buat bilang aku masih di sini.";
    }

    const highlights = [];
    if (conflict) highlights.push({ label: "Rasio Hangat", value: conflict.negative_messages === 0 ? (conflict.positive_messages > 0 ? "Adem" : "0 : 0") : `${conflict.positive_negative_ratio} : 1` });
    if (lsm && lsm.available) highlights.push({ label: "Sefrekuensi", value: `${Math.round(lsm.overall_lsm * 100)}%` });
    if (humor) highlights.push({ label: "Ketawa Bareng", value: `${humor.reciprocal_laughter_count}x` });
    if (resp) highlights.push({ label: "Responsif Cerita", value: `${resp.overall_responsiveness_pct}%` });
    if (dw && highlights.length < 4) highlights.push({ label: "Porsi Dry Text", value: `${dw.overall_dry_text_pct}%` });
    if (rt && highlights.length < 4) highlights.push({ label: "Kecepatan Nyaut", value: rt.headline_metric });
    if (highlights.length < 2) {
      highlights.push({ label: "Total Pesan", value: String(summary.total_messages || 0) });
      highlights.push({ label: "Periode", value: summary.period || "-" });
    }

    let funFact = "";
    if (conflict && conflict.dramatic_playful_messages >= 20) {
      funFact = `Plot twist: ${conflict.dramatic_playful_messages} pesan pakai 😭 ternyata cuma ekspresi dramatis/bercanda.`;
    } else if (conflict && conflict.peak_warm_window) {
      funFact = `Jam favorit ngobrol hangat: ${conflict.peak_warm_window}.`;
    } else if (dt && dt.total_wait_followup > 0) {
      funFact = `Ada ${dt.total_wait_followup}x pesan susulan setelah nunggu balasan ≥ 5 menit.`;
    }

    const prompts = [];
    if (conflict && conflict.peak_tense_window) {
      prompts.push(`Menurut data chat, momen tegang paling sering muncul di jam ${conflict.peak_tense_window}. Bener nggak sih biasanya pas lagi capek di jam segitu?`);
    }
    if (conflict && conflict.repair_by_sender) {
      const topRep = Object.entries(conflict.repair_by_sender).sort((a, b) => b[1] - a[1])[0];
      if (topRep && topRep[1] > 0) {
        prompts.push("Kalau lagi beda pendapat, biasanya siapa yang paling cepet nurunin gengsi buat ngajak baikan duluan?");
      }
    }
    if (lsm && lsm.available) {
      prompts.push(`Skor sefrekuensi gaya bahasa kalian ${Math.round(lsm.overall_lsm * 100)}%. Kata atau kebiasaan ngetik apa yang paling sering ketularan dari pasanganmu?`);
    }
    prompts.push("Dari semua fase chat kalian, bulan atau momen mana yang paling bikin kangen kalau diinget lagi?");

    return {
      archetype,
      subtitle,
      funFact,
      period: summary.period || "",
      totalMessages: summary.total_messages || 0,
      highlights: highlights.slice(0, 4),
      prompts: prompts.slice(0, 4)
    };
  }

  global.ChatAnalyzerWeb = {
    VARIABLE_CATALOG,
    extractRawRecords,
    inspectParticipants,
    parseWhatsAppText,
    analyzeSelected,
    buildSocialSummary
  };
})(window);
