"""Core deterministic and heuristic chat communication analyzer."""

from collections import defaultdict
import re
import statistics
from typing import Dict, List, Optional, Sequence, Tuple

from ..evidence import EvidenceConfig, EvidenceRetriever, sanitize_text_for_preview
from ..models import AnalysisKey, AnalysisResult, Message, MessageType
from .classifier import RelationshipClassifier, _resolve_segmentation
from .segmentation import SegmentationConfig, SegmentationResult
from ..temporal_primitives import (
    is_actually_aware,
    is_naive,
    to_utc_instant,
    compute_compatible_delta,
    classify_pair_delta,
    compare_compatible_timestamps,
    compute_chronological_bounds,
    distinct_utc_offsets,
    wall_clock_month,
    detect_mixed_timezone,
)


MIN_MONTHLY_MESSAGES: int = 5
_TREND_NET_CHANGE_THRESHOLD: float = 0.10

# Category-separated Unicode normalization: strip zero-width marks only (keep U+FE0F)
# and normalize Unicode whitespace separators (including U+202F) to ASCII space.
_ZERO_WIDTH_FORMAT_RE = re.compile(r"[\u200b\u200c\u200d\u200e\u200f\ufeff]")
_UNICODE_SPACE_RE = re.compile(r"[\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]")

_POSITIVE_LEXICAL_PATTERNS = (
    r"terima\s+kasih",
    r"senang",
    r"bahagia",
    r"syukur",
    r"cinta",
    r"sayang",
    r"love",
    r"happy",
    r"great",
    r"good",
    r"mantap",
    r"keren",
    r"bagus",
    r"hebat",
    r"makasih",
    r"thanks",
    r"senyum",
    r"tawa",
    r"ha(?:ha)+h?",
    r"wk(?:wk)+w?k?",
)

_NEGATIVE_LEXICAL_PATTERNS = (
    r"sedih",
    r"kecewa",
    r"marah",
    r"sakit",
    r"pusing",
    r"stress",
    r"capek",
    r"lelah",
    r"bosan",
    r"jenuh",
    r"benci",
    r"munyak",
    r"tolol",
    r"bodoh",
    r"goblok",
    r"anjing",
    r"bangsat",
    r"fuck",
    r"shit",
    r"damn",
)

_POS_LEXICAL_RE = re.compile(
    rf"(?<!\w)(?:{'|'.join(_POSITIVE_LEXICAL_PATTERNS)})(?!\w)",
    re.IGNORECASE,
)
_NEG_LEXICAL_RE = re.compile(
    rf"(?<!\w)(?:{'|'.join(_NEGATIVE_LEXICAL_PATTERNS)})(?!\w)",
    re.IGNORECASE,
)

_POS_EMOJI_RE = re.compile(r"(?:\u2764\ufe0f?|😊|😍|🥰|😘)")
_NEG_EMOJI_RE = re.compile(r"(?:😭|😢|😡|😤|💔|😞|😔)")

_NEGATION_WORDS = frozenset({
    "tidak", "tak", "ga", "gak", "nggak", "enggak", "tdk",
    "bukan", "jangan", "kurang", "belum",
    "not", "no", "never",
    "don't", "dont", "didn't", "didnt",
    "isn't", "isnt", "wasn't", "wasnt",
    "won't", "wont",
})


_CLAUSE_SPLIT_RE = re.compile(r"[.!?,;:\n]+")
_WORD_TOKEN_RE = re.compile(r"[\w']+")


def _normalize_text_for_lexicon(text: str) -> str:
    """Strip zero-width formatting marks (preserving U+FE0F) and normalize Unicode spaces."""
    cleaned = _ZERO_WIDTH_FORMAT_RE.sub("", text)
    return _UNICODE_SPACE_RE.sub(" ", cleaned)


def _count_unnegated_lexical_matches(normalized_text: str, pattern: re.Pattern) -> int:
    """Count lexical matches not preceded by a negator within 1-2 tokens in the same clause."""
    count = 0
    for match in pattern.finditer(normalized_text):
        clause = _CLAUSE_SPLIT_RE.split(normalized_text[:match.start()])[-1]
        tokens = _WORD_TOKEN_RE.findall(clause.lower())
        if any(tok in _NEGATION_WORDS for tok in tokens[-2:]):
            continue
        count += 1
    return count


