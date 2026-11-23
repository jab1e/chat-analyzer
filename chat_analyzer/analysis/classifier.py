"""Heuristic relationship communication pattern classifier."""

from collections import defaultdict
import re
from typing import Dict, List, Optional, Sequence, Tuple

from ..models import Message, MessageType, RelationshipStage
from .segmentation import SegmentationConfig, SegmentationResult, segment_conversation


def _resolve_segmentation(
    messages: Sequence[Message],
    all_messages: Optional[Sequence[Message]] = None,
    segmentation_config: Optional[SegmentationConfig] = None,
    segmentation_result: Optional[SegmentationResult] = None,
) -> Tuple[SegmentationResult, str]:
    """Validate optional all_messages/segmentation_result and return (SegmentationResult, scope)."""
    if all_messages is not None:
        text_projection = [m for m in all_messages if m.message_type == MessageType.TEXT]
        if len(text_projection) != len(messages) or any(
            a != b for a, b in zip(text_projection, messages)
        ):
            raise ValueError(
                "all_messages TEXT projection does not match messages in length, order, and Message equality."
            )
        seg_input: Sequence[Message] = all_messages
        scope = "all_messages"
    else:
        seg_input = messages
        scope = "messages_argument_only"

    if segmentation_result is not None:
        if segmentation_config is not None and segmentation_result.config != segmentation_config:
            raise ValueError(
                "Injected segmentation_result.config does not match provided segmentation_config."
            )
        if segmentation_result.total_input_messages != len(seg_input):
            raise ValueError(
                f"Injected segmentation_result.total_input_messages ({segmentation_result.total_input_messages}) "
                f"does not match segmentation input length ({len(seg_input)})."
            )
        for ep in segmentation_result.episodes:
            if len(ep.activity_message_indices) != len(ep.activity_message_ids):
                raise ValueError(
                    f"Episode {ep.episode_id} has mismatched activity_message_indices "
                    f"({len(ep.activity_message_indices)}) and activity_message_ids "
                    f"({len(ep.activity_message_ids)})."
                )
            for idx, mid in zip(ep.activity_message_indices, ep.activity_message_ids):
                if not (0 <= idx < len(seg_input)):
                    raise ValueError(
                        f"Episode {ep.episode_id} activity index {idx} is out of bounds "
                        f"for input length {len(seg_input)}."
                    )
                if seg_input[idx].message_id != mid:
                    raise ValueError(
                        f"Episode {ep.episode_id} activity message_id at index {idx} does not match input."
                    )
        return segmentation_result, scope

    return segment_conversation(seg_input, config=segmentation_config), scope


