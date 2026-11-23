"""Core deterministic and heuristic chat communication analyzer."""

from collections import defaultdict
import re
from typing import Dict, List, Optional, Sequence

from ..models import AnalysisKey, AnalysisResult, Message
from .classifier import RelationshipClassifier, _resolve_segmentation
from .segmentation import SegmentationConfig, SegmentationResult


def _format_gap_minutes(minutes: float) -> str:
    return str(int(minutes)) if float(minutes).is_integer() else f"{minutes:g}"


class ChatAnalyzer:
    """Analisis pola komunikasi tanpa coupling langsung ke research layer."""

    def __init__(
        self,
        messages: List[Message],
        participants: set,
        *,
        all_messages: Optional[Sequence[Message]] = None,
        segmentation_config: Optional[SegmentationConfig] = None,
        segmentation_result: Optional[SegmentationResult] = None,
    ):
        self.messages = messages
        self.participants = sorted(set(participants))
        self.segmentation_result, self.segmentation_input_scope = _resolve_segmentation(
            messages,
            all_messages=all_messages,
            segmentation_config=segmentation_config,
            segmentation_result=segmentation_result,
        )
        self.sender_stats = self._compute_sender_stats()
        self.relationship_classifier = RelationshipClassifier(
            messages,
            self.participants,
            all_messages=all_messages,
            segmentation_config=segmentation_config,
            segmentation_result=self.segmentation_result,
        )

    def _compute_sender_stats(self) -> Dict[str, Dict]:
        stats = defaultdict(lambda: {
            'count': 0, 'words': 0, 'chars': 0, 'questions': 0,
            'first_message': None, 'last_message': None,
            'response_times': [], 'initiations': 0
        })

        for msg in self.messages:
            s = stats[msg.sender]
            s['count'] += 1
            s['words'] += msg.word_count
            s['chars'] += msg.char_count
            if msg.is_question:
                s['questions'] += 1
            if s['first_message'] is None or msg.timestamp < s['first_message']:
                s['first_message'] = msg.timestamp
            if s['last_message'] is None or msg.timestamp > s['last_message']:
                s['last_message'] = msg.timestamp

        for i in range(1, len(self.messages)):
            prev = self.messages[i-1]
            curr = self.messages[i]
            if prev.sender != curr.sender:
                delta = (curr.timestamp - prev.timestamp).total_seconds() / 60
                if delta <= 1440:
                    stats[curr.sender]['response_times'].append(delta)

        gap_openings = dict(self.segmentation_result.gap_observed_episode_openings_by_sender)
        for sender, count in gap_openings.items():
            if sender in stats:
                stats[sender]['initiations'] = count

        return dict(stats)

    def analyze_balance(self) -> AnalysisResult:
        seg = self.segmentation_result
        gap_openings = dict(seg.gap_observed_episode_openings_by_sender)
        activity_openings = dict(seg.activity_openings_by_sender)
        turn_counts = dict(seg.turn_counts_by_sender)
        transitions_sent = dict(seg.transitions_sent_by_sender)
        transitions_received = dict(seg.transitions_received_by_sender)

        episode_count = len(seg.episodes)
        left_censored_count = seg.left_censored_episode_count
        total_transitions = len(seg.transitions)
        gap_minutes = seg.config.episode_gap_minutes
        gap_str = _format_gap_minutes(gap_minutes)

        senders = sorted(
            set(self.participants)
            | set(self.sender_stats.keys())
            | set(gap_openings.keys())
            | set(activity_openings.keys())
        )
        total_gap_observed = sum(gap_openings.get(s, 0) for s in senders)
        low_sample_caveat = total_gap_observed < 5

        findings = {}
        for sender in senders:
            count = gap_openings.get(sender, 0)
            pct = round((count / total_gap_observed * 100), 1) if total_gap_observed > 0 else 0.0
            findings[sender] = {
                'gap_observed_episode_opening_count': count,
                'initiations': count,
                'percentage': pct,
                'activity_opening_count': activity_openings.get(sender, 0),
                'turn_count': turn_counts.get(sender, 0),
                'transitions_sent_count': transitions_sent.get(sender, 0),
                'transitions_received_count': transitions_received.get(sender, 0),
                'episode_count': episode_count,
                'left_censored_episode_count': left_censored_count,
                'total_speaker_transition_count': total_transitions,
                'episode_gap_minutes': gap_minutes,
                'segmentation_input_scope': self.segmentation_input_scope,
                'low_sample_caveat': low_sample_caveat,
            }

        sender_list = list(findings.keys())
        if total_gap_observed == 0:
            insight = (
                f"Tidak ada pembukaan episode teramati setelah jeda inaktivitas ≥ {gap_str} menit "
                f"(total {episode_count} episode; {left_censored_count} episode pertama bersifat left-censored)."
            )
        elif len(sender_list) == 2:
            a, b = sender_list
            diff = abs(findings[a]['percentage'] - findings[b]['percentage'])
            if diff > 30:
                insight = (
                    f"Distribusi pembukaan episode (jeda ≥ {gap_str} menit) tidak seimbang: "
                    f"{a} {findings[a]['percentage']}%, {b} {findings[b]['percentage']}% "
                    f"(selisih {diff:.0f}%, N={total_gap_observed} pembukaan teramati)."
                )
            else:
                insight = (
                    f"Distribusi pembukaan episode (jeda ≥ {gap_str} menit) cukup seimbang: "
                    f"{a} {findings[a]['percentage']}%, {b} {findings[b]['percentage']}% "
                    f"(N={total_gap_observed} pembukaan teramati)."
                )
            if low_sample_caveat:
                insight += " Catatan: jumlah sampel pembukaan episode teramati kecil (<5), sehingga persentase belum stabil."
        else:
            insight = (
                f"{len(sender_list)} peserta. Distribusi pembukaan episode (jeda ≥ {gap_str} menit, N={total_gap_observed}): "
                + ", ".join(f"{k}: {v['percentage']}%" for k, v in findings.items())
            )
            if low_sample_caveat:
                insight += " Catatan: jumlah sampel pembukaan episode teramati kecil (<5), sehingga persentase belum stabil."

        return AnalysisResult(
            key=AnalysisKey.INITIATION_BALANCE,
            name="Keseimbangan Inisiasi",
            description=(
                f"Pembukaan episode setelah jeda inaktivitas teramati (ambang {gap_str} menit; "
                "mengukur aktivitas teramati setelah jeda, bukan bukti niat inisiasi)"
            ),
            findings=findings,
            insight=insight,
            recommendation="Metrik ini menggambarkan siapa yang mengirim aktivitas pertama setelah jeda inaktivitas panjang, bukan bukti niat atau tingkat kepedulian. Pertimbangkan konteks jadwal, pekerjaan, dan komunikasi di luar chat sebelum menarik kesimpulan.",
        )

    def analyze_response_time(self) -> AnalysisResult:
        findings = {}
        for sender, s in self.sender_stats.items():
            times = s['response_times']
            if times:
                avg = sum(times) / len(times)
                median = sorted(times)[len(times)//2]
                n = len(times)
                if n > 1:
                    std = (sum((t - avg) ** 2 for t in times) / (n - 1)) ** 0.5
                    ci = round(1.96 * std / (n ** 0.5), 2)
                else:
                    ci = 0
                findings[sender] = {
                    'count': len(times),
                    'avg_minutes': round(avg, 1),
                    'median_minutes': round(median, 1),
                    'avg_hours': round(avg/60, 2),
                    'sample_size': n,
                    'confidence_interval_minutes': ci
                }
            else:
                findings[sender] = {'count': 0, 'avg_minutes': 0, 'median_minutes': 0, 'avg_hours': 0, 'sample_size': 0, 'confidence_interval_minutes': 0}

        sender_list = list(findings.keys())
        if len(sender_list) == 2:
            a, b = sender_list
            insight = f"Rata-rata respons: {a} {findings[a]['avg_minutes']:.0f} menit ({findings[a]['avg_hours']:.1f} jam, N={findings[a]['sample_size']}, CI=±{findings[a]['confidence_interval_minutes']:.1f}min), {b} {findings[b]['avg_minutes']:.0f} menit ({findings[b]['avg_hours']:.1f} jam, N={findings[b]['sample_size']}, CI=±{findings[b]['confidence_interval_minutes']:.1f}min)."
            if findings[a]['avg_hours'] > 4 and findings[b]['avg_hours'] < 1:
                insight += f" {a} merespons jauh lebih lambat (asimetri komunikasi)."
        else:
            insight = "Kecepatan respons: " + ", ".join(f"{k}: {v['avg_minutes']:.0f} menit (N={v['sample_size']})" for k, v in findings.items())

        return AnalysisResult(
            key=AnalysisKey.RESPONSE_TIME,
            name="Kecepatan Respons",
            description="Berapa lama masing-masing merespons pesan lawan (indikasi pola komunikasi, bukan diagnosis gaya attachment)",
            findings=findings,
            insight=insight,
            recommendation="Jika kamu selalu balas instan tapi lawan butuh jam, hentikan kebiasaan menunggu di layar. Balas saat kamu luang, bukan saat notifikasi datang. Asimetri response time mengindikasikan perbedaan gaya komunikasi (Coyne et al., 2017).",
        )

    def analyze_message_length(self) -> AnalysisResult:
        findings = {}
        for sender, s in self.sender_stats.items():
            if s['count'] > 0:
                avg_words = s['words'] / s['count']
                avg_chars = s['chars'] / s['count']
                findings[sender] = {
                    'total_messages': s['count'],
                    'total_words': s['words'],
                    'avg_words': round(avg_words, 1),
                    'avg_chars': round(avg_chars, 1)
                }

        sender_list = list(findings.keys())
        if not findings:
            insight = "Tidak ada pesan yang dapat dianalisis untuk panjang pesan."
        elif len(sender_list) == 2:
            a, b = sender_list
            avg_a = findings[a]['avg_words']
            avg_b = findings[b]['avg_words']
            if avg_a == 0 and avg_b == 0:
                insight = f"Kedua peserta ({a} dan {b}) memiliki rata-rata 0 kata/pesan (rasio tidak tersedia)."
            elif avg_b == 0:
                insight = f"{a} menulis {avg_a:.0f} kata/pesan, {b} 0 kata/pesan (rasio tidak terdefinisi karena rata-rata kata {b} nol)."
            elif avg_a == 0:
                insight = f"{b} menulis {avg_b:.0f} kata/pesan, {a} 0 kata/pesan (rasio tidak terdefinisi karena rata-rata kata {a} nol)."
            else:
                ratio = avg_a / avg_b
                if ratio > 3:
                    insight = f"{a} menulis {avg_a:.0f} kata/pesan, {b} hanya {avg_b:.0f} kata (ratio {ratio:.1f}x). Indikasi over-explaining atau over-sharing dari {a}."
                elif ratio < 0.33:
                    insight = f"{b} menulis {avg_b:.0f} kata/pesan, {a} hanya {avg_a:.0f} kata (ratio {1/ratio:.1f}x)."
                else:
                    insight = f"Panjang pesan seimbang: {a} {avg_a:.0f} kata, {b} {avg_b:.0f} kata."
        else:
            insight = "Panjang rata-rata: " + ", ".join(f"{k}: {v['avg_words']:.0f} kata" for k, v in findings.items())

        return AnalysisResult(
            key=AnalysisKey.MESSAGE_LENGTH,
            name="Panjang Pesan",
            description="Rata-rata jumlah kata per pesan per pengirim",
            findings=findings,
            insight=insight,
            recommendation="Pesan pendek bukan berarti tidak peduli. Pesan panjang bukan berarti lebih jujur. Cocokkan gaya: jika lawan singkat, kamu juga singkat. Jika butuh penjelasan, minta eksplisit.",
        )

    def analyze_questions(self) -> AnalysisResult:
        findings = {}
        total_questions = 0
        total_answered = 0

        for sender, s in self.sender_stats.items():
            q_count = s['questions']
            total_questions += q_count
            findings[sender] = {
                'questions_asked': q_count,
                'questions_per_message': round(q_count / s['count'], 3) if s['count'] > 0 else 0
            }

        answered = defaultdict(int)
        for i in range(len(self.messages) - 1):
            msg = self.messages[i]
            if msg.is_question:
                for j in range(i+1, min(i+10, len(self.messages))):
                    if self.messages[j].sender != msg.sender:
                        delta = (self.messages[j].timestamp - msg.timestamp).total_seconds() / 3600
                        if delta <= 24:
                            answered[msg.sender] += 1
                            total_answered += 1
                        break

        for sender in findings:
            asked = findings[sender]['questions_asked']
            ans = answered.get(sender, 0)
            findings[sender]['estimated_answered'] = ans
            findings[sender]['answer_rate'] = round(ans / asked * 100, 1) if asked > 0 else 0

        sender_list = list(findings.keys())
        if len(sender_list) == 2:
            a, b = sender_list
            insight = f"{a} bertanya {findings[a]['questions_asked']} kali ({findings[a]['answer_rate']}% terjawab), {b} {findings[b]['questions_asked']} kali ({findings[b]['answer_rate']}% terjawab)."
            if findings[a]['answer_rate'] < 50 and findings[a]['questions_asked'] > 5:
                insight += f" Banyak pertanyaan {a} tidak dijawab."
        else:
            insight = "Pertanyaan: " + ", ".join(f"{k}: {v['questions_asked']} ({v['answer_rate']}% jawab)" for k, v in findings.items())

        return AnalysisResult(
            key=AnalysisKey.QUESTION_PATTERNS,
            name="Pola Pertanyaan",
            description="Jumlah pertanyaan diajukan dan seberapa banyak yang mendapat jawaban",
            findings=findings,
            insight=insight,
            recommendation="Pertanyaan yang tidak dijawab berulang = batasan. Hentikan tanya hal yang sama. Jika butuh jawaban, tanya sekali dengan jelas: 'Aku butuh jawaban ya, bukan sekadar respons'.",
        )

    def analyze_repetition(self) -> AnalysisResult:
        pattern_keywords = {
            'maaf': ['maaf', 'maap', 'sorry'],
            'ya_udah': ['ya udah', 'yaudah', 'yah udah', 'ok deh', 'oke deh'],
            'kamu_sibuk': ['kamu sibuk', 'sibuk ya', 'lagi sibuk', 'bz ya'],
            'validasi_cinta': ['sayang kan', 'cinta kan', 'mencintaiku', 'sayangku', 'love you'],
            'nanya_kabar': ['kabar?', 'apa kabar', 'gimana kabar', 'how are you'],
            'nanya_makan': ['udah makan', 'makan belum', 'makan apa', 'dah makan'],
            'pergi': ['pergi dulu', 'gue pergi', 'aku pergi', 'bye', 'dadah'],
            'tidak_tahu': ['ga tau', 'gatau', 'idk', 'i don\'t know'],
            'biasa_aja': ['biasa aja', 'biasa saja', 'nothing special', 'biasa doang'],
        }

        findings = {}
        for sender in self.participants:
            sender_msgs = [m.content.lower() for m in self.messages if m.sender == sender]
            all_text = " ".join(sender_msgs)
            sender_counts = {}
            for cat, keywords in pattern_keywords.items():
                count = sum(all_text.count(kw) for kw in keywords)
                if count > 0:
                    sender_counts[cat] = count
            findings[sender] = sender_counts

        insights = []
        for sender, cats in findings.items():
            if cats:
                top = max(cats.items(), key=lambda x: x[1])
                cat_name = top[0].replace('_', ' ')
                insights.append(f"{sender}: '{cat_name}' {top[1]} kali")

        insight = "; ".join(insights) if insights else "Tidak ditemukan pola repetisi signifikan."

        return AnalysisResult(
            key=AnalysisKey.REPETITION_PATTERNS,
            name="Pola Repetisi",
            description="Frasa yang diulang berulang (indikasi pola emosional/komunikasi)",
            findings=findings,
            insight=insight,
            recommendation="Jika 'maaf' atau 'ya udah' muncul terus, tanya pada dirimu: 'Aku minta maaf apa? Aku setuju apa?' Frasa berulang biasanya menutupi perasaan asli yang tidak diungkapkan.",
        )

    def analyze_validation_seeking(self) -> AnalysisResult:
        validation_patterns = [
            r'(sayang|cinta|love).*?(kan\?|yah\?|right\?)',
            r'(kamu|you).*?(sayang|cinta|love).*?(aku|me|saya)',
            r'(benar|betul|ya).*?(kan|yah|right)\?',
            r'(janji|promise).*?(tidak|not).*?(pergi|leave|putus)',
            r'(percaya|trust).*?(aku|me|saya)',
            r'(penting|importan).*?(bagi|for).*?(aku|me|saya)',
        ]

        findings = {}
        for sender in self.participants:
            sender_msgs = [m.content for m in self.messages if m.sender == sender]
            count = 0
            examples = []
            for msg in sender_msgs:
                for pat in validation_patterns:
                    if re.search(pat, msg, re.IGNORECASE):
                        count += 1
                        if len(examples) < 3:
                            examples.append(msg[:100])
                        break
            n = len(sender_msgs)
            if n > 0:
                p = count / n
                se = (p * (1 - p) / n) ** 0.5
                margin = 1.96 * se
                lower = max(0.0, p - margin)
                upper = min(1.0, p + margin)
            else:
                p = 0.0
                margin = 0.0
                lower = 0.0
                upper = 0.0
            findings[sender] = {
                'count': count,
                'examples': examples,
                'sample_size': n,
                'proportion': round(p, 4),
                'confidence_interval': round(margin, 3),
                'confidence_interval_bounds': [round(lower, 4), round(upper, 4)],
            }

        sender_list = list(findings.keys())
        if len(sender_list) == 2:
            a, b = sender_list
            insight = f"{a} mencari validasi ~{findings[a]['count']} kali (N={findings[a]['sample_size']}, CI={findings[a]['confidence_interval']}), {b} ~{findings[b]['count']} kali (N={findings[b]['sample_size']}, CI={findings[b]['confidence_interval']})."
            if findings[a]['count'] > 5 and findings[a]['count'] > findings[b]['count'] * 3:
                insight += f" {a} menunjukkan kecenderungan pencarian validasi tinggi (bukan diagnosis 'anxious attachment')."
        else:
            insight = "Validasi: " + ", ".join(f"{k}: {v['count']}x (N={v['sample_size']})" for k, v in findings.items())

        return AnalysisResult(
            key=AnalysisKey.VALIDATION_SEEKING,
            name="Kecenderungan Pencarian Validasi Emosional",
            description="Kebutuhan berulang akan konfirmasi cinta/perhatian/komitmen (indikasi pola komunikasi, bukan diagnosis psikologis)",
            findings=findings,
            insight=insight,
            recommendation="Butuh validasi itu wajar. Butuh validasi *sangat sering* (setiap hari/chat) = kecenderungan pencarian validasi tinggi yang bisa merefleksikan ketidakpastian relasional. Coba catat: saat butuh validasi, apa yang sebenarnya dirasakan? Ketidakpastian status? Ketakutan ditinggal? Tidak dihargai? Tangani akarnya, bukan hanya gejalanya. (Riggs, 2010: trauma emosional masa kanak-kanak → pola pencarian validasi berlebihan dewasa)",
        )

    def analyze_after_read(self) -> AnalysisResult:
        findings = {}

        for sender in self.participants:
            count = 0
            sequences = []
            current_seq = []

            for msg in self.messages:
                if msg.sender == sender:
                    current_seq.append(msg)
                else:
                    if len(current_seq) >= 2:
                        gaps = [(current_seq[j+1].timestamp - current_seq[j].timestamp).total_seconds()/60
                                for j in range(len(current_seq)-1)]
                        if all(g < 30 for g in gaps):
                            count += 1
                            if len(sequences) < 5:
                                sequences.append({
                                    'count': len(current_seq),
                                    'first': current_seq[0].timestamp.strftime('%d/%m %H:%M'),
                                    'last': current_seq[-1].timestamp.strftime('%d/%m %H:%M'),
                                    'preview': [m.content[:50] for m in current_seq[:3]]
                                })
                    current_seq = []

            if len(current_seq) >= 2:
                gaps = [(current_seq[j+1].timestamp - current_seq[j].timestamp).total_seconds()/60
                        for j in range(len(current_seq)-1)]
                if all(g < 30 for g in gaps):
                    count += 1
                    if len(sequences) < 5:
                        sequences.append({
                            'count': len(current_seq),
                            'first': current_seq[0].timestamp.strftime('%d/%m %H:%M'),
                            'last': current_seq[-1].timestamp.strftime('%d/%m %H:%M'),
                            'preview': [m.content[:50] for m in current_seq[:3]]
                        })

            findings[sender] = {
                'double_text_count': count,
                'sequences': sequences
            }

        sender_list = list(findings.keys())
        if len(sender_list) == 2:
            a, b = sender_list
            insight = f"{a} double/triple text {findings[a]['double_text_count']} kali, {b} {findings[b]['double_text_count']} kali."
            if findings[a]['double_text_count'] > 3:
                insight += f" {a} cenderung mengirim lanjutan tanpa menunggu balasan."
        else:
            insight = "Kirim ulang tanpa balasan: " + ", ".join(f"{k}: {v['double_text_count']}x" for k, v in findings.items())

        return AnalysisResult(
            key=AnalysisKey.DOUBLE_TEXT,
            name="Kirim Ulang Tanpa Balasan (Double Text)",
            description="Mengirim pesan lanjutan <30 menit setelah pesan sendiri, tanpa respons lawan",
            findings=findings,
            insight=insight,
            recommendation="Kirim satu pesan. Tunggu. Jika tidak dibalas dalam waktu wajar (beberapa jam), itu *sudah* jawabannya. Mengirim lanjutan hanya menambah tekanan dan menurunkan nilai diri sendiri. (Navarro et al., 2021: double-text sering respons terhadap breadcrumbing—lawannya memberi cukup perhatian tapi tidak komitmen)",
        )

    def analyze_emotion_timeline(self) -> AnalysisResult:
        positive_words = ['senang', 'bahagia', 'syukur', 'cinta', 'sayang', 'love', 'happy', 'great', 'good', 'mantap', 'keren', 'bagus', 'hebat', 'terima kasih', 'makasih', 'thanks', 'senyum', 'tawa', 'haha', 'wkwk', '😊', '😍', '❤️', '🥰', '😘']
        negative_words = ['sedih', 'kecewa', 'marah', 'sakit', 'pusing', 'stress', 'capek', 'lelah', 'bosan', 'jenuh', 'benci', 'munyak', 'tolol', 'bodoh', 'goblok', 'anjing', 'bangsat', 'fuck', 'shit', 'damn', '😭', '😢', '😡', '😤', '💔', '😞', '😔']

        monthly = defaultdict(lambda: {'pos': 0, 'neg': 0, 'total': 0, 'senders': defaultdict(lambda: {'pos': 0, 'neg': 0})})

        for msg in self.messages:
            month_key = msg.timestamp.strftime('%Y-%m')
            content_lower = msg.content.lower()

            pos_count = sum(content_lower.count(w) for w in positive_words)
            neg_count = sum(content_lower.count(w) for w in negative_words)

            monthly[month_key]['pos'] += pos_count
            monthly[month_key]['neg'] += neg_count
            monthly[month_key]['total'] += 1
            monthly[month_key]['senders'][msg.sender]['pos'] += pos_count
            monthly[month_key]['senders'][msg.sender]['neg'] += neg_count

        timeline = []
        for month in sorted(monthly.keys()):
            data = monthly[month]
            total = data['total']
            if total == 0:
                continue
            pos_ratio = data['pos'] / total if total > 0 else 0
            neg_ratio = data['neg'] / total if total > 0 else 0

            sender_detail = {}
            for s, sd in data['senders'].items():
                s_total = sd['pos'] + sd['neg']
                if s_total > 0:
                    sender_detail[s] = {
                        'pos_ratio': round(sd['pos'] / s_total, 2),
                        'neg_ratio': round(sd['neg'] / s_total, 2)
                    }

            timeline.append({
                'month': month,
                'total_messages': total,
                'pos_ratio': round(pos_ratio, 2),
                'neg_ratio': round(neg_ratio, 2),
                'senders': sender_detail
            })

        if len(timeline) >= 2:
            first = timeline[0]
            last = timeline[-1]
            pos_change = last['pos_ratio'] - first['pos_ratio']
            neg_change = last['neg_ratio'] - first['neg_ratio']

            if neg_change > 0.1:
                trend = "Menjadi lebih negatif seiring waktu"
            elif pos_change > 0.1:
                trend = "Menjadi lebih positif seiring waktu"
            else:
                trend = "Relatif stabil"
        else:
            trend = "Data tidak cukup untuk tren bulanan"

        findings = {'timeline': timeline, 'trend': trend}

        insight = f"Tren emosi: {trend}. " + "; ".join(
            f"{t['month']}: {t['total_messages']} pesan, pos {t['pos_ratio']:.0%}, neg {t['neg_ratio']:.0%}"
            for t in timeline[:6]
        )
        if len(timeline) > 6:
            insight += f" ... dan {len(timeline)-6} bulan lagi"

        return AnalysisResult(
            key=AnalysisKey.EMOTION_TIMELINE,
            name="Timeline Emosi",
            description="Perubahan tono emosional (positif/negatif) per bulan",
            findings=findings,
            insight=insight,
            recommendation="Jika tren negatif naik tajam di bulan tertentu, itu biasanya titik balik hubungan. Identifikasi bulan itu -> apa yang terjadi? Gunakan untuk belajar mengenali tanda-tanda awal.",
        )

    def analyze_relationship_stage(self) -> AnalysisResult:
        """Klasifikasi pola komunikasi hubungan dengan evidence (deskriptif, bukan diagnostik)"""
        stage = self.relationship_classifier.classify()

        n_messages = stage.evidence.get('total_messages', 0)
        n_participants = len(stage.evidence.get('participants', []))
        classification_available = (
            stage.stage != 'undefined'
            and stage.evidence.get('classification_available', True)
        )
        unavailable_reason = (
            None
            if classification_available
            else stage.evidence.get('classification_unavailable_reason', 'requires_exactly_two_participants')
        )

        if classification_available:
            heuristic_confidence = round(stage.confidence, 3)
            confidence_interval_95 = (
                round(1.96 * (stage.confidence * (1 - stage.confidence) / max(n_messages, 1)) ** 0.5, 3)
                if n_messages > 0
                else 0
            )
        else:
            heuristic_confidence = None
            confidence_interval_95 = None

        findings = {
            'pattern_key': stage.stage,
            'pattern_label': stage.description,
            'classification_available': classification_available,
            'classification_unavailable_reason': unavailable_reason,
            'heuristic_confidence': heuristic_confidence,
            'confidence_interval_95': confidence_interval_95,
            'sample_size_messages': n_messages,
            'sample_size_participants': n_participants,
            'duration_days': stage.evidence.get('duration_days', 0),
            'evidence': stage.evidence,
            'communication_implications': stage.communication_implications,
            'limitations': [
                "Heuristik berbasis pola teks, bukan diagnosa psikologis",
                "Belum divalidasi empiris (tidak ada studi CFA, reliabilitas, validitas konvergen)",
                "Korelasi dengan self-report attachment style rendah (r ≈ 0.36)",
                "Reliabilitas sangat rendah (ICC < 0.20)",
                "Konteks budaya: Indonesia (kolektif, high-context) — tidak generalizable ke budaya Barat",
                "Tidak ada definisi operasional / cutoff statistik / normatif populasi"
            ]
        }

        if classification_available:
            insight = f"Pola komunikasi terdeteksi: **{stage.description}** (indikasi heuristik {stage.confidence:.0%}, CI 95% ±{findings['confidence_interval_95']:.0%}, N={n_messages} pesan).\n\n"
            insight += "**⚠️ INI DESKRIPSI POLA KOMUNIKASI, BUKAN LABEL STATUS HUBUNGAN ATAU DIAGNOSA ATTACHMENT.**\n\n"
            insight += "**Implikasi komunikasi:**\n"
            for imp in stage.communication_implications:
                insight += f"- {imp}\n"
        else:
            insight = (
                f"Klasifikasi pola komunikasi tidak tersedia: **{stage.description}** "
                f"(N={n_messages} pesan, {n_participants} peserta unik; membutuhkan tepat dua peserta unik).\n\n"
            )
            insight += "**⚠️ INI DESKRIPSI POLA KOMUNIKASI, BUKAN LABEL STATUS HUBUNGAN ATAU DIAGNOSA ATTACHMENT.**\n"

        return AnalysisResult(
            key=AnalysisKey.RELATIONSHIP_STAGE,
            name="Pola Komunikasi Relasional (Deskriptif, Heuristik)",
            description="Identifikasi pola komunikasi relasional berdasarkan metrik teks. BUKAN klasifikasi status hubungan, BUKAN diagnosa gaya attachment. Semua label bersifat heuristik, belum tervalidasi, dan konteks budaya Indonesia.",
            findings=findings,
            insight=insight,
            recommendation="Gunakan HANYA sebagai bahan refleksi & diskusi dengan pasangan. JANGAN gunakan sebagai label ('Kita situationship!'), justifikasi putus, diagnosis diri, atau bukti mediasi. Konfirmasi dengan kuesioner terstandar (ECR-R, RSQ) & konsultasi profesional jika perlu.",
        )

    def run_all(self) -> List[AnalysisResult]:
        return [
            self.analyze_relationship_stage(),
            self.analyze_balance(),
            self.analyze_response_time(),
            self.analyze_message_length(),
            self.analyze_questions(),
            self.analyze_repetition(),
            self.analyze_validation_seeking(),
            self.analyze_after_read(),
            self.analyze_emotion_timeline(),
        ]
