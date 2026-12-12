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
    r"sayang+",
    r"syg+",
    r"sygku",
    r"lov",
    r"luv",
    r"love",
    r"lucu+",
    r"happy",
    r"great",
    r"good",
    r"mantap",
    r"mant[ae]p",
    r"keren",
    r"bagus",
    r"hebat",
    r"makasih+",
    r"makasi",
    r"mksh",
    r"mksih",
    r"thanks",
    r"tq",
    r"ty",
    r"senyum",
    r"tawa",
    r"gemes",
    r"rindu",
    r"kangen",
    r"kgn",
    r"semangat",
    r"hati-?hati",
    r"ati2",
    r"kabarin\s+ya",
    r"selamat\s+sampai",
    r"jangan\s+lupa\s+makan",
    r"ha(?:ha)+h?",
    r"wk(?:wk)+w?k?",
    # 2024 viral slang with clear valence (Kompas/Detik/Wolipop listicles)
    r"awok(?:awok)+",
    r"ngakak+",
    r"kwkw+",
    r"slay+",
    r"cuan",
    r"gacor",
    r"gaskeun",
    r"gws",
    r"ily",
    # 2025-2026 slang with clear valence (Detik/Kumparan/Mamikos/NoLimit listicles)
    r"mantul",
    r"mantaap",
    r"gokil",
    r"wadidaw",
    r"kece",
    r"cakep",
    r"savage",
    r"banger",
    r"hoki",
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
    r"bete",
    r"bt(?!\s+(?:apa|makan|beli|besok|aku|ak|km|kamu|dia|itu|ini|yg|yang|klo|kalau|bikin|bayar|cari|ngapain)\b)",
    r"kesel",
    r"kesal",
    r"ngambek",
    r"pundung",
    r"ngeselin",
    r"nyebelin",
    r"sebel",
    r"sebal",
    r"terserah",
    r"serah",
    r"males",
    r"malas",
    r"badmood",
    r"bad\s+mood",
    r"overthinking",
    r"ovt",
    r"cuek",
    r"jutek",
    r"read\s+doang",
    r"sibuk\s+terus",
    r"tolol",
    r"bodoh",
    r"goblok",
    r"anjing",
    r"bangsat",
    r"fuck",
    r"shit",
    r"damn",
    # 2024 viral slang negatives (Kompas/Detik/Wolipop listicles)
    r"gabut",
    r"garing",
    r"zonk",
    r"cringe",
    r"mager",
    # 2025-2026 slang with clear valence (Detik/Kumparan/Mamikos/NoLimit listicles)
    r"kzl",
    r"salty",
    r"toxic",
    r"red\s+flag",
    r"yikes",
    r"gajelas",
    r"ancur",
    r"bapuk",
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
_NEG_EMOJI_RE = re.compile(r"(?:😢|😡|😤|💔|😞|😔)")
_DRAMATIC_EMOJI_RE = re.compile(r"😭")
_CASUAL_EXCLAMATION_RE = re.compile(r"(?<!\w)(?:anjing|anjir|njir|bejir|goblok|tolol|bodoh|bangsat|fuck|shit|damn)(?!\w)", re.IGNORECASE)