class RelationshipClassifier:
    """Klasifikasi tingkat kesesuaian status hubungan berdasarkan pola komunikasi"""

    def __init__(
        self,
        messages: List[Message],
        participants: List[str],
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

    def _build_non_dyad_evidence(self) -> Dict:
        seg = self.segmentation_result
        if self.messages:
            duration_days = (self.messages[-1].timestamp - self.messages[0].timestamp).days
        else:
            duration_days = 0
        return {
            'participants': list(self.participants),
            'participant_a': None,
            'participant_b': None,
            'duration_days': duration_days,
            'total_messages': len(self.messages),
            'gap_observed_openings_a': 0,
            'gap_observed_openings_b': 0,
            'initiation_ratio': 0.0,
            'initiation_ratio_available': False,
            'initiation_ratio_unavailable_reason': 'requires_exactly_two_participants',
            'episode_count': len(seg.episodes),
            'left_censored_episode_count': seg.left_censored_episode_count,
            'episode_gap_minutes': seg.config.episode_gap_minutes,
            'speaker_transition_count': len(seg.transitions),
            'segmentation_input_scope': self.segmentation_input_scope,
            'classification_available': False,
            'classification_unavailable_reason': 'requires_exactly_two_participants',
        }

    def classify(self) -> RelationshipStage:
        """Klasifikasikan stage hubungan berdasarkan bukti komunikasi"""
        if len(self.participants) != 2:
            return RelationshipStage(
                stage='undefined',
                confidence=0.0,
                evidence=self._build_non_dyad_evidence(),
                description="Klasifikasi pola komunikasi tidak tersedia (membutuhkan tepat dua peserta unik).",
                communication_implications=[]
            )

        a, b = self.participants[0], self.participants[1]

        # Hitung metrik kunci
        metrics = self._compute_metrics(a, b)

        # Scoring untuk setiap stage
        scores = self._score_stages(metrics)

        # Pilih stage dengan skor tertinggi
        best_stage = max(scores, key=scores.get)
        confidence = scores[best_stage] / sum(scores.values()) if sum(scores.values()) > 0 else 0

        return RelationshipStage(
            stage=best_stage,
            confidence=round(confidence, 2),
            evidence=metrics,
            description=RelationshipStage.STAGE_LABELS.get(best_stage, best_stage),
            communication_implications=self._get_implications(best_stage, metrics)
        )

    def _compute_metrics(self, a: str, b: str) -> Dict:
        """Hitung metrik komunikasi untuk klasifikasi"""
        rt_a, rt_b = [], []
        count_a = count_b = 0
        q_a = q_b = 0
        dt_a = dt_b = 0
        val_a = val_b = 0
        pos_a = pos_b = 0
        neg_a = neg_b = 0

        seg = self.segmentation_result
        gap_openings = dict(seg.gap_observed_episode_openings_by_sender)
        init_a = gap_openings.get(a, 0)
        init_b = gap_openings.get(b, 0)

        for i in range(len(self.messages)):
            msg = self.messages[i]
            if msg.sender == a:
                count_a += 1
                if msg.is_question:
                    q_a += 1
            else:
                count_b += 1
                if msg.is_question:
                    q_b += 1

            if i > 0:
                prev = self.messages[i-1]
                if prev.sender != msg.sender:
                    delta = (msg.timestamp - prev.timestamp).total_seconds() / 60
                    if delta <= 1440:
                        if msg.sender == a:
                            rt_a.append(delta)
                        else:
                            rt_b.append(delta)

        for sender, dt_var in [(a, 'dt_a'), (b, 'dt_b')]:
            current_seq = []
            for msg in self.messages:
                if msg.sender == sender:
                    current_seq.append(msg)
                else:
                    if len(current_seq) >= 2:
                        gaps = [(current_seq[j+1].timestamp - current_seq[j].timestamp).total_seconds()/60
                                for j in range(len(current_seq)-1)]
                        if all(g < 30 for g in gaps):
                            if sender == a:
                                dt_a += 1
                            else:
                                dt_b += 1
                    current_seq = []

        val_patterns = [
            r'(sayang|cinta|love).*?(kan\?|yah\?|right\?)',
            r'(kamu|you).*?(sayang|cinta|love).*?(aku|me|saya)',
            r'(benar|betul|ya).*?(kan|yah|right)\?',
        ]
        for msg in self.messages:
            content = msg.content
            for pat in val_patterns:
                if re.search(pat, content, re.IGNORECASE):
                    if msg.sender == a:
                        val_a += 1
                    else:
                        val_b += 1
                    break

        pos_words = ['senang', 'bahagia', 'syukur', 'cinta', 'sayang', 'love', 'happy', 'great', 'good', 'mantap', 'keren', 'bagus', 'hebat', 'terima kasih', 'makasih', 'thanks', 'senyum', 'tawa', 'haha', 'wkwk', '😊', '😍', '❤️', '🥰', '😘']
        neg_words = ['sedih', 'kecewa', 'marah', 'sakit', 'pusing', 'stress', 'capek', 'lelah', 'bosan', 'jenuh', 'benci', 'munyak', 'tolol', 'bodoh', 'goblok', 'anjing', 'bangsat', 'fuck', 'shit', 'damn', '😭', '😢', '😡', '😤', '💔', '😞', '😔']

        for msg in self.messages:
            cl = msg.content.lower()
            pos = sum(cl.count(w) for w in pos_words)
            neg = sum(cl.count(w) for w in neg_words)
            if msg.sender == a:
                pos_a += pos
                neg_a += neg
            else:
                pos_b += pos
                neg_b += neg

        if self.messages:
            start = self.messages[0].timestamp
            end = self.messages[-1].timestamp
            duration_days = (end - start).days
        else:
            duration_days = 0

        total_a = sum(1 for m in self.messages if m.sender == a)
        total_b = sum(1 for m in self.messages if m.sender == b)

        if init_b > 0:
            initiation_ratio = round(init_a / init_b, 2)
            initiation_ratio_available = True
            unavailable_reason = None
        elif init_a > 0:
            initiation_ratio = float('inf')
            initiation_ratio_available = True
            unavailable_reason = None
        else:
            initiation_ratio = 0.0
            initiation_ratio_available = False
            unavailable_reason = 'no_gap_observed_openings'

        return {
            'participants': [a, b],
            'participant_a': a,
            'participant_b': b,
            'duration_days': duration_days,
            'total_messages': len(self.messages),
            'msg_ratio': round(total_a / total_b, 2) if total_b > 0 else 0,
            'gap_observed_openings_a': init_a,
            'gap_observed_openings_b': init_b,
            'initiation_ratio': initiation_ratio,
            'initiation_ratio_available': initiation_ratio_available,
            'initiation_ratio_unavailable_reason': unavailable_reason,
            'episode_count': len(seg.episodes),
            'left_censored_episode_count': seg.left_censored_episode_count,
            'episode_gap_minutes': seg.config.episode_gap_minutes,
            'speaker_transition_count': len(seg.transitions),
            'segmentation_input_scope': self.segmentation_input_scope,
            'avg_response_a': round(sum(rt_a)/len(rt_a), 1) if rt_a else 0,
            'avg_response_b': round(sum(rt_b)/len(rt_b), 1) if rt_b else 0,
            'response_asymmetry': round(abs((sum(rt_a)/len(rt_a) if rt_a else 0) - (sum(rt_b)/len(rt_b) if rt_b else 0)), 1),
            'double_text_a': dt_a,
            'double_text_b': dt_b,
            'validation_a': val_a,
            'validation_b': val_b,
            'questions_a': q_a,
            'questions_b': q_b,
            'pos_ratio_a': round(pos_a/(pos_a+neg_a), 2) if (pos_a+neg_a) > 0 else 0.5,
            'pos_ratio_b': round(pos_b/(pos_b+neg_b), 2) if (pos_b+neg_b) > 0 else 0.5,
        }

    def _score_stages(self, metrics: Dict) -> Dict[str, float]:
        """Scoring berbasis bukti untuk setiap stage hubungan"""
        scores = defaultdict(float)

        dur = metrics['duration_days']
        resp_asym = metrics['response_asymmetry']
        dt_a, dt_b = metrics['double_text_a'], metrics['double_text_b']
        val_a, val_b = metrics['validation_a'], metrics['validation_b']
        pos_a, pos_b = metrics['pos_ratio_a'], metrics['pos_ratio_b']
        msg_ratio = metrics['msg_ratio']

        avg_dt = (dt_a + dt_b) / 2
        avg_val = (val_a + val_b) / 2
        avg_pos = (pos_a + pos_b) / 2

        if resp_asym > 60:
            scores['situationship'] += 2.5
        if avg_dt > 2:
            scores['situationship'] += 2.0
        if avg_val > 3:
            scores['situationship'] += 1.5
        if 0.3 < avg_pos < 0.7:
            scores['situationship'] += 1.0
        if dur > 60:
            scores['situationship'] += 1.0

        if resp_asym < 30:
            scores['dating_casual'] += 1.5
        if avg_dt < 1:
            scores['dating_casual'] += 1.0
        if avg_val < 2:
            scores['dating_casual'] += 1.0
        if dur < 90:
            scores['dating_casual'] += 1.0
        if avg_pos > 0.6:
            scores['dating_casual'] += 0.5

        if 0.7 < msg_ratio < 1.4:
            scores['dating_exclusive'] += 2.0
        if resp_asym < 30:
            scores['dating_exclusive'] += 1.5
        if avg_dt < 1:
            scores['dating_exclusive'] += 1.0
        if dur > 90:
            scores['dating_exclusive'] += 1.0
        if avg_pos > 0.6:
            scores['dating_exclusive'] += 1.0

        if dur > 365:
            scores['committed'] += 2.0
        if avg_dt < 1:
            scores['committed'] += 1.5
        if avg_val < 2:
            scores['committed'] += 2.0
        if avg_pos > 0.7:
            scores['committed'] += 1.0
        if resp_asym < 60:
            scores['committed'] += 1.0

        if avg_val > 5 and resp_asym > 60:
            scores['on_off'] += 1.5
        if 0.2 < avg_pos < 0.5:
            scores['on_off'] += 1.0

        total = sum(scores.values())
        if total > 0:
            return {k: v/total for k, v in scores.items()}
        return dict(scores)

    def _get_implications(self, stage: str, metrics: Dict) -> List[str]:
        """Implikasi komunikasi untuk setiap pola (deskriptif, bukan diagnostik)"""
        if stage == 'situationship':
            return [
                "Ambiguitas status → komunikasi cenderung 'menguji air' bukan membangun koneksi mendalam",
                "Double-text & validasi berulang = respons wajar terhadap ketidakpastian relasional, bukan kekurangan karakter",
                "Response time asimetris sering mencerminkan perbedaan tingkat investasi emosional, bukan ketidakminatan",
                "Risiko: breadcrumbing (satu pihak memberi cukup perhatian untuk mempertahankan, tidak cukup untuk komitmen eksplisit)",
                "Perlu: percakapan eksplisit tentang ekspektasi relasional sebelum pola ini menjadi default",
                "Referensi: Christensen & Malae (2026) - situationship sebagai bentuk liminal yang memerlukan label eksplisit"
            ]
        elif stage == 'dating_casual':
            return [
                "Pola komunikasi relatif seimbang, tekanan rendah",
                "Cocok untuk fase mengenali satu sama lain tanpa ekspektasi tinggi",
                "Risiko: bisa terjebak di fase ini jika tidak ada progres menuju kejelasan komitmen",
                "Perlu: check-in berkala apakah kedua pihak menginginkan hal yang sama"
            ]
        elif stage == 'dating_exclusive':
            return [
                "Pola komunikasi komitmen: inisiasi seimbang, respons konsisten",
                "Kepercayaan terbangun → kebutuhan validasi eksternal berkurang",
                "Perlu: mempertahankan kualitas komunikasi, menghindari rasa puas diri (complacency)"
            ]
        elif stage == 'committed':
            return [
                "Pola komunikasi efisien: toleran keterlambatan, validasi eksternal rendah",
                "Komunikasi fungsional, bukan performatif",
                "Perlu: tetap berinvestasi pada koneksi emosional, menghindari rutinitas yang menguras"
            ]
        elif stage == 'on_off':
            return [
                "Siklus konflik-rekonseilasi menciptakan ketidakstabilan emosional",
                "Validasi tinggi saat rekonseilasi, penarikan diri saat konflik",
                "Perlu: memutus siklus dengan bantuan profesional atau keputusan bersih"
            ]
        return [
            "Pola tidak jelas → butuh observasi lebih lama atau konteks tambahan"
        ]