def _extract_lexical_signals(text: str) -> Tuple[int, int]:
    """Return (pos_hits, neg_hits) with lexical-only negation guard and unguarded emojis."""
    normalized = _normalize_text_for_lexicon(text)
    pos_hits = (
        _count_unnegated_lexical_matches(normalized, _POS_LEXICAL_RE)
        + len(_POS_EMOJI_RE.findall(normalized))
    )
    neg_hits = (
        _count_unnegated_lexical_matches(normalized, _NEG_LEXICAL_RE)
        + len(_NEG_EMOJI_RE.findall(normalized))
    )
    return pos_hits, neg_hits


def _parse_month_ordinal(month_key: str) -> int:
    """Convert 'YYYY-MM' into a monotonic integer calendar-month ordinal."""
    year_str, month_str = month_key.split("-")
    return int(year_str) * 12 + (int(month_str) - 1)


def _compute_calendar_ols(
    ordinals: Sequence[int],
    values: Sequence[float],
) -> Tuple[float, float]:
    """Compute OLS (slope_per_month, fitted_change) over calendar-month ordinals."""
    if len(ordinals) < 2 or len(ordinals) != len(values):
        return 0.0, 0.0
    x0 = ordinals[0]
    xs = [o - x0 for o in ordinals]
    n = len(xs)
    x_mean = sum(xs) / n
    y_mean = sum(values) / n
    denom = sum((x - x_mean) ** 2 for x in xs)
    if denom == 0:
        return 0.0, 0.0
    numer = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, values))
    slope = numer / denom
    fitted_change = slope * (xs[-1] - xs[0])
    return slope, fitted_change


def _format_gap_minutes(minutes: float) -> str:
    return str(int(minutes)) if float(minutes).is_integer() else f"{minutes:g}"