_NEGATION_WORDS = frozenset({
    "tidak", "tak", "ga", "gak", "nggak", "enggak", "tdk", "gk", "engga", "gaa",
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
    if neg_hits > 0:
        neg_hits += len(_DRAMATIC_EMOJI_RE.findall(normalized))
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
                    insight = f"{a} menulis {avg_a:.0f} kata/pesan, sementara {b} {avg_b:.0f} kata/pesan (rasio {ratio:.1f}x)—{a} cenderung bertutur lebih panjang atau rinci."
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
            sender_msgs = [
                re.sub(r'https?://\S+', ' ', m.content.lower())
                for m in self.messages if m.sender == sender
            ]
            all_text = " ".join(sender_msgs)
            sender_counts = {}
            for cat, keywords in pattern_keywords.items():
                count = sum(
                    len(re.findall(rf'(?<!\w){re.escape(kw)}(?!\w)', all_text))
                    for kw in keywords
                )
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
            r'^(?:sayang|cinta|love)\s+(?:kan|yah|ya|ga|gak|nggak|enggak|right)\b(?:\s*\?|\s*$)',
            r'(?<!\w)(?:masih|beneran|serius|emang|km|kamu|kmu|you)\s+(?:masih\s+)?(?:sayang|cinta|love)(?:\s+\S+){0,2}\s+(?:kan|yah|ya|ga|gak|nggak|enggak|right)\b(?:\s*\?|\s*$)',
            r'(?<!\w)(?:sayang|cinta|love)\s+(?:sama\s+)?(?:aku|ak|aq|gue|gw|saya|me)(?:\s+(?:kan|yah|ya|ga|gak|nggak|enggak|right)\b(?:\s*\?|\s*$)|\s*\?)',
            r'(?<!\w)(?:kamu|km|kmu|you)\s+(?:(?:masih|beneran|serius|emang|tetep|tetap)\s+)?(?:sayang|cinta|love)\s+(?:sama\s+|ke\s+)?(?:aku|ak|aq|me|saya)(?:\s+(?:kan|yah|ya|ga|gak|nggak|enggak|right)\b)?(?:\s*\?|\s*$)',
            r'(?<!\w)(?:beneran|serius)\s+(?:kan|yah|ya|ga|gak|nggak|sih)\b(?:\s*\?|\s*$)|(?<!\w)(?:benar|betul)\s+(?:kan|yah)\b(?:\s*\?|\s*$)',
            r'(?<!\w)(?:janji|promise)\b.*?\b(?:tidak|tak|ga|gak|nggak|not)\b.*?\b(?:pergi|leave|putus|ninggalin)\b',
            r'(?<!\w)(?:knp|kenapa)\b.{0,20}\b(?:percaya|trust)\s+(?:sama\s+|ke\s+)?(?:aku|ak|aq|me|saya)(?!\w)|(?<!\w)(?:km|kamu|kmu|you)\s+(?:masih\s+)?(?<!\bg\s)(?<!\bga\s)(?<!\bgk\s)(?<!\bgak\s)(?<!\btak\s)(?<!\btdk\s)(?<!\bngga\s)(?<!\bnggak\s)(?<!\bengga\s)(?<!\benggak\s)(?<!\btidak\s)(?<!\bbukan\s)(?<!\bgabisa\s)(?:percaya|trust)\s+(?:sama\s+|ke\s+)?(?:aku|ak|aq|me|saya)(?!\w)(?=\s*(?:kan|ga|gak|nggak|ya|yah|\?|$))|^(?:\S+\s+){0,2}(?<!\bg\s)(?<!\bga\s)(?<!\bgk\s)(?<!\bgak\s)(?<!\btak\s)(?<!\btdk\s)(?<!\bngga\s)(?<!\bnggak\s)(?<!\bengga\s)(?<!\benggak\s)(?<!\btidak\s)(?<!\bbukan\s)(?<!\bgabisa\s)(?:percaya|trust)\s+(?:sama\s+|ke\s+)?(?:aku|ak|aq|me|saya)\b(?:\s*(?:kan|ga|gak|nggak|ya|yah|\?)|\s*$)',
            r'(?<!\w)(?:penting|importan)\b.*?\b(?:bagi|buat|for)\b.*?(?<!\w)(?:aku|ak|aq|me|saya)(?!\w)',
            r'(?<!\w)(?:kita\s+ini\s+apa|sebenernya\s+kita|status\s+kita)\b',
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
            proportion = count / n if n else 0.0
            findings[sender] = {
                'count': count,
                'examples': examples,
                'sample_size': n,
                'proportion': round(proportion, 4),
                'method_note': 'Counts messages matching fixed phrases; this is a descriptive heuristic, not a validated measure or population estimate.',
            }

        insight = "Penanda frasa yang cocok: " + ", ".join(
            f"{sender}: {data['count']} dari {data['sample_size']} pesan teks"
            for sender, data in findings.items()
        ) + ". Jumlah ini tidak mengukur kebutuhan emosional atau niat."

        return self._attach_evidence(AnalysisResult(
            key=AnalysisKey.VALIDATION_SEEKING,
            name="Hitungan Frasa Pola Konfirmasi",
            description="Jumlah pesan yang cocok dengan pola frasa tetap; bukan ukuran tervalidasi atas kebutuhan konfirmasi, emosi, atau kondisi psikologis.",
            findings=findings,
            insight=insight,
            recommendation="Tinjau contoh pesan dan konteksnya secara langsung. Pola frasa dapat memiliki makna berbeda, dan pesan yang tidak cocok bukan bukti bahwa suatu kebutuhan tidak ada.",
        ))

    def analyze_after_read(self) -> AnalysisResult:
        findings = {}

        for sender in self.participants:
            count = 0
            wait_followup_count = 0
            sequences = []
            current_seq = []

            def process_seq(seq):
                nonlocal count, wait_followup_count
                if len(seq) < 2:
                    return
                # Track wait_followup_count: contiguous runs with 0 <= gap < 180 min and max gap >= 5 min
                run_gaps = []
                for j in range(len(seq) - 1):
                    same_aware = is_actually_aware(seq[j].timestamp) == is_actually_aware(seq[j + 1].timestamp)
                    delta = compute_compatible_delta(seq[j].timestamp, seq[j + 1].timestamp) if same_aware else None
                    gap_min = (delta / 60.0) if delta is not None else -1.0
                    if 0 <= gap_min < 180:
                        run_gaps.append(gap_min)
                    else:
                        if run_gaps and max(run_gaps) >= 5.0:
                            wait_followup_count += 1
                        run_gaps = []
                if run_gaps and max(run_gaps) >= 5.0:
                    wait_followup_count += 1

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
                'wait_followup_count': wait_followup_count,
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
            recommendation="Jika balasan sering tertunda dan memicu cemas, beri jeda lalu bicarakan ekspektasi ritme chat secara terbuka. Mengirim pesan berturut-turut bisa terasa menekan bagi kedua pihak, dan teks saja tidak cukup untuk menyimpulkan niat pasangan.",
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
            name="Tren Emosi (Heuristik Leksikal)",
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

    def analyze_linguistic_style_matching(self) -> AnalysisResult:
        """Hitung Linguistic Style Matching (LSM) berbasis kata fungsi (Gonzales et al., 2010; Ireland & Henderson, 2014)."""
        function_categories: Dict[str, Tuple[str, ...]] = {
            "personal_pronouns": (
                "aku", "ak", "aq", "sy", "saya", "gue", "gw", "kamu", "km", "kmu", "kau", "lu", "lo",
                "kita", "kami", "mereka", "mrk", "dia", "dy", "kln", "i", "me", "my", "you", "your", "we", "our", "they",
            ),
            "impersonal_pronouns": (
                "ini", "ni", "itu", "tu", "yang", "yg", "apa", "siapa", "it", "that", "this", "what", "which",
            ),
            "prepositions": (
                "di", "ke", "dari", "dr", "untuk", "utk", "buat", "bt", "pada", "pd", "sama", "sm", "ama", "dengan", "tentang",
                "in", "on", "at", "to", "for", "from", "with", "about",
            ),
            "conjunctions": (
                "dan", "atau", "tapi", "tp", "tetapi", "karena", "krn", "soalnya", "slnya", "kalau", "kalo", "klo", "kl",
                "jadi", "jd", "terus", "trs", "trus", "and", "or", "but", "because", "so", "if",
            ),
            "negations": (
                "tidak", "tdk", "tak", "ga", "gak", "gk", "ngga", "nggak", "enggak", "bukan", "jangan", "jgn",
                "belum", "blm", "no", "not", "never", "dont", "don't",
            ),
            "quantifiers_adverbs": (
                "banget", "bgt", "sangat", "sekali", "semua", "banyak", "sedikit",
                "cuma", "hanya", "lagi", "lg", "masih", "sudah", "udah", "udh", "uda", "dh",
                "juga", "jg", "aja", "aj", "dlu", "skrg", "nnti", "very", "really", "too", "all", "some", "just",
            ),
        }

        def _compute_lsm_for_msgs(msgs: Sequence[Message]) -> Optional[Dict[str, object]]:
            by_sender_tokens: Dict[str, List[str]] = defaultdict(list)
            for m in msgs:
                if m.message_type != MessageType.TEXT:
                    continue
                tokens = re.findall(r"[a-zA-Z0-9']+", m.content.lower())
                if tokens:
                    by_sender_tokens[m.sender].extend(tokens)
            senders = sorted(by_sender_tokens.keys())
            if len(senders) != 2:
                return None
            a, b = senders
            words_a = max(len(by_sender_tokens[a]), 1)
            words_b = max(len(by_sender_tokens[b]), 1)
            cat_scores: Dict[str, float] = {}
            for cat, vocab in function_categories.items():
                vocab_set = frozenset(vocab)
                p_a = sum(1 for t in by_sender_tokens[a] if t in vocab_set) / words_a
                p_b = sum(1 for t in by_sender_tokens[b] if t in vocab_set) / words_b
                lsm_c = 1.0 - abs(p_a - p_b) / (p_a + p_b + 0.0001)
                cat_scores[cat] = round(max(0.0, min(1.0, lsm_c)), 3)
            overall = round(sum(cat_scores.values()) / len(cat_scores), 3)
            return {
                "overall_lsm": overall,
                "category_scores": cat_scores,
                "word_counts": {a: len(by_sender_tokens[a]), b: len(by_sender_tokens[b])},
            }

        overall_data = _compute_lsm_for_msgs(self.messages)
        if overall_data is None:
            return AnalysisResult(
                key=AnalysisKey.LINGUISTIC_STYLE_MATCHING,
                name="Kemiripan Kata Fungsi",
                description="Mengukur keselarasan penggunaan kata fungsi antar dua peserta (Gonzales et al., 2010; Ireland & Henderson, 2014).",
                findings={"available": False, "reason": "requires_exactly_two_active_participants", "participants": self.participants},
                insight="LSM membutuhkan tepat 2 peserta aktif dengan pesan teks yang cukup untuk dibandingkan.",
                recommendation="Pastikan file chat berisi percakapan dua orang (dyad) dengan pesan teks yang memadai.",
            )

        by_month: Dict[str, List[Message]] = defaultdict(list)
        for m in self.messages:
            if m.message_type == MessageType.TEXT:
                by_month[m.timestamp.strftime("%Y-%m")].append(m)
        monthly_lsm: List[Dict[str, object]] = []
        for month in sorted(by_month.keys()):
            if len(by_month[month]) >= MIN_MONTHLY_MESSAGES * 2:
                m_lsm = _compute_lsm_for_msgs(by_month[month])
                if m_lsm is not None:
                    monthly_lsm.append({"month": month, "lsm": m_lsm["overall_lsm"], "messages": len(by_month[month])})

        score = float(overall_data["overall_lsm"])
        if score >= 0.85:
            level = "Tinggi (sinkronisasi gaya bahasa kuat)"
        elif score >= 0.70:
            level = "Sedang–Cukup Selaras"
        else:
            level = "Rendah–Berbeda Gaya"

        findings = {
            "available": True,
            "overall_lsm": score,
            "interpretation_level": level,
            "category_scores": overall_data["category_scores"],
            "word_counts": overall_data["word_counts"],
            "monthly_trend": monthly_lsm,
            "limitations": [
                "Kamus kata fungsi mencakup Bahasa Indonesia & Inggris umum, namun singkatan/slang sangat lokal mungkin belum tercakup.",
                "LSM tinggi mencerminkan keterlibatan sosial (engagement), bukan otomatis persetujuan isi saat konflik.",
            ],
        }
        insight = (
            f"Skor Linguistic Style Matching (LSM) keseluruhan: **{score:.3f}** ({level}). "
            f"Kategori paling selaras: **{max(overall_data['category_scores'].items(), key=lambda x: x[1])[0]}**."
        )
        recommendation = (
            "Perhatikan tren LSM antar bulan: penurunan tajam dapat menandakan jarak emosional atau perubahan topik, "
            "sedangkan LSM tinggi saat berdiskusi menunjukkan kedua pihak saling memperhatikan gaya bicara satu sama lain."
        )
        return AnalysisResult(
            key=AnalysisKey.LINGUISTIC_STYLE_MATCHING,
            name="Kemiripan Kata Fungsi",
            description="Mengukur keselarasan penggunaan kata fungsi antar dua peserta (Gonzales et al., 2010; Ireland & Henderson, 2014).",
            findings=findings,
            insight=insight,
            recommendation=recommendation,
        )

    def analyze_conflict_repair_ratio(self) -> AnalysisResult:
        """Count heuristic positive/negative lexical matches and adjacent rule-based sequences."""
        repair_re = re.compile(
            r"(?<!\w)(?:maaf+|maap+|maafin|maapin|maafkan|sorry|minta\s+maaf|salahku|salah\s+aku|aku\s+salah|aku\s+khilaf|"
            r"jangan\s+marah|jgn\s+marah|jangan\s+ngambek|jgn\s+ngambek|damai|baikan|peluk|sini\s+peluk|"
            r"ngerti\s+kok|iya\s+deh|my\s+bad|forgive|it'?s\s+okay|gapapa|gak\s+papa|ga\s+papa|nggak\s+papa|gpp+)(?!\w)",
            re.IGNORECASE,
        )

        external_stressor_re = re.compile(
            r"(?<!\w)(?:kerjaan|kantor|bos|atasan|klien|client|meeting|deadline|tugas|skripsi|"
            r"kuliah|dosen|macet|hujan|lembur|revisi|ujian|office|work|traffic|exam|laptop|error|"
            r"perut|kepala|badan|demam|batuk|pilek|flu|ngantuk|lapar|laper|obat|dokter|haid|mens|pms|pegel|pegal|mandi|bangun)(?!\w)",
            re.IGNORECASE,
        )
        relational_you_re = re.compile(
            r"(?<!\w)(?:kamu|km|kau|lu|lo|kmu|you|kita|kalian)(?!\w)",
            re.IGNORECASE,
        )
        humor_like_re = re.compile(
            r"(?<!\w)(?:w[wk]{3,}|ha(?:ha)+h?|he(?:he)+h?|hi(?:hi)+h?|awok(?:awok)+|ngakak+|syg+|sayang+|lov|luv|lucu+)(?!\w)|😂|🤣|😆",
            re.IGNORECASE,
        )

        text_msgs = [m for m in self.messages if m.message_type == MessageType.TEXT]
        pos_msgs = 0
        neg_msgs = 0
        neutral_msgs = 0
        external_stress_msgs = 0
        dramatic_playful_msgs = 0
        per_sender: Dict[str, Dict[str, int]] = defaultdict(lambda: {"positive": 0, "negative": 0, "neutral": 0, "repair_attempts": 0})
        sentiments: List[int] = []  # +1 pos, -1 neg, 0 neutral

        for m in text_msgs:
            p, n = _extract_lexical_signals(m.content)
            if p > n:
                pos_msgs += 1
                per_sender[m.sender]["positive"] += 1
                sentiments.append(1)
            elif n > p:
                if _CASUAL_EXCLAMATION_RE.search(m.content) and humor_like_re.search(m.content) and not relational_you_re.search(m.content):
                    dramatic_playful_msgs += 1
                    neutral_msgs += 1
                    per_sender[m.sender]["neutral"] += 1
                    sentiments.append(0)
                elif external_stressor_re.search(m.content) and not relational_you_re.search(m.content):
                    external_stress_msgs += 1
                    neutral_msgs += 1
                    per_sender[m.sender]["neutral"] += 1
                    sentiments.append(0)
                else:
                    neg_msgs += 1
                    per_sender[m.sender]["negative"] += 1
                    sentiments.append(-1)
            else:
                if _DRAMATIC_EMOJI_RE.search(m.content):
                    dramatic_playful_msgs += 1
                neutral_msgs += 1
                per_sender[m.sender]["neutral"] += 1
                sentiments.append(0)
            if repair_re.search(m.content):
                per_sender[m.sender]["repair_attempts"] += 1

        ratio = round(pos_msgs / neg_msgs, 2) if neg_msgs > 0 else None

        # Detect conflict episodes: clusters of negative messages within 3 hours
        conflict_episodes: List[Dict[str, object]] = []
        sample_evidence: List[Dict[str, object]] = []
        i = 0
        while i < len(text_msgs):
            if sentiments[i] == -1:
                ep_indices = [i]
                j = i + 1
                while j < len(text_msgs):
                    gap_hrs = (text_msgs[j].timestamp - text_msgs[ep_indices[-1]].timestamp).total_seconds() / 3600.0
                    if gap_hrs <= 3.0 and (sentiments[j] == -1 or (j - ep_indices[-1] <= 3)):
                        if sentiments[j] == -1:
                            ep_indices.append(j)
                        j += 1
                    else:
                        break
                if len(ep_indices) >= 2:
                    start_idx = ep_indices[0]
                    end_idx = ep_indices[-1]
                    window_end = min(end_idx + 5, len(text_msgs) - 1)
                    has_repair = any(
                        sentiments[k] >= 0 and repair_re.search(text_msgs[k].content)
                        for k in range(start_idx, window_end + 1)
                    )
                    rebound_pos = any(sentiments[k] == 1 for k in range(end_idx + 1, min(end_idx + 8, len(text_msgs))))
                    conflict_episodes.append({
                        "start": text_msgs[start_idx].timestamp.isoformat(),
                        "end": text_msgs[end_idx].timestamp.isoformat(),
                        "negative_count": len(ep_indices),
                        "has_repair_attempt": has_repair,
                        "has_post_conflict_rebound": rebound_pos,
                    })
                    if len(sample_evidence) < 5:
                        sample_evidence.append({
                            "timestamp": text_msgs[start_idx].timestamp.strftime("%Y-%m-%d %H:%M"),
                            "sender": text_msgs[start_idx].sender,
                            "snippet": self._format_legacy_preview(text_msgs[start_idx].content, 90),
                            "repair_detected": has_repair,
                        })
                    i = end_idx + 1
                    continue
            i += 1

        total_eps = len(conflict_episodes)
        repaired_eps = sum(1 for ep in conflict_episodes if ep["has_repair_attempt"])
        rebound_eps = sum(1 for ep in conflict_episodes if ep["has_post_conflict_rebound"])
        repair_rate = round(repaired_eps / total_eps * 100, 1) if total_eps > 0 else None
        rebound_rate = round(rebound_eps / total_eps * 100, 1) if total_eps > 0 else None

        if pos_msgs == 0 and neg_msgs == 0:
            ratio_status = "Tidak ada pesan yang cocok dengan penanda leksikal"
        elif neg_msgs == 0:
            ratio_status = "Tidak ada penanda negatif yang terdeteksi; rasio tidak terdefinisi"
        elif pos_msgs == 0:
            ratio_status = "Tidak ada penanda positif yang terdeteksi"
        else:
            ratio_status = "Hitungan deskriptif penanda leksikal; bukan ukuran afek atau kualitas hubungan"

        findings = {
            "total_text_messages": len(text_msgs),
            "positive_messages": pos_msgs,
            "negative_messages": neg_msgs,
            "neutral_messages": neutral_msgs,
            "relational_friction_messages": neg_msgs,
            "external_stress_messages": external_stress_msgs,
            "dramatic_playful_messages": dramatic_playful_msgs,
            "positive_negative_ratio": ratio,
            "ratio_status": ratio_status,
            "conflict_episodes_count": total_eps,
            "repair_attempt_rate_pct": repair_rate,
            "post_conflict_rebound_rate_pct": rebound_rate,
            "per_sender": dict(per_sender),
            "conflict_episodes": conflict_episodes[:20],
            "sample_evidence": sample_evidence,
            "limitations": [
                "Hitungan adalah kecocokan leksikal heuristik, bukan pengukuran afek, konflik, atau kualitas hubungan; konteks, ironi, sarkasme, dan makna tersirat dapat terlewat.",
                "Rasio tidak terdefinisi saat tidak ada penanda negatif yang terdeteksi; ketiadaan kecocokan bukan bukti ketiadaan emosi atau konflik.",
                "Episode, repair, dan rebound ditandai dari aturan teks/jendela pesan, bukan penilaian makna percakapan.",
            ],
        }
        ratio_txt = f"{ratio}:1" if ratio is not None else "tidak terdefinisi"
        repair_txt = f"{repair_rate}%" if repair_rate is not None else "N/A (tidak ada episode terdeteksi)"
        rebound_txt = f"{rebound_rate}%" if rebound_rate is not None else "N/A"
        insight = (
            f"Penanda leksikal: {pos_msgs} pesan cocok dengan daftar positif, {neg_msgs} dengan daftar negatif, "
            f"dan {neutral_msgs} tidak menunjukkan dominasi salah satunya. Rasio hitungan positif:negatif **{ratio_txt}**; {ratio_status}. "
            f"Aturan ini menandai {total_eps} rangkaian pesan sebagai kemungkinan episode dan mendeteksi frasa repair pada {repair_txt} "
            f"serta penanda positif lanjutan pada {rebound_txt}; hasilnya bukan verifikasi makna atau keberhasilan repair."
        )
        recommendation = (
            "Gunakan contoh pesan yang ditandai untuk memeriksa konteksnya. Jangan menafsirkan hitungan ini sebagai ukuran afek, "
            "stabilitas, konflik, atau kualitas hubungan."
        )
        return AnalysisResult(
            key=AnalysisKey.CONFLICT_REPAIR_RATIO,
            name="Hitungan Penanda Kata & Emoji",
            description="Menghitung kecocokan leksikal heuristik dan rangkaian pesan berbasis aturan; tidak mengukur afek, konflik, atau kualitas hubungan.",
            findings=findings,
            insight=insight,
            recommendation=recommendation,
        )

    def analyze_responsiveness_closeness(self) -> AnalysisResult:
        """Hitung keterbukaan diri (bids), turning-toward responsiveness, dan dinamika Peak-End konflik (Sels et al., 2018; Reis & Shaver, 1988)."""
        disclosure_re = re.compile(
            r"(?<!\w)(?:aku\s+(?:merasa|rasa|lagi|sedih|senang|capek|takut|khawatir|kangen|bingung|stress)|"
            r"hari\s+ini\s+aku|cerita\s+dong|jujur\s+aku|i\s+feel|i'?m\s+(?:sad|happy|tired|worried|stressed)|"
            r"miss\s+you|kangen\s+kamu)(?!\w)",
            re.IGNORECASE,
        )
        low_effort_re = re.compile(r"^(?:ok|oke|y|ya|oh|hm+|hmm+|sip|k)\.?$", re.IGNORECASE)
        capitalization_re = re.compile(
            r"(?<!\w)(?:berhasil|lulus|diterima|dapet|dapat\s+kerja|menang|yeay|yay|"
            r"seneng\s+banget|senang\s+banget|got\s+the\s+job|promoted|passed|accepted|"
            r"(?:akhirnya|alhamdulillah)\b.{0,40}\b(?:lulus|diterima|dapet|dapat|berhasil|menang|acc|wisuda|sempro|sidang|kelar|selesai|nikah|tunangan|naik\s+gaji|promosi))(?!\w)",
            re.IGNORECASE,
        )
        celebration_re = re.compile(
            r"(?<!\w)(?:selamat|congrats|keren|hebat|bangga|ikut\s+senang|ikut\s+seneng|mantap|proud|awesome|yay)(?!\w)|🎉|🥳|👏|❤️",
            re.IGNORECASE,
        )

        text_msgs = [m for m in self.messages if m.message_type == MessageType.TEXT]
        bids_by_sender: Dict[str, int] = defaultdict(int)
        turned_toward_by_partner: Dict[str, int] = defaultdict(int)
        cap_bids = 0
        cap_celebrated = 0
        sample_evidence: List[Dict[str, object]] = []

        for idx, msg in enumerate(text_msgs):
            if capitalization_re.search(msg.content):
                cap_bids += 1
                for nxt in text_msgs[idx + 1: idx + 8]:
                    if nxt.sender != msg.sender:
                        delta_hrs = (nxt.timestamp - msg.timestamp).total_seconds() / 3600.0
                        if delta_hrs <= 6.0 and (celebration_re.search(nxt.content) or (len(nxt.content.split()) >= 4 and not low_effort_re.match(nxt.content.strip()))):
                            cap_celebrated += 1
                        break

            if disclosure_re.search(msg.content) or msg.is_question:
                bids_by_sender[msg.sender] += 1
                # Look ahead for partner's response within 6 hours
                responded = False
                for nxt in text_msgs[idx + 1: idx + 8]:
                    if nxt.sender != msg.sender:
                        delta_hrs = (nxt.timestamp - msg.timestamp).total_seconds() / 3600.0
                        if delta_hrs <= 6.0 and not low_effort_re.match(nxt.content.strip()):
                            responded = True
                        break
                if responded:
                    turned_toward_by_partner[msg.sender] += 1
                elif len(sample_evidence) < 4 and disclosure_re.search(msg.content):
                    sample_evidence.append({
                        "timestamp": msg.timestamp.strftime("%Y-%m-%d %H:%M"),
                        "sender": msg.sender,
                        "snippet": self._format_legacy_preview(msg.content, 90),
                        "note": "Bid keterbukaan/emosi tanpa respons substantif segera",
                    })

        total_bids = sum(bids_by_sender.values())
        total_turned = sum(turned_toward_by_partner.values())
        overall_responsiveness = round(total_turned / total_bids * 100, 1) if total_bids > 0 else 0.0

        per_sender_resp = {}
        for s in self.participants:
            b = bids_by_sender.get(s, 0)
            t = turned_toward_by_partner.get(s, 0)
            per_sender_resp[s] = {
                "bids_sent": b,
                "bids_responded": t,
                "responsiveness_pct": round(t / b * 100, 1) if b > 0 else 0.0,
            }

        # Peak-End conflict score across negative clusters
        sentiments = []
        for m in text_msgs:
            p, n = _extract_lexical_signals(m.content)
            sentiments.append(p - n)
        neg_indices = [i for i, sc in enumerate(sentiments) if sc < 0]
        peak_neg = min((sentiments[i] for i in neg_indices), default=0)
        end_window = sentiments[neg_indices[-1]: min(neg_indices[-1] + 3, len(sentiments))] if neg_indices else []
        end_avg = round(sum(end_window) / len(end_window), 2) if end_window else 0.0

        cap_rate = round(cap_celebrated / cap_bids * 100, 1) if cap_bids > 0 else None

        findings = {
            "total_bids": total_bids,
            "total_turned_toward": total_turned,
            "overall_responsiveness_pct": overall_responsiveness,
            "capitalization_bids": cap_bids,
            "capitalization_celebrated": cap_celebrated,
            "capitalization_rate_pct": cap_rate,
            "per_sender": per_sender_resp,
            "conflict_peak_net_sentiment": peak_neg,
            "conflict_end_net_sentiment": end_avg,
            "sample_evidence": sample_evidence,
            "limitations": [
                "Deteksi emotional bids, capitalization, & turning-toward menggunakan pola leksikal dan jendela balasan 6 jam.",
                "Balasan singkat seperti 'ok' atau 'sip' dianggap respons minimal, padahal konteks bisa tetap suportif (mis. langsung menelepon).",
            ],
        }
        insight = (
            f"Tingkat responsivitas terhadap emotional bids / pertanyaan (**turning toward**): **{overall_responsiveness}%** "
            f"({total_turned} dari {total_bids} bids mendapat respons substantif). "
            f"Skor puncak negatif: **{peak_neg}**, rata-rata penutup: **{end_avg}**."
        )
        recommendation = (
            "Responsivitas saat pasangan berbagi cerita atau emosi (turning toward) adalah fondasi keakraban. "
            "Jika masih sering berakhir di nada negatif, usahakan menutup diskusi tegang dengan kalimat penenang."
        )
        return AnalysisResult(
            key=AnalysisKey.RESPONSIVENESS_CLOSENESS,
            name="Responsivitas Emosional & Keakraban (Bids & Peak-End)",
            description="Mengukur emotional bids, turning-toward responsiveness, dan dinamika puncak-akhir saat konflik (Sels et al., 2018; Reis & Shaver, 1988).",
            findings=findings,
            insight=insight,
            recommendation=recommendation,
        )

    def analyze_demand_withdraw_dry_text(self) -> AnalysisResult:
        """Hitung dry text rate dan pola kejar-tarik (demand-withdraw) (Mosley et al., 2025; Pollmann et al., 2020)."""
        dry_re = re.compile(
            r"^(?:y|ya|oh|o|oo+|ok|oke|oke\s+deh|hm+|hmm+|sip|sip\s+deh|k|iya|iya\s+deh|gt|oh\s+gitu|o\s+gt|emg|gpp|ywdh|yaudah|ydh|yowes|terserah|serah)\.?$",
            re.IGNORECASE,
        )
        text_msgs = [m for m in self.messages if m.message_type == MessageType.TEXT]
        dry_counts: Dict[str, int] = defaultdict(int)
        total_counts: Dict[str, int] = defaultdict(int)

        for m in text_msgs:
            total_counts[m.sender] += 1
            if dry_re.match(m.content.strip()):
                dry_counts[m.sender] += 1

        demand_withdraw_episodes = 0
        i = 0
        while i < len(text_msgs) - 1:
            # Demand: >= 2 consecutive messages from same sender containing at least 1 question or negative marker
            j = i
            has_push = False
            while j < len(text_msgs) and text_msgs[j].sender == text_msgs[i].sender:
                _, n_hit = _extract_lexical_signals(text_msgs[j].content)
                if text_msgs[j].is_question or n_hit > 0:
                    has_push = True
                j += 1
            burst_len = j - i
            if burst_len >= 2 and has_push and j < len(text_msgs):
                nxt = text_msgs[j]
                gap_hrs = (nxt.timestamp - text_msgs[j - 1].timestamp).total_seconds() / 3600.0
                if dry_re.match(nxt.content.strip()) or gap_hrs >= 4.0:
                    demand_withdraw_episodes += 1
            i = j if j > i else i + 1

        per_sender = {}
        for p in self.participants:
            tot = total_counts.get(p, 0)
            dry = dry_counts.get(p, 0)
            per_sender[p] = {
                "total_messages": tot,
                "dry_text_count": dry,
                "dry_text_pct": round(dry / tot * 100, 1) if tot > 0 else 0.0,
            }

        total_dry = sum(dry_counts.values())
        overall_dry_pct = round(total_dry / max(len(text_msgs), 1) * 100, 1)
        findings = {
            "total_text_messages": len(text_msgs),
            "total_dry_texts": total_dry,
            "overall_dry_text_pct": overall_dry_pct,
            "demand_withdraw_episodes": demand_withdraw_episodes,
            "per_sender": per_sender,
            "limitations": [
                "Balasan singkat seperti 'ok' atau 'iya' untuk logistik/janji bertemu bukan selalu dry text emosional.",
                "Jeda >= 4 jam bisa terjadi karena jam kerja/tidur, bukan silent treatment yang disengaja.",
            ],
        }
        insight = (
            f"Persentase balasan sangat singkat (dry text): **{overall_dry_pct}%** ({total_dry} pesan). "
            f"Terdeteksi **{demand_withdraw_episodes}** momen kejar-tarik (demand-withdraw)."
        )
        recommendation = (
            "Jika pola kejar-tarik sering muncul, bedakan antara kelelahan digital (butuh jeda istirahat) "
            "dengan menghindar dari masalah dengan memberi kabar singkat seperti 'lagi capek, kita bahas nanti ya'."
        )
        return AnalysisResult(
            key=AnalysisKey.DEMAND_WITHDRAW_DRY_TEXT,
            name="Dry Text & Pola Kejar-Tarik (Demand-Withdraw)",
            description="Mengukur frekuensi balasan singkat (dry text) dan momen kejar-tarik (Mosley et al., 2025; Pollmann et al., 2020).",
            findings=findings,
            insight=insight,
            recommendation=recommendation,
        )

    def analyze_shared_humor_affection(self) -> AnalysisResult:
        """Hitung tawa berbalas (shared laughter) dan ekspresi afeksi hangat (Hall, 2017; Coyne et al., 2011)."""
        humor_re = re.compile(
            r"(?<!\w)(?:w[wk]{3,}|ha(?:ha)+h?|he(?:he)+h?|hi(?:hi)+h?|xi(?:xi)+|kwkw+|awok(?:awok)+|ngakak+)(?!\w)|😂|🤣|😆",
            re.IGNORECASE,
        )
        affection_re = re.compile(
            r"(?<!\w)(?:sayang+|syng+|syg+|sygku|ayang|ay|beb|bebe|bub|say|babe|yank|cinta|lov|luv|love|kangen|kgn|rindu|gemes|lucu+|makasih+|makasi|mksh|mksih|terima\s+kasih|tq|ty|semangat|peluk|hug|miss\s+you|hati-?hati|ati2|kabarin\s+ya|selamat\s+sampai|jangan\s+lupa\s+makan)(?!\w)|❤️|🥰|😘|🤗",
            re.IGNORECASE,
        )
        text_msgs = [m for m in self.messages if m.message_type == MessageType.TEXT]
        humor_msgs = 0
        affection_msgs = 0
        reciprocal_laughter = 0

        for idx, m in enumerate(text_msgs):
            is_h = bool(humor_re.search(m.content))
            is_a = bool(affection_re.search(m.content))
            if is_h:
                humor_msgs += 1
                for nxt in text_msgs[idx + 1: idx + 4]:
                    if nxt.sender != m.sender and humor_re.search(nxt.content):
                        reciprocal_laughter += 1
                        break
            if is_a:
                affection_msgs += 1

        humor_pct = round(humor_msgs / max(len(text_msgs), 1) * 100, 1)
        findings = {
            "total_text_messages": len(text_msgs),
            "humor_messages": humor_msgs,
            "humor_pct": humor_pct,
            "reciprocal_laughter_count": reciprocal_laughter,
            "affection_messages": affection_msgs,
            "limitations": [
                "Penanda tawa teks (wkwk, haha, 😂) tidak selalu membedakan tawa tulus vs tawa canggung/sarkastik.",
            ],
        }
        insight = (
            f"Terdeteksi **{humor_msgs}** pesan bernada humor/tawa ({humor_pct}%), dengan **{reciprocal_laughter}** momen tawa berbalas "
            f"serta **{affection_msgs}** pesan ekspresi afeksi hangat."
        )
        recommendation = (
            "Meta-analisis Hall (2017) menunjukkan humor positif bersama berkaitan erat dengan kepuasan hubungan. "
            "Jaga ruang bercanda ringan di sela kesibukan harian."
        )
        return AnalysisResult(
            key=AnalysisKey.SHARED_HUMOR_AFFECTION,
            name="Humor Bersama & Kehangatan Ringan",
            description="Mengukur tawa berbalas (shared laughter) dan ekspresi afeksi hangat (Hall, 2017; Coyne et al., 2011).",
            findings=findings,
            insight=insight,
            recommendation=recommendation,
        )

    def run_selected(self, selected_keys: Optional[Sequence[str]] = None) -> List[AnalysisResult]:
        """Jalankan hanya variabel analisis yang dipilih pengguna (default: semua variabel standar)."""
        if selected_keys is None:
            return self.run_all()

        dispatch = {
            AnalysisKey.RELATIONSHIP_STAGE: self.analyze_relationship_stage,
            AnalysisKey.INITIATION_BALANCE: self.analyze_balance,
            AnalysisKey.RESPONSE_TIME: self.analyze_response_time,
            AnalysisKey.MESSAGE_LENGTH: self.analyze_message_length,
            AnalysisKey.QUESTION_PATTERNS: self.analyze_questions,
            AnalysisKey.REPETITION_PATTERNS: self.analyze_repetition,
            AnalysisKey.VALIDATION_SEEKING: self.analyze_validation_seeking,
            AnalysisKey.DOUBLE_TEXT: self.analyze_after_read,
            AnalysisKey.EMOTION_TIMELINE: self.analyze_emotion_timeline,
            AnalysisKey.LINGUISTIC_STYLE_MATCHING: self.analyze_linguistic_style_matching,
            AnalysisKey.CONFLICT_REPAIR_RATIO: self.analyze_conflict_repair_ratio,
            AnalysisKey.RESPONSIVENESS_CLOSENESS: self.analyze_responsiveness_closeness,
            AnalysisKey.DEMAND_WITHDRAW_DRY_TEXT: self.analyze_demand_withdraw_dry_text,
            AnalysisKey.SHARED_HUMOR_AFFECTION: self.analyze_shared_humor_affection,
        }
        results: List[AnalysisResult] = []
        seen = set()
        for k in selected_keys:
            if k in dispatch and k not in seen:
                seen.add(k)
                results.append(dispatch[k]())
        return results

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