class ChatAnalyzer:
    """Analisis pola komunikasi tanpa coupling langsung ke research layer."""

    MIN_MONTHLY_MESSAGES = MIN_MONTHLY_MESSAGES

    def __init__(
        self,
        messages: List[Message],
        participants: set,
        *,
        all_messages: Optional[Sequence[Message]] = None,
        segmentation_config: Optional[SegmentationConfig] = None,
        segmentation_result: Optional[SegmentationResult] = None,
        evidence_config: Optional[EvidenceConfig] = None,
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
        self._evidence_config = (
            evidence_config if evidence_config is not None else EvidenceConfig()
        )
        self.evidence_retriever = EvidenceRetriever(
            messages,
            self.participants,
            all_messages=all_messages,
            segmentation_config=segmentation_config,
            segmentation_result=self.segmentation_result,
            config=self._evidence_config,
        )

    def _attach_evidence(
        self,
        result: AnalysisResult,
        *,
        classification_completed: bool = False,
    ) -> AnalysisResult:
        # Skip evidence retrieval for relationship stage when classification is not available
        # (e.g., mixed timezone, not exactly two participants)
        # Mixed-timezone dyad: classification is fail-closed by design, so no
        # evidence retrieval is attempted (nothing can be scored).
        refs, summary = self.evidence_retriever.build_evidence_for_analysis(
            result.key,
            findings=result.findings,
            classification_completed=classification_completed,
        )
        result.evidence_refs = refs
        result.evidence_summary = summary
        return result

    def _format_legacy_preview(self, text: str, max_chars: int) -> str:
        if not self._evidence_config.redact_legacy_findings_previews:
            return text[:max_chars]
        return sanitize_text_for_preview(
            text,
            max_chars=max_chars,
            config=self._evidence_config,
        )

    def _compute_sender_stats(self) -> Dict[str, Dict]:
        stats = defaultdict(lambda: {
            'count': 0, 'words': 0, 'chars': 0, 'questions': 0,
            'first_message': None, 'last_message': None,
            'response_times': [], 'initiations': 0,
            'skipped_mixed_tz_pairs': 0,
        })
        skipped_mixed_tz_total = 0

        for msg in self.messages:
            s = stats[msg.sender]
            s['count'] += 1
            s['words'] += msg.word_count
            s['chars'] += msg.char_count
            if msg.is_question:
                s['questions'] += 1
            if s['first_message'] is None or (
                is_naive(msg.timestamp) == is_naive(s['first_message'])
                and (
                    (is_naive(msg.timestamp) and msg.timestamp < s['first_message'])
                    or (is_actually_aware(msg.timestamp) and to_utc_instant(msg.timestamp) < to_utc_instant(s['first_message']))
                )
            ):
                s['first_message'] = msg.timestamp
            if s['last_message'] is None or (
                is_naive(msg.timestamp) == is_naive(s['last_message'])
                and (
                    (is_naive(msg.timestamp) and msg.timestamp > s['last_message'])
                    or (is_actually_aware(msg.timestamp) and to_utc_instant(msg.timestamp) > to_utc_instant(s['last_message']))
                )
            ):
                s['last_message'] = msg.timestamp

        for i in range(1, len(self.messages)):
            prev = self.messages[i-1]
            curr = self.messages[i]
            if prev.sender != curr.sender:
                if is_actually_aware(curr.timestamp) == is_actually_aware(prev.timestamp):
                    delta = compute_compatible_delta(prev.timestamp, curr.timestamp)
                    if delta is not None and 0 <= delta <= 86400:
                        stats[curr.sender]['response_times'].append(delta / 60.0)
                    # else: delta outside valid range or incompatible awareness
                else:
                    stats[curr.sender]['skipped_mixed_tz_pairs'] += 1
                    skipped_mixed_tz_total += 1

        self.skipped_mixed_tz_response_pairs = skipped_mixed_tz_total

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

        return self._attach_evidence(AnalysisResult(
            key=AnalysisKey.INITIATION_BALANCE,
            name="Keseimbangan Inisiasi",
            description=(
                f"Pembukaan episode setelah jeda inaktivitas teramati (ambang {gap_str} menit; "
                "mengukur aktivitas teramati setelah jeda, bukan bukti niat inisiasi)"
            ),
            findings=findings,
            insight=insight,
            recommendation="Metrik ini menggambarkan siapa yang mengirim aktivitas pertama setelah jeda inaktivitas panjang, bukan bukti niat atau tingkat kepedulian. Pertimbangkan konteks jadwal, pekerjaan, dan komunikasi di luar chat sebelum menarik kesimpulan.",
        ))

    def analyze_response_time(self) -> AnalysisResult:
        findings = {}
        total_skipped = getattr(
            self,
            'skipped_mixed_tz_response_pairs',
            sum(s.get('skipped_mixed_tz_pairs', 0) for s in self.sender_stats.values()),
        )
        for sender, s in self.sender_stats.items():
            times = s['response_times']
            skipped = s.get('skipped_mixed_tz_pairs', 0)
            if times:
                avg = sum(times) / len(times)
                median = statistics.median(times)
                n = len(times)
                if n > 1:
                    std = (sum((t - avg) ** 2 for t in times) / (n - 1)) ** 0.5
                    ci = round(1.96 * std / (n ** 0.5), 2)
                else:
                    ci = None
                findings[sender] = {
                    'count': len(times),
                    'avg_minutes': round(avg, 1),
                    'median_minutes': round(median, 1),
                    'avg_hours': round(avg/60, 2),
                    'sample_size': n,
                    'confidence_interval_minutes': ci,
                    'skipped_mixed_tz_pairs': skipped,
                    'total_skipped_mixed_tz_pairs': total_skipped,
                    'response_time_available': True,
                }
            else:
                findings[sender] = {
                    'count': 0,
                    'avg_minutes': None,
                    'median_minutes': None,
                    'avg_hours': None,
                    'sample_size': 0,
                    'confidence_interval_minutes': None,
                    'skipped_mixed_tz_pairs': skipped,
                    'total_skipped_mixed_tz_pairs': total_skipped,
                    'response_time_available': False,
                }

        sender_list = list(findings.keys())
        if len(sender_list) == 2:
            a, b = sender_list
            fa = findings[a]
            fb = findings[b]
            if fa['response_time_available'] and fb['response_time_available']:
                ci_a = fa['confidence_interval_minutes']
                ci_b = fb['confidence_interval_minutes']
                ci_a_str = f"{ci_a:.1f}" if ci_a is not None else "n/a"
                ci_b_str = f"{ci_b:.1f}" if ci_b is not None else "n/a"
                insight = f"Rata-rata respons: {a} {fa['avg_minutes']:.0f} menit ({fa['avg_hours']:.1f} jam, N={fa['sample_size']}, CI=±{ci_a_str}min), {b} {fb['avg_minutes']:.0f} menit ({fb['avg_hours']:.1f} jam, N={fb['sample_size']}, CI=±{ci_b_str}min)."
                if fa['avg_hours'] > 4 and fb['avg_hours'] < 1:
                    insight += f" {a} merespons jauh lebih lambat (asimetri komunikasi)."
            elif fa['response_time_available'] and not fb['response_time_available']:
                ci_a_str = f"{fa['confidence_interval_minutes']:.1f}" if fa['confidence_interval_minutes'] is not None else "n/a"
                avg_h_a = fa['avg_hours'] if fa['avg_hours'] is not None else 0.0
                insight = f"Rata-rata respons: {a} {fa['avg_minutes']:.0f} menit ({avg_h_a:.1f} jam, N={fa['sample_size']}, CI=±{ci_a_str}min). {b} tidak memiliki sampel respons yang valid."
            elif not fa['response_time_available'] and fb['response_time_available']:
                ci_b_str = f"{fb['confidence_interval_minutes']:.1f}" if fb['confidence_interval_minutes'] is not None else "n/a"
                avg_h_b = fb['avg_hours'] if fb['avg_hours'] is not None else 0.0
                insight = f"Rata-rata respons: {b} {fb['avg_minutes']:.0f} menit ({avg_h_b:.1f} jam, N={fb['sample_size']}, CI=±{ci_b_str}min). {a} tidak memiliki sampel respons yang valid."
            else:
                insight = "Tidak ada sampel respons yang valid untuk kedua peserta."
        else:
            insight = "Kecepatan respons: " + ", ".join(
                f"{k}: {v['avg_minutes']:.0f} menit (N={v['sample_size']})" if v['response_time_available'] else f"{k}: tidak tersedia (N=0)"
                for k, v in findings.items()
            )

        if total_skipped > 0:
            insight += (
                f" Catatan: {total_skipped} pasangan respons lintas pengirim dilewati karena perbedaan "
                "status zona waktu (campuran timestamp naive dan timezone-aware)."
            )

        return self._attach_evidence(AnalysisResult(
            key=AnalysisKey.RESPONSE_TIME,
            name="Kecepatan Respons",
            description="Berapa lama masing-masing merespons pesan lawan (indikasi pola komunikasi, bukan diagnosis gaya attachment)",
            findings=findings,
            insight=insight,
            recommendation="Jika kamu selalu balas instan tapi lawan butuh jam, hentikan kebiasaan menunggu di layar. Balas saat kamu luang, bukan saat notifikasi datang. Asimetri response time mengindikasikan perbedaan gaya komunikasi (Coyne et al., 2017).",
        ))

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

        return self._attach_evidence(AnalysisResult(
            key=AnalysisKey.MESSAGE_LENGTH,
            name="Panjang Pesan",
            description="Rata-rata jumlah kata per pesan per pengirim",
            findings=findings,
            insight=insight,
            recommendation="Pesan pendek bukan berarti tidak peduli. Pesan panjang bukan berarti lebih jujur. Cocokkan gaya: jika lawan singkat, kamu juga singkat. Jika butuh penjelasan, minta eksplisit.",
        ))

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
        excluded_negative = 0
        excluded_mixed = 0
        excluded_over_24h = 0
        for i in range(len(self.messages) - 1):
            msg = self.messages[i]
            if msg.is_question:
                for j in range(i+1, min(i+10, len(self.messages))):
                    if self.messages[j].sender != msg.sender:
                        delta = compute_compatible_delta(msg.timestamp, self.messages[j].timestamp)
                        if delta is None:
                            excluded_mixed += 1
                            break
                        delta_hours = delta / 3600.0
                        if delta_hours < 0:
                            excluded_negative += 1
                            break
                        if delta_hours > 24:
                            excluded_over_24h += 1
                            break
                        answered[msg.sender] += 1
                        total_answered += 1
                        break

        for sender in findings:
            asked = findings[sender]['questions_asked']
            ans = answered.get(sender, 0)
            findings[sender]['estimated_answered'] = ans
            findings[sender]['answer_rate'] = round(ans / asked * 100, 1) if asked > 0 else None
            findings[sender]['answer_rate_available'] = asked > 0
            findings[sender]['excluded_negative_delta'] = excluded_negative
            findings[sender]['excluded_mixed_awareness'] = excluded_mixed
            findings[sender]['excluded_over_24h'] = excluded_over_24h

        sender_list = list(findings.keys())
        if len(sender_list) == 2:
            a, b = sender_list
            insight = f"{a} bertanya {findings[a]['questions_asked']} kali ({findings[a]['answer_rate'] if findings[a]['answer_rate'] is not None else '0'}% terjawab), {b} {findings[b]['questions_asked']} kali ({findings[b]['answer_rate'] if findings[b]['answer_rate'] is not None else '0'}% terjawab)."
            if (findings[a]['answer_rate'] is not None and findings[a]['answer_rate'] < 50) and findings[a]['questions_asked'] > 5:
                insight += f" Banyak pertanyaan {a} tidak dijawab."
        else:
            insight = "Pertanyaan: " + ", ".join(f"{k}: {v['questions_asked']} ({v['answer_rate']}% jawab)" for k, v in findings.items())

        if excluded_negative + excluded_mixed + excluded_over_24h > 0:
            insight += (
                f" Catatan: {excluded_negative} pasangan dilewati (delta negatif), "
                f"{excluded_mixed} pasangan dilewati (campuran zona waktu), "
                f"{excluded_over_24h} pasangan dilewati (>24 jam)."
            )

        return self._attach_evidence(AnalysisResult(
            key=AnalysisKey.QUESTION_PATTERNS,
            name="Pola Pertanyaan",
            description="Jumlah pertanyaan diajukan dan seberapa banyak yang mendapat jawaban",
            findings=findings,
            insight=insight,
            recommendation="Pertanyaan yang tidak dijawab berulang = batasan. Hentikan tanya hal yang sama. Jika butuh jawaban, tanya sekali dengan jelas: 'Aku butuh jawaban ya, bukan sekadar respons'.",
        ))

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

        return self._attach_evidence(AnalysisResult(
            key=AnalysisKey.REPETITION_PATTERNS,
            name="Pola Repetisi",
            description="Frasa yang diulang berulang (indikasi pola emosional/komunikasi)",
            findings=findings,
            insight=insight,
            recommendation="Jika 'maaf' atau 'ya udah' muncul terus, tanya pada dirimu: 'Aku minta maaf apa? Aku setuju apa?' Frasa berulang biasanya menutupi perasaan asli yang tidak diungkapkan.",
        ))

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
                            examples.append(self._format_legacy_preview(msg, 100))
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

        return self._attach_evidence(AnalysisResult(
            key=AnalysisKey.VALIDATION_SEEKING,
            name="Kecenderungan Pencarian Validasi Emosional",
            description="Kebutuhan berulang akan konfirmasi cinta/perhatian/komitmen (indikasi pola komunikasi, bukan diagnosis psikologis)",
            findings=findings,
            insight=insight,
            recommendation="Butuh validasi itu wajar. Butuh validasi *sangat sering* (setiap hari/chat) = kecenderungan pencarian validasi tinggi yang bisa merefleksikan ketidakpastian relasional. Coba catat: saat butuh validasi, apa yang sebenarnya dirasakan? Ketidakpastian status? Ketakutan ditinggal? Tidak dihargai? Tangani akarnya, bukan hanya gejalanya. (Riggs, 2010: trauma emosional masa kanak-kanak → pola pencarian validasi berlebihan dewasa)",
        ))

    def analyze_after_read(self) -> AnalysisResult:
        findings = {}

        for sender in self.participants:
            count = 0
            sequences = []
            current_seq = []

            def process_seq(seq):
                nonlocal count
                if len(seq) < 2:
                    return
                # Reject mixed-awareness runs (PO-DUR-1: duration unavailable on mixed naive/aware)
                if any(is_actually_aware(seq[j].timestamp) != is_actually_aware(seq[j+1].timestamp)
                       for j in range(len(seq)-1)):
                    return
                gaps = []
                valid_gaps = True
                for j in range(len(seq)-1):
                    delta = compute_compatible_delta(seq[j].timestamp, seq[j+1].timestamp)
                    if delta is None:
                        valid_gaps = False
                        break
                    gap_minutes = delta / 60.0
                    # Enforce 0 <= gap < 30 minutes; exclude negative gaps
                    if gap_minutes < 0 or gap_minutes >= 30:
                        valid_gaps = False
                        break
                    gaps.append(gap_minutes)
                if not valid_gaps:
                    return
                count += 1
                if len(sequences) < 5:
                    sequences.append({
                        'count': len(seq),
                        'first': seq[0].timestamp.strftime('%d/%m %H:%M'),
                        'last': seq[-1].timestamp.strftime('%d/%m %H:%M'),
                        'preview': [self._format_legacy_preview(m.content, 50) for m in seq[:3]]
                    })

            for msg in self.messages:
                if msg.sender == sender:
                    current_seq.append(msg)
                else:
                    process_seq(current_seq)
                    current_seq = []

            process_seq(current_seq)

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

        return self._attach_evidence(AnalysisResult(
            key=AnalysisKey.DOUBLE_TEXT,
            name="Kirim Ulang Tanpa Balasan (Double Text)",
            description="Mengirim pesan lanjutan <30 menit setelah pesan sendiri, tanpa respons lawan",
            findings=findings,
            insight=insight,
            recommendation="Kirim satu pesan. Tunggu. Jika tidak dibalas dalam waktu wajar (beberapa jam), itu *sudah* jawabannya. Mengirim lanjutan hanya menambah tekanan dan menurunkan nilai diri sendiri. (Navarro et al., 2021: double-text sering respons terhadap breadcrumbing—lawannya memberi cukup perhatian tapi tidak komitmen)",
        ))

    def analyze_emotion_timeline(self) -> AnalysisResult:
        text_messages = [
            msg for msg in self.messages
            if getattr(msg, "message_type", MessageType.TEXT) == MessageType.TEXT
        ]

        has_naive = False
        has_aware = False
        for msg in text_messages:
            if is_actually_aware(msg.timestamp):
                has_aware = True
            else:
                has_naive = True
        mixed_tz = has_naive and has_aware

        monthly = defaultdict(lambda: {
            'pos_hits': 0,
            'neg_hits': 0,
            'pos_messages': 0,
            'neg_messages': 0,
            'total': 0,
            'senders': defaultdict(lambda: {
                'pos_hits': 0,
                'neg_hits': 0,
                'pos_messages': 0,
                'neg_messages': 0,
                'total': 0,
            }),
        })

        for msg in text_messages:
            month_key = msg.timestamp.strftime('%Y-%m')
            pos_hits, neg_hits = _extract_lexical_signals(msg.content)

            bucket = monthly[month_key]
            bucket['pos_hits'] += pos_hits
            bucket['neg_hits'] += neg_hits
            if pos_hits > 0:
                bucket['pos_messages'] += 1
            if neg_hits > 0:
                bucket['neg_messages'] += 1
            bucket['total'] += 1

            sb = bucket['senders'][msg.sender]
            sb['pos_hits'] += pos_hits
            sb['neg_hits'] += neg_hits
            if pos_hits > 0:
                sb['pos_messages'] += 1
            if neg_hits > 0:
                sb['neg_messages'] += 1
            sb['total'] += 1

        timeline = []
        qualifying_ordinals: List[int] = []
        qualifying_pos: List[float] = []
        qualifying_neg: List[float] = []
        qualifying_net: List[float] = []

        for month in sorted(monthly.keys()):
            data = monthly[month]
            total = data['total']
            if total == 0:
                continue
            pos_msgs = data['pos_messages']
            neg_msgs = data['neg_messages']
            pos_ratio_exact = pos_msgs / total
            neg_ratio_exact = neg_msgs / total
            net_ratio_exact = (pos_msgs - neg_msgs) / total
            qualifying_flag = total >= self.MIN_MONTHLY_MESSAGES

            sender_detail = {}
            for sender in sorted(data['senders'].keys()):
                sd = data['senders'][sender]
                s_total = sd['total']
                if s_total == 0:
                    continue
                s_pos_msgs = sd['pos_messages']
                s_neg_msgs = sd['neg_messages']
                sender_detail[sender] = {
                    'total_messages': s_total,
                    'pos_messages': s_pos_msgs,
                    'neg_messages': s_neg_msgs,
                    'pos_hits': sd['pos_hits'],
                    'neg_hits': sd['neg_hits'],
                    'pos_ratio': round(s_pos_msgs / s_total, 2),
                    'neg_ratio': round(s_neg_msgs / s_total, 2),
                    'net_ratio': round((s_pos_msgs - s_neg_msgs) / s_total, 2),
                }

            timeline.append({
                'month': month,
                'total_messages': total,
                'pos_messages': pos_msgs,
                'neg_messages': neg_msgs,
                'pos_hits': data['pos_hits'],
                'neg_hits': data['neg_hits'],
                'pos_ratio': round(pos_ratio_exact, 2),
                'neg_ratio': round(neg_ratio_exact, 2),
                'net_ratio': round(net_ratio_exact, 2),
                'qualifying': qualifying_flag,
                'low_sample': not qualifying_flag,
                'senders': sender_detail,
            })

            if qualifying_flag:
                qualifying_ordinals.append(_parse_month_ordinal(month))
                qualifying_pos.append(pos_ratio_exact)
                qualifying_neg.append(neg_ratio_exact)
                qualifying_net.append(net_ratio_exact)

        qualifying_count = len(qualifying_ordinals)
        if qualifying_count >= 2:
            qualifying_span_months = qualifying_ordinals[-1] - qualifying_ordinals[0]
            pos_slope, pos_change = _compute_calendar_ols(qualifying_ordinals, qualifying_pos)
            neg_slope, neg_change = _compute_calendar_ols(qualifying_ordinals, qualifying_neg)
            net_slope, net_change = _compute_calendar_ols(qualifying_ordinals, qualifying_net)
            trend_available = True
            trend_unavailable_reason = None

            net_change_cmp = round(net_change, 10)
            if net_change_cmp <= -_TREND_NET_CHANGE_THRESHOLD:
                trend = "Keseimbangan leksikal bersih bergeser ke arah sinyal negatif seiring waktu"
                trend_direction = "negative"
            elif net_change_cmp >= _TREND_NET_CHANGE_THRESHOLD:
                trend = "Keseimbangan leksikal bersih bergeser ke arah sinyal positif seiring waktu"
                trend_direction = "positive"
            else:
                trend = "Tidak ada tren linear yang jelas"
                trend_direction = "no_clear_linear_trend"
        else:
            qualifying_span_months = 0
            pos_slope = 0.0
            neg_slope = 0.0
            net_slope = 0.0
            pos_change = 0.0
            neg_change = 0.0
            net_change = 0.0
            trend_available = False
            trend_unavailable_reason = "insufficient_qualifying_months"
            trend = "Data tidak cukup untuk tren bulanan"
            trend_direction = None

        findings = {
            'timeline': timeline,
            'trend': trend,
            'trend_direction': trend_direction,
            'trend_available': trend_available,
            'trend_unavailable_reason': trend_unavailable_reason,
            'min_monthly_messages': self.MIN_MONTHLY_MESSAGES,
            'total_months': len(timeline),
            'qualifying_months': qualifying_count,
            'low_sample_months': len(timeline) - qualifying_count,
            'qualifying_span_months': qualifying_span_months,
            'metric_definition': 'per_message_presence_rate',
            'trend_weighting_method': 'equal_month_weight',
            'pos_slope_per_month': round(pos_slope, 4),
            'neg_slope_per_month': round(neg_slope, 4),
            'net_slope_per_month': round(net_slope, 4),
            'pos_fitted_change': round(pos_change, 4),
            'neg_fitted_change': round(neg_change, 4),
            'net_fitted_change': round(net_change, 4),
            'mixed_timezone_timestamps': mixed_tz,
            'timestamp_bucketing_policy': 'wall_clock_month',
        }

        if timeline:
            month_summaries = "; ".join(
                f"{t['month']}: {t['total_messages']} pesan, pos {t['pos_ratio']:.0%}, neg {t['neg_ratio']:.0%}"
                for t in timeline[:6]
            )
            insight = f"Tren keseimbangan leksikal: {trend}. {month_summaries}"
            if len(timeline) > 6:
                insight += f" ... dan {len(timeline) - 6} bulan lagi"
        else:
            insight = f"Tren keseimbangan leksikal: {trend}."

        if mixed_tz:
            insight += (
                " Catatan: data memuat campuran timestamp dengan dan tanpa zona waktu; "
                "pengelompokan bulan menggunakan wall-clock timestamp tercatat tanpa konversi UTC."
            )

        return self._attach_evidence(AnalysisResult(
            key=AnalysisKey.EMOTION_TIMELINE,
            name="Timeline Emosi",
            description=(
                "Frekuensi kemunculan sinyal leksikal positif/negatif per bulan berbasis kamus terbatas "
                "(sinyal teks teramati bukan pengukuran keadaan emosi nyata)"
            ),
            findings=findings,
            insight=insight,
            recommendation=(
                "Pergeseran keseimbangan leksikal berbasis kamus dapat dipengaruhi perubahan topik, "
                "stres eksternal, humor/sarkasme, atau variasi jumlah pesan — bukan bukti titik balik "
                "hubungan atau keadaan emosi nyata. Gunakan ringkasan bulanan ini sebatas pemantik "
                "refleksi bersama konteks percakapan sebenarnya."
            ),
        ))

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

        # Mixed naive/aware timestamps: classification is fail-closed by design (T-010).
        # Skip evidence retrieval entirely — there is nothing scorable and the retriever
        # cannot unpack a result for an undefined mixed-awareness stage.
        if (
            stage.stage == 'undefined'
            and stage.evidence.get('classification_unavailable_reason') == 'mixed_timezone_timestamps'
        ):
            result = AnalysisResult(
                key=AnalysisKey.RELATIONSHIP_STAGE,
                name="Pola Komunikasi Relasional (Deskriptif, Heuristik)",
                description="Identifikasi pola komunikasi relasional berdasarkan metrik teks. BUKAN klasifikasi status hubungan, BUKAN diagnosa gaya attachment. Semua label bersifat heuristik, belum tervalidasi, dan konteks budaya Indonesia.",
                findings=findings,
                insight=insight,
                recommendation="Gunakan HANYA sebagai bahan refleksi & diskusi dengan pasangan. JANGAN gunakan sebagai label ('Kita situationship!'), justifikasi putus, diagnosis diri, atau bukti mediasi. Konfirmasi dengan kuesioner terstandar (ECR-R, RSQ) & konsultasi profesional jika perlu.",
            )
            result.evidence_refs = []
            result.evidence_summary = None
            return result

        return self._attach_evidence(
            AnalysisResult(
                key=AnalysisKey.RELATIONSHIP_STAGE,
                name="Pola Komunikasi Relasional (Deskriptif, Heuristik)",
                description="Identifikasi pola komunikasi relasional berdasarkan metrik teks. BUKAN klasifikasi status hubungan, BUKAN diagnosa gaya attachment. Semua label bersifat heuristik, belum tervalidasi, dan konteks budaya Indonesia.",
                findings=findings,
                insight=insight,
                recommendation="Gunakan HANYA sebagai bahan refleksi & diskusi dengan pasangan. JANGAN gunakan sebagai label ('Kita situationship!'), justifikasi putus, diagnosis diri, atau bukti mediasi. Konfirmasi dengan kuesioner terstandar (ECR-R, RSQ) & konsultasi profesional jika perlu.",
            ),
            classification_completed=True,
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
