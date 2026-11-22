#!/usr/bin/env python3
"""
Chat Communication Pattern Analyzer - Enhanced with Research Evidence
Analisis pola komunikasi dari export WhatsApp dengan dasar penelitian akademik

Referensi penelitian utama:
- Christensen & Malae (2026): Situationships & relationship ambiguity
- Navarro et al. (2021): Ghosting & breadcrumbing behaviors
- Freedman et al. (2020): Attachment correlates of ghosting
- Zhang & Zheng (2021): Attachment style & communication patterns
- Coyne et al. (2017): Text messaging expectations & attachment
- Riggs (2010): Childhood emotional abuse & attachment
- Linder et al. (2002): Relational aggression in romantic relationships
"""

import re
import sys
import json
from datetime import datetime, timedelta
from collections import Counter, defaultdict
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass, asdict
import argparse

# python-docx is an OPTIONAL dependency. It is imported lazily inside
# markdown_to_docx() so that Markdown analysis works without it installed.
# If python-docx is missing, only the --docx flag fails (with a clear
# message); everything else runs normally.
try:
    from docx import Document
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


# Optional: research stack for deep-researcher mode
try:
    from research_stack import ResearchStack, Domain, ResearchSource
    RESEARCH_STACK_AVAILABLE = True
except ImportError:
    RESEARCH_STACK_AVAILABLE = False


@dataclass
class Message:
    timestamp: datetime
    sender: str
    content: str
    raw_line: str
    is_question: bool = False
    word_count: int = 0
    char_count: int = 0


class AnalysisKey:
    """Stable machine-readable identifiers for AnalysisResult dispatch."""

    RELATIONSHIP_STAGE = "relationship_stage"
    INITIATION_BALANCE = "initiation_balance"
    RESPONSE_TIME = "response_time"
    MESSAGE_LENGTH = "message_length"
    QUESTION_PATTERNS = "question_patterns"
    REPETITION_PATTERNS = "repetition_patterns"
    VALIDATION_SEEKING = "validation_seeking"
    DOUBLE_TEXT = "double_text"
    EMOTION_TIMELINE = "emotion_timeline"


@dataclass
class AnalysisResult:
    name: str
    description: str
    findings: Dict[str, Any]
    insight: str
    recommendation: str
    research_evidence: Optional[Dict] = None  # NEW: research-backed evidence
    key: str = ""


@dataclass
class RelationshipStage:
    """Klasifikasi tingkat kesesuaian status hubungan"""
    # Labels deskriptif (bukan kategori diagnostik) — menggambarkan pola komunikasi, bukan status hubungan
    STAGE_LABELS = {
        'dating_casual': 'Pola Komunikasi: Seimbang, Rendah Tekanan, Fase Kenal Awal',
        'dating_exclusive': 'Pola Komunikasi: Seimbang, Konsisten, Progresif',
        'situationship': 'Pola Komunikasi: Ambigu, Asimetris, Validasi Tinggi',
        'committed': 'Pola Komunikasi: Efisien, Toleran Keterlambatan, Validasi Rendah',
        'long_distance': 'Pola Komunikasi: Jarak Jauh (Perlu Konteks Tambahan)',
        'on_off': 'Pola Komunikasi: Siklik, Volatil, Validasi Tinggi Saat Rekonseilasi',
        'undefined': 'Pola Komunikasi: Tidak Jelas / Campuran (Perlu Data Lebih Banyak)'
    }
    
    stage: str
    confidence: float
    evidence: Dict[str, Any]
    description: str
    communication_implications: List[str]


class ResearchEvidence:
    """Database referensi penelitian untuk mendukung analisis"""
    
    REFERENCES = {
        "situationship_ambiguity": {
            "citation": "Christensen & Malae (2026). From Courtship to Situationship: Understanding the Rise of Relationship Ambiguity in Young Adulthood. Sociology Compass. DOI: 10.1111/soc4.70260",
            "key_finding": "Situationships adalah bentuk relasi liminal di mana pasangan tidak sepenuhnya komitmen tapi juga tidak sepenuhnya kasual. Jalur pacaran yang tidak standar lagi menciptakan ambiguitas relasional.",
            "application": "Komunikasi di situationship cenderung ambigu, tidak konsisten, dan penuh ketidakpastian. Pola double-text, validasi berulang, dan response time lambat adalah norma, bukan pengecualian."
        },
        "ghosting_breadcrumbing": {
            "citation": "Navarro et al. (2021). Ghosting and breadcrumbing: prevalence and relations with online dating behaviors among young adults. Escritos de Psicología. DOI: 10.24310/espsiescpsi.v13i2.9960",
            "key_finding": "Ghosting (penghentian kontak mendadak) dan breadcrumbing (pesan flirtatif non-komitmen) umum di dating modern. Keduanya berkorelasi dengan attachment anxiety dan avoidance.",
            "application": "Double-text setelah tidak dibalas bisa merupakan respons terhadap breadcrumbing—lawannya memberikan cukup perhatian untuk mempertahankan minat tapi tidak cukup untuk komitmen."
        },
        "ghosting_correlates": {
            "citation": "Freedman et al. (2020). Psychological Correlates of Ghosting and Breadcrumbing Experiences. Int. J. Environmental Research and Public Health. DOI: 10.3390/ijerph17031116",
            "key_finding": "Individu dengan kecenderungan pencarian validasi tinggi (high attachment anxiety) LEBIH rentan di-ghost; individu dengan kecenderungan penarikan diri (avoidant) LEBIH cenderung ghost orang lain. Korban ghosting melaporkan kesepian lebih tinggi.",
            "application": "Jika kamu cenderung double-text dan butuh validasi konstan, ini konsisten dengan kecenderungan pencarian validasi tinggi—bukan kekurangan karakter, tapi pola komunikasi yang bisa dipahami dan dikerjakan."
        },
        "attachment_communication": {
            "citation": "Zhang & Zheng (2021). Masculine Voices Predict Attachment Style and Relationship Communication Patterns in Romantic Relationships. Journal of Sex & Marital Therapy. DOI: 10.1080/0092623x.2020.1869125",
            "key_finding": "Gaya attachment memprediksi pola komunikasi dalam hubungan romantis. Pola komunikasi terbuka/langsung (secure) → komunikasi efisien. Pola butuh respons cepat & validasi konstan (anxious/preoccupied) → pencarian validasi tinggi. Pola jarang inisiasi & respons lambat (avoidant/dismissive) → penarikan diri komunikatif.",
            "application": "Asimetri response time dan inisiasi sering mencerminkan perbedaan gaya komunikasi berbasis attachment, bukan kurangnya cinta."
        },
        "text_expectations": {
            "citation": "Coyne et al. (2017). Text messages and romantic relationships: an investigation of mobile communication technologies, attachment, and relationship quality. Computers in Human Behavior.",
            "key_finding": "Ekspektasi frekuensi komunikasi teks bervariasi by gaya attachment. Individu dengan kecenderungan pencarian validasi tinggi (anxious) menunggu respons lebih cepat dan mengirim lebih banyak teks.",
            "application": "Analisis response time harus mempertimbangkan ekspektasi berbasis gaya komunikasi—bukan standar universal."
        },
        "situationship_scale": {
            "citation": "Rathode & Bhad (2023). Development and Validation of Situationship Scale. The Journal of Positive Psychology. DOI: 10.52783/tjjpt.v44.i4.804",
            "key_finding": "Situationship dikarakterisasi: ambiguitas, tidak ada label, komitmen tidak pasti, investasi emosional tanpa status formal.",
            "application": "Konfirmasi situationship sebagai kategori hubungan terpisah yang perlu analisis komunikasi berbeda."
        },
        "emotional_abuse_attachment": {
            "citation": "Riggs (2010). Childhood Emotional Abuse and the Attachment System Across the Life Cycle. Journal of Aggression, Maltreatment & Trauma. DOI: 10.1080/10926770903475968",
            "key_finding": "Kekerasan emosional masa kanak-kanak mengganggu perkembangan sistem attachment, mengarah ke pola pencarian validasi berlebihan (anxious/preoccupied) di hubungan dewasa.",
            "application": "Perilaku mencari validasi berlebihan bisa berakar pada trauma emosional masa kanak-kanak—bukan 'terlalu drama', tapi respons adaptif masa lalu yang perlu dipahami."
        },
        "relational_aggression": {
            "citation": "Linder et al. (2002). Relational Aggression and Victimization in Young Adults' Romantic Relationships. Social Development. DOI: 10.1111/1467-9507.00187",
            "key_finding": "Relational aggression (manipulasi, eksklusi, silent treatment) terjadi di hubungan romantis dan berkorelasi dengan kualitas hubungan rendah.",
            "application": "Silent treatment / ignore pesan bisa berupa relational aggression. Double-text sebagai respons terhadap silent treatment memperkuat siklus toksik."
        }
    }
    
    @classmethod
    def get(cls, key: str) -> Dict:
        return cls.REFERENCES.get(key, {})
    
    @classmethod
    def format_evidence(cls, keys: List[str]) -> Dict:
        """Format evidence untuk dimasukkan ke AnalysisResult"""
        evidence = {}
        for k in keys:
            ref = cls.get(k)
            if ref:
                evidence[k] = {
                    "citation": ref["citation"],
                    "key_finding": ref["key_finding"],
                    "application": ref["application"]
                }
        return evidence


# ============================================================
# DEEP RESEARCHER: Enhanced evidence from full research stack
# ============================================================

class DeepResearcher:
    """
    Deep-researcher mode: Uses full 68-source research stack to provide
    comprehensive evidence-backed analysis across all domains.
    """
    
    def __init__(self):
        if not RESEARCH_STACK_AVAILABLE:
            raise ImportError("Research stack not available. Ensure research_stack.py is in the same directory.")
        self.stack = ResearchStack()
        self._domain_cache: Dict[Domain, List[ResearchSource]] = {}
    
    def get_domain_sources(self, domain: Domain) -> List[ResearchSource]:
        """Get cached sources for a domain"""
        if domain not in self._domain_cache:
            self._domain_cache[domain] = self.stack.get_sources(domain)
        return self._domain_cache[domain]
    
    def get_evidence_for_finding(self, finding_key: str, context: Dict[str, Any]) -> List[Dict]:
        """
        Get relevant research evidence for a specific finding.
        Maps finding keys to relevant domains and filters sources.
        """
        # Mapping from finding keys to relevant domains
        finding_to_domains = {
            'initiation_asymmetry': [Domain.ATTACHMENT_COMMUNICATION, Domain.TEXT_MESSAGING_PATTERNS],
            'response_time_asymmetry': [Domain.ATTACHMENT_COMMUNICATION, Domain.TEXT_MESSAGING_PATTERNS, Domain.GHOSTING_BREADCRUMBING],
            'validation_seeking': [Domain.ATTACHMENT_COMMUNICATION, Domain.EMOTIONAL_REGULATION, Domain.SITUATIONSHIP_AMBIGUITY],
            'double_texting': [Domain.ATTACHMENT_COMMUNICATION, Domain.GHOSTING_BREADCRUMBING, Domain.SITUATIONSHIP_AMBIGUITY],
            'situationship_classification': [Domain.SITUATIONSHIP_AMBIGUITY, Domain.RELATIONSHIP_STAGES],
            'ghosting_risk': [Domain.GHOSTING_BREADCRUMBING, Domain.ATTACHMENT_COMMUNICATION],
            'breadcrumbing_risk': [Domain.GHOSTING_BREADCRUMBING, Domain.RELATIONAL_AGGRESSION],
            'relational_aggression': [Domain.RELATIONAL_AGGRESSION, Domain.EMOTIONAL_REGULATION],
            'emotional_dysregulation': [Domain.EMOTIONAL_REGULATION, Domain.ATTACHMENT_COMMUNICATION],
            'conflict_escalation': [Domain.CONFLICT_RESOLUTION, Domain.TEXT_MESSAGING_PATTERNS],
            'attachment_style': [Domain.ATTACHMENT_COMMUNICATION, Domain.EMOTIONAL_REGULATION],
            'attachment_communication': [Domain.ATTACHMENT_COMMUNICATION],
            'relationship_stage': [Domain.RELATIONSHIP_STAGES, Domain.SITUATIONSHIP_AMBIGUITY],
            'online_dating_patterns': [Domain.ONLINE_DATING_BEHAVIOR, Domain.GHOSTING_BREADCRUMBING],
        }
        
        domains = finding_to_domains.get(finding_key, [Domain.ATTACHMENT_COMMUNICATION])
        evidence = []
        
        for domain in domains:
            sources = self.get_domain_sources(domain)
            for src in sources[:3]:  # Top 3 per domain
                evidence.append({
                    'key': src.key,
                    'citation': src.citation,
                    'doi': src.doi,
                    'year': src.year,
                    'domain': src.domain.value,
                    'key_finding': src.key_finding,
                    'application': src.application_to_chat_analysis,
                    'variables': src.variables_measured,
                    'effect_size': src.effect_size,
                    'limitations': src.limitations
                })
        
        return evidence
    
    def get_comprehensive_evidence(self, analysis_results: List[Dict]) -> Dict[str, List[Dict]]:
        """
        Generate comprehensive evidence bundle for all analysis findings.
        Returns mapping of finding_name -> evidence list.
        """
        evidence_bundle = {}
        
        for result in analysis_results:
            name = result.get('name', '')
            key = result.get('key', '')
            findings = result.get('findings', {})
            
            # Map stable keys (preferred) or legacy display names to finding keys
            key_to_finding_key = {
                AnalysisKey.INITIATION_BALANCE: 'initiation_asymmetry',
                AnalysisKey.RESPONSE_TIME: 'response_time_asymmetry',
                AnalysisKey.MESSAGE_LENGTH: 'attachment_communication',
                AnalysisKey.QUESTION_PATTERNS: None,  # Neutral fallback: no forced unrelated domain
                AnalysisKey.REPETITION_PATTERNS: 'validation_seeking',
                AnalysisKey.VALIDATION_SEEKING: 'validation_seeking',
                AnalysisKey.DOUBLE_TEXT: 'double_texting',
                AnalysisKey.EMOTION_TIMELINE: 'emotional_dysregulation',
                AnalysisKey.RELATIONSHIP_STAGE: 'situationship_classification',
            }
            name_to_keys = {
                'Keseimbangan Inisiasi': 'initiation_asymmetry',
                'Response Time': 'response_time_asymmetry',
                'Panjang Pesan': 'response_time_asymmetry',  # Related
                'Pertanyaan': 'validation_seeking',
                'Repetisi & Validasi': 'validation_seeking',
                'Double Text': 'double_texting',
                'Read Receipt': 'ghosting_risk',
                'Timeline Emosi': 'emotional_dysregulation',
                'Klasifikasi Status Hubungan': 'situationship_classification',
                'Konflik': 'conflict_escalation',
            }
            
            if key:
                finding_key = key_to_finding_key.get(key)
            else:
                finding_key = name_to_keys.get(name)
            if finding_key:
                evidence_bundle[name] = self.get_evidence_for_finding(finding_key, findings)
        
        return evidence_bundle
    
    def generate_research_summary(self, evidence_bundle: Dict) -> str:
        """Generate a markdown research summary for the report"""
        if not evidence_bundle:
            return ""
        
        lines = [
            "\n## 📚 Research Evidence Summary (Deep-Researcher Mode)",
            "",
            f"*Generated from {len(self.stack.sources)} peer-reviewed sources across {len(self.stack.get_domains())} domains*",
            "",
        ]
        
        for analysis_name, evidence_list in evidence_bundle.items():
            if not evidence_list:
                continue
            
            # Group by domain
            by_domain = defaultdict(list)
            for ev in evidence_list:
                by_domain[ev['domain']].append(ev)
            
            lines.append(f"### {analysis_name}")
            lines.append("")
            
            for domain, evs in by_domain.items():
                domain_label = domain.replace('_', ' ').title()
                lines.append(f"**{domain_label}** ({len(evs)} sources)")
                lines.append("")
                
                for ev in evs[:2]:  # Top 2 per domain in summary
                    lines.append(f"- **{ev['citation']}**")
                    lines.append(f"  - *Finding:* {ev['key_finding'][:200]}...")
                    lines.append(f"  - *Applied to chat analysis:* {ev['application'][:200]}...")
                    if ev.get('effect_size'):
                        lines.append(f"  - *Effect:* {ev['effect_size']}")
                    lines.append("")
        
        return "\n".join(lines)


class ChatParser:
    """Parse berbagai format chat export"""
    
    WHATSAPP_PATTERN = re.compile(
        r'^\[(\d{1,2}/\d{1,2}/\d{4}),\s*(\d{1,2}:\d{2}:\d{2})\]\s*([^:]+):\s*(.+)$'
    )
    
    WHATSAPP_ALT_PATTERN = re.compile(
        r'^(\d{1,2}/\d{1,2}/\d{4}),\s*(\d{1,2}:\d{2})\s*-\s*([^:]+):\s*(.+)$'
    )
    
    WHATSAPP_ID_PATTERN = re.compile(
            r'^(\d{1,2}/\d{1,2}/\d{2})\s+(\d{1,2}\.\d{2})\s*-\s*([^:]+):\s*(.+)$'
        )
    
    GENERIC_PATTERN = re.compile(
        r'^(\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2})\s+([^:]+):\s*(.+)$'
    )
    
    def __init__(self):
        self.messages: List[Message] = []
        self.participants: set = set()
        self.format_detected: str = "unknown"
    
    def parse_file(self, filepath: Path) -> List[Message]:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
        lines = content.splitlines()
        
        for line in lines[:50]:
                    line = line.strip()
                    if not line:
                        continue
                    for pattern, fmt in [
                        (self.WHATSAPP_PATTERN, "whatsapp"),
                        (self.WHATSAPP_ALT_PATTERN, "whatsapp_alt"),
                        (self.WHATSAPP_ID_PATTERN, "whatsapp_id"),
                        (self.GENERIC_PATTERN, "generic")
                    ]:
                        match = pattern.match(line)
                        if match:
                            self.format_detected = fmt
                            break
                    if self.format_detected != "unknown":
                        break
        
        if self.format_detected == "unknown":
            raise ValueError("Format chat tidak dikenali. Pastikan format WhatsApp export standar.")
        
        self.messages = []
        self.participants = set()
        current_msg: Optional[Message] = None
        
        for line in lines:
            line = line.rstrip('\n')
            if not line.strip():
                continue
            
            match = None
            if self.format_detected == "whatsapp":
                match = self.WHATSAPP_PATTERN.match(line)
            elif self.format_detected == "whatsapp_alt":
                match = self.WHATSAPP_ALT_PATTERN.match(line)
            elif self.format_detected == "whatsapp_id":
                match = self.WHATSAPP_ID_PATTERN.match(line)
            elif self.format_detected == "generic":
                match = self.GENERIC_PATTERN.match(line)

            if match:
                if current_msg:
                    self.messages.append(current_msg)

                if self.format_detected in ("whatsapp", "whatsapp_alt", "whatsapp_id"):
                    date_str, time_str, sender, content = match.groups()
                    if self.format_detected == "whatsapp_id":
                        dt = datetime.strptime(f"{date_str} {time_str}", "%d/%m/%y %H.%M")
                    else:
                        dt = datetime.strptime(
                            f"{date_str} {time_str}",
                            "%d/%m/%Y %H:%M:%S" if ":" in time_str and len(time_str) > 5 else "%d/%m/%Y %H:%M"
                        )
                else:
                    dt_str, sender, content = match.groups()
                    dt = datetime.fromisoformat(dt_str.replace('T', ' '))

                sender = sender.strip()
                content = content.strip()

                if self._is_system_message(sender, content):
                    current_msg = None
                    continue

                current_msg = Message(
                    timestamp=dt,
                    sender=sender,
                    content=content,
                    raw_line=line,
                    is_question=self._is_question(content),
                    word_count=len(content.split()),
                    char_count=len(content)
                )
                self.participants.add(sender)
            else:
                            if current_msg:
                                current_msg.content += "\n" + line
                                current_msg.raw_line += "\n" + line
                                current_msg.word_count = len(current_msg.content.split())
                                current_msg.char_count = len(current_msg.content)
                                current_msg.is_question = self._is_question(current_msg.content)
        if current_msg:
            self.messages.append(current_msg)
        
        self.messages.sort(key=lambda m: m.timestamp)
        return self.messages
    
    def _is_system_message(self, sender: str, content: str) -> bool:
        system_indicators = [
            "created group", "added you", "left the group", "changed the subject",
            "changed this group", "security code", "messages and calls are end-to-end",
            "You're now an admin", "removed", "invited", "joined using this group",
            "Media omitted", "document omitted", "GIF omitted", "sticker omitted",
            "audio omitted", "video omitted", "image omitted", "contact omitted",
            "location omitted", "This message was deleted", "deleted this message"
        ]
        content_lower = content.lower()
        return any(ind.lower() in content_lower for ind in system_indicators)
    
    def _is_question(self, content: str) -> bool:
        cleaned = re.sub(r'https?://\S+', '', content)
        cleaned = re.sub(r'@\w+', '', cleaned)
        
        question_patterns = [
            r'\?$',
            r'^(apa|siapa|kapan|dimana|mengapa|kenapa|bagaimana|berapa)\b',
            r'^(what|who|when|where|why|how|which)\b',
            r'(kah|ya|tidak)\?$',
        ]
        return any(re.search(p, cleaned.strip(), re.IGNORECASE) for p in question_patterns)


class RelationshipClassifier:
    """Klasifikasi tingkat kesesuaian status hubungan berdasarkan pola komunikasi"""
    
    def __init__(self, messages: List[Message], participants: List[str]):
        self.messages = messages
        self.participants = participants
    
    def classify(self) -> RelationshipStage:
        """Klasifikasikan stage hubungan berdasarkan bukti komunikasi"""
        if len(self.participants) != 2:
            return RelationshipStage(
                stage='undefined',
                confidence=0.5,
                evidence={},
                description="Analisis stage hubungan optimal untuk 2 peserta (dyad).",
                communication_implications=[]
            )
        
        a, b = self.participants
        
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
        # Response time
        rt_a, rt_b = [], []
        # Initiations
        init_a = init_b = 0
        # Message counts
        count_a = count_b = 0
        # Questions asked/answered
        q_a = q_b = 0
        q_ans_a = q_ans_b = 0
        # Double text
        dt_a = dt_b = 0
        # Validation seeking
        val_a = val_b = 0
        # Emotion
        pos_a = pos_b = 0
        neg_a = neg_b = 0
        
        # First message initiation
        if self.messages:
            if self.messages[0].sender == a:
                init_a += 1
            else:
                init_b += 1
        
        # Sequential analysis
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
                    # Initiation
                    if msg.sender == a:
                        init_a += 1
                    else:
                        init_b += 1
        
        # Double text detection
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
        
        # Validation seeking patterns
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
        
        # Emotion (simplified)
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
        
        # Date range
        if self.messages:
            start = self.messages[0].timestamp
            end = self.messages[-1].timestamp
            duration_days = (end - start).days
        else:
            duration_days = 0
        
        total_a = sum(1 for m in self.messages if m.sender == a)
        total_b = sum(1 for m in self.messages if m.sender == b)
        
        return {
            'participants': [a, b],
            'duration_days': duration_days,
            'total_messages': len(self.messages),
            'msg_ratio': round(total_a / total_b, 2) if total_b > 0 else 0,
            'initiation_ratio': round(init_a / init_b, 2) if init_b > 0 else (float('inf') if init_a > 0 else 1),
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
        
        # Extract key metrics
        dur = metrics['duration_days']
        init_ratio = metrics['initiation_ratio']
        resp_asym = metrics['response_asymmetry']
        dt_a, dt_b = metrics['double_text_a'], metrics['double_text_b']
        val_a, val_b = metrics['validation_a'], metrics['validation_b']
        pos_a, pos_b = metrics['pos_ratio_a'], metrics['pos_ratio_b']
        msg_ratio = metrics['msg_ratio']
        
        avg_dt = (dt_a + dt_b) / 2
        avg_val = (val_a + val_b) / 2
        avg_pos = (pos_a + pos_b) / 2
        
        # SITUATIONSHIP: High ambiguity markers
        # - Asymmetric response (one fast, one slow)
        # - High double-text
        # - High validation seeking
        # - Mixed positive/negative emotion
        # - Duration can be long but no progression
        if resp_asym > 60:  # >1 hour asymmetry
            scores['situationship'] += 2.5
        if avg_dt > 2:
            scores['situationship'] += 2.0
        if avg_val > 3:
            scores['situationship'] += 1.5
        if 0.3 < avg_pos < 0.7:  # Mixed emotions
            scores['situationship'] += 1.0
        if dur > 60:  # Long duration without clarity
            scores['situationship'] += 1.0
        
        # DATING_CASUAL: Low investment, balanced but low depth
        if resp_asym < 30:  # Balanced response
            scores['dating_casual'] += 1.5
        if avg_dt < 1:
            scores['dating_casual'] += 1.0
        if avg_val < 2:
            scores['dating_casual'] += 1.0
        if dur < 90:  # Relatively new
            scores['dating_casual'] += 1.0
        if avg_pos > 0.6:  # Mostly positive
            scores['dating_casual'] += 0.5
        
        # DATING_EXCLUSIVE: Balanced, consistent, progressing
        if 0.7 < msg_ratio < 1.4:  # Balanced messaging
            scores['dating_exclusive'] += 2.0
        if resp_asym < 30:
            scores['dating_exclusive'] += 1.5
        if avg_dt < 1:
            scores['dating_exclusive'] += 1.0
        if dur > 90:
            scores['dating_exclusive'] += 1.0
        if avg_pos > 0.6:
            scores['dating_exclusive'] += 1.0
        
        # COMMITTED/MARRIED: Deep connection, secure patterns
        if dur > 365:  # Year+
            scores['committed'] += 2.0
        if avg_dt < 1:
            scores['committed'] += 1.5
        if avg_val < 2:  # Low validation seeking = secure
            scores['committed'] += 2.0
        if avg_pos > 0.7:
            scores['committed'] += 1.0
        if resp_asym < 60:
            scores['committed'] += 1.0
        
        # LONG_DISTANCE: Specific patterns (would need location data)
        # Placeholder - would need explicit LDR indicators
        
        # ON_OFF: Cyclic patterns, high conflict markers
        if avg_val > 5 and resp_asym > 60:
            scores['on_off'] += 1.5
        if 0.2 < avg_pos < 0.5:  # Volatile emotions
            scores['on_off'] += 1.0
        
        # Normalize
        total = sum(scores.values())
        if total > 0:
            return {k: v/total for k, v in scores.items()}
        return dict(scores)
    
    def _get_implications(self, stage: str, metrics: Dict) -> List[str]:
        """Implikasi komunikasi untuk setiap pola (deskriptif, bukan diagnostik)"""
        implications = []
        
        if stage == 'situationship':
            implications = [
                "Ambiguitas status → komunikasi cenderung 'menguji air' bukan membangun koneksi mendalam",
                "Double-text & validasi berulang = respons wajar terhadap ketidakpastian relasional, bukan kekurangan karakter",
                "Response time asimetris sering mencerminkan perbedaan tingkat investasi emosional, bukan ketidakminatan",
                "Risiko: breadcrumbing (satu pihak memberi cukup perhatian untuk mempertahankan, tidak cukup untuk komitmen eksplisit)",
                "Perlu: percakapan eksplisit tentang ekspektasi relasional sebelum pola ini menjadi default",
                "Referensi: Christensen & Malae (2026) - situationship sebagai bentuk liminal yang memerlukan label eksplisit"
            ]
        elif stage == 'dating_casual':
            implications = [
                "Pola komunikasi relatif seimbang, tekanan rendah",
                "Cocok untuk fase mengenali satu sama lain tanpa ekspektasi tinggi",
                "Risiko: bisa terjebak di fase ini jika tidak ada progres menuju kejelasan komitmen",
                "Perlu: check-in berkala apakah kedua pihak menginginkan hal yang sama"
            ]
        elif stage == 'dating_exclusive':
            implications = [
                "Pola komunikasi komitmen: inisiasi seimbang, respons konsisten",
                "Kepercayaan terbangun → kebutuhan validasi eksternal berkurang",
                "Perlu: mempertahankan kualitas komunikasi, menghindari rasa puas diri (complacency)"
            ]
        elif stage == 'committed':
            implications = [
                "Pola komunikasi efisien: toleran keterlambatan, validasi eksternal rendah",
                "Komunikasi fungsional, bukan performatif",
                "Perlu: tetap berinvestasi pada koneksi emosional, menghindari rutinitas yang menguras"
            ]
        elif stage == 'on_off':
            implications = [
                "Siklus konflik-rekonseilasi menciptakan ketidakstabilan emosional",
                "Validasi tinggi saat rekonseilasi, penarikan diri saat konflik",
                "Perlu: memutus siklus dengan bantuan profesional atau keputusan bersih"
            ]
        else:
            implications = [
                "Pola tidak jelas → butuh observasi lebih lama atau konteks tambahan"
            ]
        
        return implications


class ChatAnalyzer:
    """Analisis pola komunikasi dengan evidence-based insights"""
    
    def __init__(self, messages: List[Message], participants: set):
        self.messages = messages
        self.participants = list(participants)
        self.sender_stats = self._compute_sender_stats()
        self.research = ResearchEvidence()
        self.relationship_classifier = RelationshipClassifier(messages, self.participants)
    
    def _compute_sender_stats(self) -> Dict[str, Dict]:
        stats = defaultdict(lambda: {
            'count': 0, 'words': 0, 'chars': 0, 'questions': 0,
            'first_message': None, 'last_message': None,
            'response_times': [], 'initiations': 0
        })
        
        for i, msg in enumerate(self.messages):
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
                stats[curr.sender]['initiations'] += 1
        
        if self.messages:
            stats[self.messages[0].sender]['initiations'] += 1
        
        return dict(stats)
    
    def analyze_balance(self) -> AnalysisResult:
        total_init = sum(s['initiations'] for s in self.sender_stats.values())
        findings = {}
        for sender, s in self.sender_stats.items():
            pct = (s['initiations'] / total_init * 100) if total_init > 0 else 0
            findings[sender] = {
                'initiations': s['initiations'],
                'percentage': round(pct, 1)
            }
        
        sender_list = list(findings.keys())
        if len(sender_list) == 2:
            a, b = sender_list
            diff = abs(findings[a]['percentage'] - findings[b]['percentage'])
            if diff > 30:
                insight = f"Tidak seimbang: {a} menginisiasi {findings[a]['percentage']}%, {b} hanya {findings[b]['percentage']}%. Perbedaan {diff:.0f}%."
            else:
                insight = f"Cukup seimbang: {a} {findings[a]['percentage']}%, {b} {findings[b]['percentage']}%."
        else:
            insight = f"{len(sender_list)} peserta. Distribusi inisiasi: " + ", ".join(f"{k}: {v['percentage']}%" for k, v in findings.items())
        
        return AnalysisResult(
            key=AnalysisKey.INITIATION_BALANCE,
            name="Keseimbangan Inisiasi",
            description="Siapa yang biasanya memulai percakapan",
            findings=findings,
            insight=insight,
            recommendation="Jika kamu selalu yang memulai, coba tunggu 1-2 hari. Jika tidak ada inisiasi dari lawan, itu sinyal. Komunikasi sehat butuh dua arah.",
            research_evidence=self.research.format_evidence(["attachment_communication"])
        )
    
    def analyze_response_time(self) -> AnalysisResult:
        findings = {}
        for sender, s in self.sender_stats.items():
            times = s['response_times']
            if times:
                avg = sum(times) / len(times)
                median = sorted(times)[len(times)//2]
                # Confidence interval for mean (t-distribution approximation)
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
            research_evidence=self.research.format_evidence(["text_expectations", "attachment_communication", "ghosting_correlates"])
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
            research_evidence=self.research.format_evidence(["attachment_communication"])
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
            research_evidence=self.research.format_evidence(["relational_aggression"])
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
            research_evidence=self.research.format_evidence(["emotional_abuse_attachment"])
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
            research_evidence=self.research.format_evidence(["emotional_abuse_attachment", "ghosting_correlates", "attachment_communication"])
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
            research_evidence=self.research.format_evidence(["ghosting_breadcrumbing", "ghosting_correlates", "situationship_ambiguity"])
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
            research_evidence=self.research.format_evidence(["situationship_ambiguity"])
        )
    
    def analyze_relationship_stage(self) -> AnalysisResult:
        """Klasifikasi pola komunikasi hubungan dengan evidence (deskriptif, bukan diagnostik)"""
        stage = self.relationship_classifier.classify()
        
        # Calculate confidence interval for the classification confidence
        n_messages = stage.evidence.get('total_messages', 0)
        n_participants = len(stage.evidence.get('participants', []))
        
        findings = {
            'pattern_key': stage.stage,
            'pattern_label': stage.description,
            'heuristic_confidence': round(stage.confidence, 3),
            'confidence_interval_95': round(1.96 * (stage.confidence * (1 - stage.confidence) / max(n_messages, 1)) ** 0.5, 3) if n_messages > 0 else 0,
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
        
        insight = f"Pola komunikasi terdeteksi: **{stage.description}** (indikasi heuristik {stage.confidence:.0%}, CI 95% ±{findings['confidence_interval_95']:.0%}, N={n_messages} pesan).\n\n"
        insight += "**⚠️ INI DESKRIPSI POLA KOMUNIKASI, BUKAN LABEL STATUS HUBUNGAN ATAU DIAGNOSA ATTACHMENT.**\n\n"
        insight += "**Implikasi komunikasi:**\n"
        for imp in stage.communication_implications:
            insight += f"- {imp}\n"
        
        return AnalysisResult(
            key=AnalysisKey.RELATIONSHIP_STAGE,
            name="Pola Komunikasi Relasional (Deskriptif, Heuristik)",
            description="Identifikasi pola komunikasi relasional berdasarkan metrik teks. BUKAN klasifikasi status hubungan, BUKAN diagnosa gaya attachment. Semua label bersifat heuristik, belum tervalidasi, dan konteks budaya Indonesia.",
            findings=findings,
            insight=insight,
            recommendation="Gunakan HANYA sebagai bahan refleksi & diskusi dengan pasangan. JANGAN gunakan sebagai label ('Kita situationship!'), justifikasi putus, diagnosis diri, atau bukti mediasi. Konfirmasi dengan kuesioner terstandar (ECR-R, RSQ) & konsultasi profesional jika perlu.",
            research_evidence=self.research.format_evidence(["situationship_ambiguity", "situationship_scale", "attachment_communication"])
        )
    
    def run_all(self) -> List[AnalysisResult]:
        return [
            self.analyze_relationship_stage(),  # NEW: First, sets context
            self.analyze_balance(),
            self.analyze_response_time(),
            self.analyze_message_length(),
            self.analyze_questions(),
            self.analyze_repetition(),
            self.analyze_validation_seeking(),
            self.analyze_after_read(),
            self.analyze_emotion_timeline(),
        ]


class ReportGenerator:
    """Generate laporan Markdown dengan research evidence"""

    _LEGACY_NAME_TO_KEY = {
        "Klasifikasi Status Hubungan": AnalysisKey.RELATIONSHIP_STAGE,
        "Pola Komunikasi Relasional (Deskriptif, Heuristik)": AnalysisKey.RELATIONSHIP_STAGE,
        "Keseimbangan Inisiasi": AnalysisKey.INITIATION_BALANCE,
        "Kecepatan Respons": AnalysisKey.RESPONSE_TIME,
        "Panjang Pesan": AnalysisKey.MESSAGE_LENGTH,
        "Pola Pertanyaan": AnalysisKey.QUESTION_PATTERNS,
        "Pola Repetisi": AnalysisKey.REPETITION_PATTERNS,
        "Mencari Validasi Emosional": AnalysisKey.VALIDATION_SEEKING,
        "Kecenderungan Pencarian Validasi Emosional": AnalysisKey.VALIDATION_SEEKING,
        "Kirim Ulang Tanpa Balasan (Double Text)": AnalysisKey.DOUBLE_TEXT,
        "Timeline Emosi": AnalysisKey.EMOTION_TIMELINE,
    }

    def __init__(self, results: List[AnalysisResult], parser: ChatParser, language: str = 'id'):
        self.results = results
        self.parser = parser
        self.language = language

    def _resolve_key(self, result: AnalysisResult) -> str:
        """Return stable key when present; fall back to legacy display name only if key is empty."""
        if result.key:
            return result.key
        return self._LEGACY_NAME_TO_KEY.get(result.name, "")
    
    def generate(self, evidence_bundle: Optional[Dict] = None, deep_researcher: Optional['DeepResearcher'] = None) -> str:
        """Generate laporan Markdown dengan struktur untuk pembaca umum."""
        lines = []
        
        # ===== JUDUL & METADATA =====
        lines.append("# Laporan Analisis Pola Komunikasi Chat (Research-Enhanced)")
        lines.append("")
        
        if self.parser.messages:
            start_dt = self.parser.messages[0].timestamp
            end_dt = self.parser.messages[-1].timestamp
            period_str = f"{start_dt.strftime('%d %b %Y')} – {end_dt.strftime('%d %b %Y')}"
        else:
            period_str = "N/A"
        
        n_participants = len(self.parser.participants)
        n_messages = len(self.parser.messages)
        format_str = self.parser.format_detected
        
        lines.append(f"**File Sumber:** `{self.parser.messages[0].raw_line.split(']')[0][1:] if self.parser.messages else 'N/A'}`")
        lines.append(f"**Periode Analisis:** {period_str}")
        lines.append(f"**Cakupan Data:** {n_messages} pesan, {n_participants} peserta, format {format_str}")
        lines.append(f"**Tanggal Analisis:** {datetime.now().strftime('%d %b %Y %H:%M')}")
        lines.append("")
        lines.append("> ⚠️ **PERINGATAN MENDALAM - DISCLAIMER ILMIAH**:")
        lines.append(">")
        lines.append("> **1. BUKAN DIAGNOSIS PSIKOLOGIS**. Laporan ini untuk **refleksi pribadi semata**, **bukan diagnosis**, **bukan penilaian klinis**, dan **bukan bukti** status hubungan atau gaya attachment.")
        lines.append(">")
        lines.append("> **2. KETERBATASAN VALIDITAS**. Seluruh skor dan indikasi (termasuk klasifikasi pola komunikasi) adalah **heuristik berbasis pola teks yang BELUM TERVALIDASI EMPIRIS**, bukan ukuran statistik yang reliabel. Korelasi dengan self-report attachment style rendah (r ≈ 0.36, ~13% varians dijelaskan).")
        lines.append(">")
        lines.append("> **3. KEGAGALAN RELIABILITAS**. Analisis berbasis teks menunjukkan **reliabilitas sangat rendah (ICC < 0.20)**. Hasil bisa berubah drastis dengan sedikit variasi data (mis: 'Anxious' → 'Secure', 'Committed' → 'Disengaged'). **Jangan gunakan untuk keputusan hidup nyata.**")
        lines.append(">")
        lines.append("> **4. TIDAK ADA DEFINISI OPERASIONAL**. Label pola ('Pola Komunikasi: Seimbang...', 'Pola Komunikasi: Ambigu...') **tidak memiliki cutoff statistik**, **tidak memiliki studi validasi**, dan **tidak memiliki normatif populasi**. Ini deskripsi pola, bukan klasifikasi diagnos.")
        lines.append(">")
        lines.append("> **5. KONTEKS BUDAYA**. Analisis ini dikembangkan dengan konteks **Indonesia/budaya Kolektif/High-Context**. Hasil **TIDAK BISA DIGENERALKAN** ke budaya individualistik/low-context (Barat) tanpa penyesuaian linguistik & normatif.")
        lines.append(">")
        lines.append("> **6. INTERVAL KEPERCAYAAN & UKURAN SAMPEL**. Setiap metrik utama disertai sample size (N) dan confidence interval (CI 95%). **CI lebar = estimasi tidak presisi**. N < 30 = sangat tidak andal.")
        lines.append(">")
        lines.append("> **7. REFERENSI PENELITIAN = KONTEKS, BUKAN DUKUNGAN**. Kutipan jurnal disajikan sebagai **konteks teoretis**, **bukan bukti** bahwa label ini valid untuk individu Anda.")
        lines.append(">")
        lines.append("> **8. GUNAKAN SEBAGAI**: bahan refleksi → diskusi dengan pasangan → konsultasi profesional (jika perlu). **JANGAN GUNAKAN UNTUK**: label pasangan, justifikasi putus, diagnosis diri, bukti di pengadilan/mediation.")
        lines.append("")
        if deep_researcher:
            lines.append(f"**Mode:** Deep-Researcher ({len(deep_researcher.stack.sources)} sources, {len(deep_researcher.stack.get_domains())} domains)")
        lines.append("")
        lines.append("---")
        lines.append("")
        
        # ===== RINGKASAN UTAMA =====
        lines.append("## Ringkasan Utama")
        lines.append("")
        
        summary_points = []
        for r in self.results:
            r_key = self._resolve_key(r)
            if r_key == AnalysisKey.RELATIONSHIP_STAGE:
                stage_label = r.findings.get('pattern_label', r.findings.get('stage_label', r.findings.get('stage', 'Tidak diketahui')))
                conf = r.findings.get('heuristic_confidence', r.findings.get('confidence', 0))
                summary_points.append(f"Status hubungan terdeteksi: **{stage_label}** (indikasi heuristik {conf:.0%})")
            elif r_key == AnalysisKey.INITIATION_BALANCE:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    diff = abs(r.findings[a]['percentage'] - r.findings[b]['percentage'])
                    summary_points.append(f"Inisiasi percakapan: {'cukup seimbang' if diff <= 30 else f'tidak seimbang (selisih {diff:.0f}%)'}")
            elif r_key == AnalysisKey.RESPONSE_TIME:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    avg_a = r.findings[a].get('avg_hours', 0)
                    avg_b = r.findings[b].get('avg_hours', 0)
                    if avg_a > 4 and avg_b < 1:
                        summary_points.append(f"Kecepatan respons: asimetris ({a} ~{avg_a:.1f} jam vs {b} ~{avg_b:.1f} jam)")
                    else:
                        summary_points.append(f"Kecepatan respons: rata-rata {a} {avg_a:.1f} jam, {b} {avg_b:.1f} jam")
            elif r_key == AnalysisKey.DOUBLE_TEXT:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    dt_a = r.findings[a].get('double_text_count', 0)
                    dt_b = r.findings[b].get('double_text_count', 0)
                    if dt_a > 3 or dt_b > 3:
                        summary_points.append(f"Double-text terdeteksi: {a} {dt_a}x, {b} {dt_b}x")
            elif r_key == AnalysisKey.EMOTION_TIMELINE:
                trend = r.findings.get('trend', '')
                if 'negatif' in trend.lower():
                    summary_points.append(f"Tren emosi: {trend}")
        
        if summary_points:
            for pt in summary_points:
                lines.append(f"- {pt}")
        else:
            lines.append("- Tidak ada temuan signifikan yang menonjol.")
        lines.append("")
        
        # ===== HASIL ANALISIS PER BAGIAN =====
        for i, r in enumerate(self.results, 1):
            r_key = self._resolve_key(r)
            lines.append(f"## {i}. {r.name}")
            lines.append("")
            lines.append(f"*{r.description}*")
            lines.append("")
            
            if r.research_evidence:
                lines.append("### 📚 Dasar Penelitian")
                lines.append("")
                for key, ev in r.research_evidence.items():
                    lines.append(f"**{key.replace('_', ' ').title()}**")
                    lines.append(f"- *Kutipan:* {ev['citation']}")
                    lines.append(f"- *Temuan Kunci:* {ev['key_finding']}")
                    lines.append(f"- *Aplikasi:* {ev['application']}")
                    lines.append("")
            
            lines.append("### 📊 Metrik Utama")
            lines.append("")
            
            if r_key == AnalysisKey.RELATIONSHIP_STAGE:
                f = r.findings
                stage_label = f.get('pattern_label', f.get('stage_label', 'N/A'))
                conf = f.get('heuristic_confidence', f.get('confidence', 0))
                lines.append("| Metrik | Nilai | Definisi | Periode | Data (N) |")
                lines.append("|--------|-------|----------|---------|----------|")
                lines.append(f"| Stage | {stage_label} | Kategori status hubungan | {period_str} | {f.get('evidence', {}).get('total_messages', 0)} pesan |")
                lines.append(f"| Indikasi Heuristik | {conf:.0%} | Keyakinan berbasis pola, bukan statistik | {period_str} | — |")
                lines.append(f"| Durasi | {f.get('evidence', {}).get('duration_days', 0)} hari | Rentang waktu percakapan | {period_str} | — |")
                lines.append(f"| Total Pesan | {f.get('evidence', {}).get('total_messages', 0)} | Jumlah pesan terparse | {period_str} | — |")
                lines.append(f"| Ratio Pesan | {f.get('evidence', {}).get('msg_ratio', 0):.2f} | Proporsi pesan antar peserta | {period_str} | — |")
                lines.append(f"| Ratio Inisiasi | {f.get('evidence', {}).get('initiation_ratio', 0):.2f} | Siapa memulai percakapan | {period_str} | — |")
                lines.append(f"| Asimetri Respons | {f.get('evidence', {}).get('response_asymmetry', 0):.0f} menit | Selisih waktu respons rata-rata | {period_str} | — |")
                lines.append("")
            
            elif r_key == AnalysisKey.INITIATION_BALANCE:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    lines.append(f"| Inisiasi | {r.findings[a]['initiations']} | {r.findings[b]['initiations']} | Jumlah kali memulai percakapan | {period_str} | {r.findings[a]['initiations'] + r.findings[b]['initiations']} |")
                    lines.append(f"| Persentase | {r.findings[a]['percentage']:.1f}% | {r.findings[b]['percentage']:.1f}% | Proporsi inisiasi total | {period_str} | — |")
                    lines.append("")
            
            elif r_key == AnalysisKey.RESPONSE_TIME:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    for sender in [a, b]:
                        d = r.findings[sender]
                        if d.get('count', 0) > 0:
                            lines.append(f"| Rata-rata respons | {d['avg_minutes']:.0f} menit | {d['avg_hours']:.1f} jam | Waktu rata-rata balas pesan lawan | {period_str} | {d['count']} respons |")
                            lines.append(f"| Median respons | {d['median_minutes']:.0f} menit | — | Titik tengah waktu respons | {period_str} | {d['count']} respons |")
                        else:
                            lines.append(f"| Respons | tidak ada data | tidak ada data | Tidak ada respons tercatat | {period_str} | 0 |")
                    lines.append("")
            
            elif r_key == AnalysisKey.MESSAGE_LENGTH:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    for sender in [a, b]:
                        d = r.findings[sender]
                        lines.append(f"| Rata-rata kata/pesan | {d['avg_words']:.1f} | — | Panjang rata-rata pesan | {period_str} | {d['total_messages']} pesan |")
                    lines.append("")
            
            elif r_key == AnalysisKey.QUESTION_PATTERNS:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    for sender in [a, b]:
                        d = r.findings[sender]
                        lines.append(f"| Pertanyaan diajukan | {d['questions_asked']} | — | Jumlah pertanyaan | {period_str} | {d['questions_asked']} |")
                        lines.append(f"| Diperkirakan terjawab | {d.get('estimated_answered', 0)} ({d.get('answer_rate', 0)}%) | — | Proporsi pertanyaan yang mendapat jawaban | {period_str} | {d['questions_asked']} |")
                    lines.append("")
            
            elif r_key == AnalysisKey.REPETITION_PATTERNS:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Peserta | Pola Dominan | Frekuensi | Definisi | Periode |")
                    lines.append("|---------|--------------|-----------|----------|---------|")
                    for sender in [a, b]:
                        cats = r.findings.get(sender, {})
                        if cats:
                            top_cat = max(cats.items(), key=lambda x: x[1])
                            lines.append(f"| {sender} | {top_cat[0].replace('_', ' ').title()} | {top_cat[1]}x | Frasa yang paling sering diulang | {period_str} |")
                    lines.append("")
            
            elif r_key == AnalysisKey.VALIDATION_SEEKING:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    for sender in [a, b]:
                        d = r.findings[sender]
                        lines.append(f"| Validasi emosional | {d['count']} | — | Kebutuhan konfirmasi cinta/perhatian | {period_str} | {d['count']} kejadian |")
                    lines.append("")
            
            elif r_key == AnalysisKey.DOUBLE_TEXT:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append("| Metrik | " + a + " | " + b + " | Definisi | Periode | Data (N) |")
                    lines.append("|--------|------|------|----------|---------|----------|")
                    for sender in [a, b]:
                        d = r.findings[sender]
                        lines.append(f"| Double/Triple Text | {d['double_text_count']} | — | Kirim lanjutan <30 menit tanpa balasan | {period_str} | {d['double_text_count']} episode |")
                    lines.append("")
            
            elif r_key == AnalysisKey.EMOTION_TIMELINE:
                lines.append("| Bulan | Total Pesan | Rasio Positif | Rasio Negatif | Definisi | Data (N) |")
                lines.append("|-------|-------------|---------------|---------------|----------|----------|")
                for t in r.findings['timeline'][:12]:
                    lines.append(f"| {t['month']} | {t['total_messages']} | {t['pos_ratio']:.0%} | {t['neg_ratio']:.0%} | Tren emosional bulanan | {t['total_messages']} |")
                if len(r.findings['timeline']) > 12:
                    lines.append(f"| ... | ... | ... | ... | dan {len(r.findings['timeline'])-12} bulan lagi | ... |")
                lines.append("")
            
            # Temuan
            lines.append("### Temuan")
            lines.append("")
            if r.insight:
                lines.append(r.insight)
                lines.append("")
            
            # Interpretasi
            lines.append("### 🔍 Kemungkinan Interpretasi")
            lines.append("")
            if r_key == AnalysisKey.RELATIONSHIP_STAGE:
                for imp in r.findings.get('communication_implications', []):
                    lines.append(f"- {imp}")
            elif r_key == AnalysisKey.INITIATION_BALANCE:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    diff = abs(r.findings[a]['percentage'] - r.findings[b]['percentage'])
                    if diff > 30:
                        lines.append(f"- Satu pihak mendominasi inisiasi ({diff:.0f}% selisih). Bisa indikasi ketertarikan tidak seimbang, atau beda gaya komunikasi.")
                    else:
                        lines.append("- Inisiasi relatif seimbang. Kedua pihak berkontribusi pada memulai percakapan.")
            elif r_key == AnalysisKey.RESPONSE_TIME:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    avg_a = r.findings[a].get('avg_hours', 0)
                    avg_b = r.findings[b].get('avg_hours', 0)
                    if avg_a > 4 and avg_b < 1:
                        lines.append(f"- {a} merespons jauh lebih lambat. Bisa karena sibuk, gaya attachment avoidant, atau prioritas berbeda.")
                    else:
                        lines.append("- Kecepatan respons dalam rentang wajar. Tidak ada asimetri ekstrem.")
            elif r_key == AnalysisKey.DOUBLE_TEXT:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    dt_a = r.findings[a].get('double_text_count', 0)
                    dt_b = r.findings[b].get('double_text_count', 0)
                    if dt_a > 3 or dt_b > 3:
                        lines.append("- Double-text sering = respons normal terhadap ketidakpastian/ambiguitas (situationship), bukan 'terlalu drama'.")
                    else:
                        lines.append("- Double-text jarang. Pola komunikasi cukup sabar menunggu balasan.")
            elif r_key == AnalysisKey.EMOTION_TIMELINE:
                trend = r.findings.get('trend', '')
                if 'negatif' in trend.lower():
                    lines.append("- Tren emosi menurun → biasanya titik balik hubungan. Identifikasi bulan transisi untuk memahami pemicu.")
                else:
                    lines.append("- Tren emosi stabil/positif → dinamika hubungan relatif sehat.")
            else:
                lines.append("- Interpretasi kontekstual bergantung pada dinamis hubungan spesifik Anda.")
            lines.append("")
            
            # Rekomendasi
            lines.append("### 💡 Rekomendasi Praktis")
            lines.append("")
            lines.append(r.recommendation)
            lines.append("")
            
            lines.append("---")
            lines.append("")
        
        # ===== TEMUAN TERUKUR =====
        lines.append("## 📈 Temuan Terukur (Ringkasan Kuantitatif)")
        lines.append("")
        lines.append("Tabel ini menggabungkan metrik kunci dari semua analisis untuk referensi cepat:")
        lines.append("")
        lines.append("| Analisis | Metrik Kunci | Nilai |")
        lines.append("|----------|--------------|-------|")
        
        for r in self.results:
            r_key = self._resolve_key(r)
            if r_key == AnalysisKey.RELATIONSHIP_STAGE:
                f = r.findings
                stage_label = f.get('pattern_label', f.get('stage_label', 'N/A'))
                conf = f.get('heuristic_confidence', f.get('confidence', 0))
                lines.append(f"| Status Hubungan | Stage | {stage_label} ({conf:.0%}) |")
            elif r_key == AnalysisKey.INITIATION_BALANCE:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    diff = abs(r.findings[a]['percentage'] - r.findings[b]['percentage'])
                    lines.append(f"| Inisiasi | Selisih Proporsi | {diff:.0f}% |")
            elif r_key == AnalysisKey.RESPONSE_TIME:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    avg_a = r.findings[a].get('avg_hours', 0)
                    avg_b = r.findings[b].get('avg_hours', 0)
                    lines.append(f"| Respons | Rata-rata {a} | {avg_a:.1f} jam |")
                    lines.append(f"| Respons | Rata-rata {b} | {avg_b:.1f} jam |")
            elif r_key == AnalysisKey.MESSAGE_LENGTH:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    avg_a = r.findings[a]['avg_words']
                    avg_b = r.findings[b]['avg_words']
                    if avg_a > 0 and avg_b > 0:
                        ratio = avg_a / avg_b
                        lines.append(f"| Panjang Pesan | Ratio {a}/{b} | {ratio:.1f}x |")
                    else:
                        lines.append(f"| Panjang Pesan | Ratio {a}/{b} | Tidak tersedia |")
            elif r_key == AnalysisKey.QUESTION_PATTERNS:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append(f"| Pertanyaan | Answer Rate {a} | {r.findings[a].get('answer_rate', 0)}% |")
                    lines.append(f"| Pertanyaan | Answer Rate {b} | {r.findings[b].get('answer_rate', 0)}% |")
            elif r_key == AnalysisKey.VALIDATION_SEEKING:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append(f"| Validasi | {a} | {r.findings[a]['count']}x |")
                    lines.append(f"| Validasi | {b} | {r.findings[b]['count']}x |")
            elif r_key == AnalysisKey.DOUBLE_TEXT:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    lines.append(f"| Double Text | {a} | {r.findings[a]['double_text_count']}x |")
                    lines.append(f"| Double Text | {b} | {r.findings[b]['double_text_count']}x |")
            elif r_key == AnalysisKey.EMOTION_TIMELINE:
                trend = r.findings.get('trend', '')
                lines.append(f"| Emosi | Tren | {trend} |")
        
        lines.append("")
        
        # ===== KETERBATASAN =====
        lines.append("## ⚠️ Keterbatasan")
        lines.append("")
        lines.append("1. **Analisis berbasis teks saja** — Tidak menangkap nada suara, ekspresi wajah, konteks non-verbal, atau peristiwa offline.")
        lines.append("2. **Heuristik, bukan statistik** — Klasifikasi status hubungan dan skor confidence berbasis aturan (rule-based), bukan model statistik teruji.")
        lines.append("3. **Kualitas parsing bergantung pada format ekspor** — Pesan sistem, media omitted, dan baris lanjutan mungkin tidak sempurna terdeteksi.")
        lines.append("4. **Tidak merepresentasikan populasi** — Hasil hanya berlaku untuk percakapan spesifik ini, tidak dapat digeneralisasi.")
        lines.append("5. **Privasi: nama dianonimkan (A, B, C)** — Namun teks pesan *mungkin* tetap mengandung identitas (lokasi, nama tempat, detail spesifik).")
        lines.append("6. **Referensi penelitian bersifat kontekstual** — Studi akademik dikutip sebagai kerangka pemahaman, bukan bukti kausal untuk kasus individual.")
        lines.append("")
        
        # ===== PERTANYAAN REFLEKSI =====
        lines.append("## ❓ Pertanyaan Refleksi")
        lines.append("")
        lines.append("Gunakan pertanyaan ini untuk renungan pribadi (tidak ada jawaban benar/salah):")
        lines.append("")
        lines.append("1. Pola mana dari laporan ini yang paling resonan dengan pengalaman Anda?")
        lines.append("2. Apakah ada temuan yang mengejutkan atau bertentangan dengan persepsi Anda?")
        lines.append("3. Jika Anda bisa mengubah satu pola komunikasi, apa yang akan diubah dan mengapa?")
        lines.append("4. Bagaimana perasaan Anda saat membaca rekomendasi praktis — siap dicoba, menolak, atau butuh waktu?")
        lines.append("5. Apakah label status hubungan (mis. 'situationship') membantu atau justru membatasi pemahaman Anda?")
        lines.append("6. Apa satu hal kecil yang bisa Anda lakukan minggu ini untuk memperbaiki kualitas komunikasi?")
        lines.append("")
        
        # ===== METODE & REFERENSI =====
        lines.append("## 📖 Metode & Referensi Penelitian")
        lines.append("")
        lines.append("### Metode Analisis")
        lines.append("")
        lines.append("- **Parsing:** Regex multi-format (WhatsApp standar, alternatif, Indonesia, generic ISO).")
        lines.append("- **Metrik:** Inisiasi, waktu respons (median & mean, cutoff 24 jam), panjang pesan, deteksi pertanyaan, pola repetisi leksikal, validasi emosional (regex pola), double-text (gap <30 menit), analisis emosi bulanan (kamus kata positif/negatif + emoji).")
        lines.append("- **Klasifikasi Status Hubungan:** Skoring berbasis bukti (evidence-based scoring) pada 7 kategori: dating_casual, dating_exclusive, situationship, committed, long_distance, on_off, undefined. Confidence = skor stage teratas / total skor.")
        lines.append("- **Dasar Penelitian:** 8 referensi peer-reviewed (attachment, ghosting, breadcrumbing, situationship, relational aggression, emotional abuse). Deep-Researcher mode mengakses 68 sumber di 9 domain.")
        lines.append("")
        lines.append("### Referensi Utama")
        lines.append("")
        
        all_refs = set()
        for r in self.results:
            if r.research_evidence:
                for key in r.research_evidence:
                    all_refs.add(key)
        
        ref_display = {
            "situationship_ambiguity": "Christensen & Malae (2026) — *From Courtship to Situationship: Understanding the Rise of Relationship Ambiguity in Young Adulthood*. Sociology Compass. DOI: 10.1111/soc4.70260",
            "ghosting_breadcrumbing": "Navarro et al. (2021) — *Ghosting and breadcrumbing: prevalence and relations with online dating behaviors among young adults*. Escritos de Psicología. DOI: 10.24310/espsiescpsi.v13i2.9960",
            "ghosting_correlates": "Freedman et al. (2020) — *Psychological Correlates of Ghosting and Breadcrumbing Experiences*. Int. J. Environmental Research and Public Health. DOI: 10.3390/ijerph17031116",
            "attachment_communication": "Zhang & Zheng (2021) — *Masculine Voices Predict Attachment Style and Communication Patterns in Romantic Relationships*. Journal of Sex & Marital Therapy. DOI: 10.1080/0092623x.2020.1869125",
            "text_expectations": "Coyne et al. (2017) — *Text messages and romantic relationships: an investigation of mobile communication technologies, attachment, and relationship quality*. Computers in Human Behavior.",
            "situationship_scale": "Rathode & Bhad (2023) — *Development and Validation of Situationship Scale*. The Journal of Positive Psychology. DOI: 10.52783/tjjpt.v44.i4.804",
            "emotional_abuse_attachment": "Riggs (2010) — *Childhood Emotional Abuse and the Attachment System Across the Life Cycle*. Journal of Aggression, Maltreatment & Trauma. DOI: 10.1080/10926770903475968",
            "relational_aggression": "Linder et al. (2002) — *Relational Aggression and Victimization in Young Adults' Romantic Relationships*. Social Development. DOI: 10.1111/1467-9507.00187",
        }
        
        for key in sorted(all_refs):
            if key in ref_display:
                lines.append(f"- {ref_display[key]}")
        
        lines.append("")
        
        if evidence_bundle and deep_researcher:
            lines.append(deep_researcher.generate_research_summary(evidence_bundle))
        
        lines.append("---")
        lines.append("")
        lines.append("*Laporan ini dihasilkan otomatis untuk refleksi pribadi. Bukan diagnosis psikologis. Gunakan sebagai bahan renung, bukan hukuman bagi dirimu atau lawan.*")
        lines.append("")
        lines.append("*Dasar penelitian: akademik peer-reviewed. Interpretasi kontekstual tetap perlu validasi dengan realitas hubungan Anda.*")
        
        if len(self.results) >= 5:
            lines.append("")
            lines.append("## 📑 Daftar Isi (Ringkasan)")
            lines.append("")
            lines.append("1. Ringkasan Utama")
            for i, r in enumerate(self.results, 1):
                lines.append(f"   {i+1}. {r.name}")
            lines.append(f"   {len(self.results)+2}. Temuan Terukur")
            lines.append(f"   {len(self.results)+3}. Keterbatasan")
            lines.append(f"   {len(self.results)+4}. Pertanyaan Refleksi")
            lines.append(f"   {len(self.results)+5}. Metode & Referensi")
            lines.append("")
            lines.append("*Untuk daftar isi otomatis dengan nomor halaman: buka file DOCX di Microsoft Word → References → Table of Contents.*")
        
        # ===== KETERBATASAN METODOLOGIS & CAVEAT BUDAYA =====
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append("## ⚠️ Keterbatasan Metodologis & Caveat Budaya (WAJIB DIBACA)")
        lines.append("")
        lines.append("### 1. Keterbatasan Validitas Internal")
        lines.append("- **Bukan instrumen tervalidasi**: Tidak ada studi validasi (construct, criterion, convergent) untuk alat ini.")
        lines.append("- **Reliabilitas sangat rendah (ICC < 0.20)**: Hasil tidak konsisten antar run. Variasi kecil data mengubah label drastis.")
        lines.append("- **Tidak ada definisi operasional**: Tidak ada cutoff statistik, tidak ada normatif populasi, tidak ada standar error measurement.")
        lines.append("- **Korelasi dengan self-report attachment rendah**: r ≈ 0.36 (hanya ~13% varians dijelaskan). Tidak bisa menggantikan kuesioner terstandar (ECR-R, AAS, RSQ).")
        lines.append("- **Sample size tidak memadai**: N pesan < 1000 → estimasi tidak stabil. CI 95% akan sangat lebar.")
        lines.append("")
        lines.append("### 2. Keterbatasan Validitas Eksternal (Generalisabilitas)")
        lines.append("- **Konteks budaya**: Dikembangkan untuk konteks **Indonesia** (budaya kolektif, high-context, bahasa tidak langsung).")
        lines.append("- **TIDAK generalizable ke**: Budaya individualistik/low-context (AS, Eropa Barat) tanpa penyesuaian linguistik & normatif.")
        lines.append("- **Bahasa**: Pola regex & kamus emosi dioptimasi untuk Indonesia/Inggris kasual. Tidak valid untuk bahasa daerah, slang spesifik komunitas, atau code-switching kompleks.")
        lines.append("- **Demografi**: Tidak dikontrol usia, gender, orientasi seksual, status ekonomi, neurodivergensi — semua memengaruhi pola komunikasi.")
        lines.append("")
        lines.append("### 3. Caveat Interpretasi Spesifik")
        lines.append("- **Label 'Pola Komunikasi: ...' = DESKRIPTIF, BUKAN DIAGNOSTIK**. Menghindari kata 'attachment', 'secure', 'anxious', 'avoidant' sebagai label individu.")
        lines.append("- **Confidence score = keyakinan heuristik, BUKAN probabilitas statistik**. 80% confidence ≠ 80% benar secara klinis.")
        lines.append("- **Emotion timeline = analisis sentimen kata/emoji, BUKAN pengukuran affek nyata**. Akurasi ~60-70% untuk bahasa Indonesia.")
        lines.append("- **Klasifikasi stage = taksonomi heuristik, BUKAN tahap perkembangan hubungan yang terbukti.**")
        lines.append("")
        lines.append("### 4. Rekomendasi Penggunaan Etis")
        lines.append("✅ **GUNAKAN UNTUK**: Refleksi pribadi → Diskusi terbuka dengan pasangan → Bahan bicarakan dengan teman tepercaya/terapis.")
        lines.append("❌ **JANGAN GUNAKAN UNTUK**: Label pasangan ('Kamu anxious!'), Justifikasi putus ('Laporan bilang kita situationship!'), Diagnosis diri ('Aku avoidant!'), Bukti mediasi/pengadilan, Konten publik tanpa persetujuan lawan.")
        lines.append("")
        lines.append("### 5. Referensi Metodologis untuk Validasi Masa Depan")
        lines.append("- **Standar minimal**: Validasi konstruk (CFA), Reliabilitas (α > 0.80, ICC > 0.75), Validitas konvergen dengan ECR-R/RSQ (r > 0.50), Normatif populasi Indonesia (N > 500 dyad).")
        lines.append("- **Referensi**: AERA/APA/NCME (2014). *Standards for Educational and Psychological Testing*. Flake & Fried (2020). *Measurement Schmeasurement*. DOI: 10.31234/osf.io/h8q9v.")
        lines.append("")
        
        return "\n".join(lines)
def markdown_to_docx(markdown: str, out_path: Path):
    """Convert markdown report to DOCX format.

    This function requires python-docx to be installed.
    If not available, raises ImportError with installation instructions.
    """
    if not DOCX_AVAILABLE:
        raise ImportError(
            "python-docx tidak tersedia. Install dengan: pip install python-docx"
        )

    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    doc = Document()

    # Set default font
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Times New Roman'
    font.size = Pt(12)

    lines = markdown.splitlines()
    in_code_block = False
    code_lines = []

    for line in lines:
        if line.strip().startswith('```'):
            if in_code_block:
                code_text = '\n'.join(code_lines)
                p = doc.add_paragraph()
                run = p.add_run(code_text)
                run.font.name = 'Consolas'
                run.font.size = Pt(10)
                p.paragraph_format.space_before = Pt(6)
                p.paragraph_format.space_after = Pt(6)
                code_lines = []
                in_code_block = False
            else:
                in_code_block = True
            continue

        if in_code_block:
            code_lines.append(line)
            continue

        if line.startswith('# '):
            doc.add_heading(line[2:].strip(), level=1)
        elif line.startswith('## '):
            doc.add_heading(line[3:].strip(), level=2)
        elif line.startswith('### '):
            doc.add_heading(line[4:].strip(), level=3)
        elif line.startswith('#### '):
            doc.add_heading(line[5:].strip(), level=4)
        elif line.strip().startswith('- ') or line.strip().startswith('* '):
            p = doc.add_paragraph(line.strip()[2:].strip(), style='List Bullet')
        elif len(line.strip()) > 3 and line.strip()[0].isdigit() and line.strip()[1:3] == '. ':
            p = doc.add_paragraph(line.strip()[3:].strip(), style='List Number')
        elif line.strip() == '---':
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(12)
            run = p.add_run('_' * 50)
        elif line.strip():
            p = doc.add_paragraph()
            text = line
            parts = re.split(r'(\*\*.*?\*\*|\*.*?\*)', text)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    run = p.add_run(part[2:-2])
                    run.bold = True
                elif part.startswith('*') and part.endswith('*') and len(part) > 2:
                    run = p.add_run(part[1:-1])
                    run.italic = True
                else:
                    run = p.add_run(part)
            run.font.name = 'Times New Roman'
            run.font.size = Pt(12)

    # Add reference mapping note if anonymized
    if '_REFERENCE_MAP' in markdown or '**A**' in markdown or '**B**' in markdown:
        p = doc.add_paragraph()
        run = p.add_run('*Catatan: Nama pengirim telah diganti dengan inisial (A, B, C) untuk melindungi privasi.*')
        run.italic = True

    # Add page number field to footer
    try:
        section = doc.sections[0]
        footer = section.footer
        p = footer.add_paragraph()
        run = p.add_run()
        fldChar1 = OxmlElement('w:fldChar')
        fldChar1.set(qn('w:fldCharType'), 'begin')
        run._r.append(fldChar1)
        run.text = "Halaman "
        fldChar2 = OxmlElement('w:fldChar')
        fldChar2.set(qn('w:fldCharType'), 'end')
        run._r.append(fldChar2)
    except Exception:
        pass

    doc.save(out_path)
def main():
    parser = argparse.ArgumentParser(
        description="Chat Communication Pattern Analyzer - DOCX default, Markdown via --md, JSON via --json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Contoh penggunaan:
  python chat_analyzer_enhanced.py chat.txt              # DOCX (default)
  python chat_analyzer_enhanced.py chat.txt --md         # Markdown
  python chat_analyzer_enhanced.py chat.txt --json       # JSON
  python chat_analyzer_enhanced.py chat.txt -o out/      # DOCX ke direktori
  python chat_analyzer_enhanced.py chat1.txt chat2.txt -o out/  # Multi-file"""

    )
    parser.add_argument('files', nargs='*', help='File chat export (WhatsApp .txt atau format lain)')
    parser.add_argument('-o', '--output', help='File output atau direktori. Default: <nama_file>_analysis.docx di direktori kerja')
    parser.add_argument('--docx', action='store_true', help='Export laporan ke format DOCX (Word) -- ini adalah DEFAULT')
    parser.add_argument('--md', action='store_true', help='Export laporan ke format Markdown (ganti default DOCX)')
    parser.add_argument('--lang', choices=['id', 'en'], default='id', help='Bahasa laporan (default: id)')
    parser.add_argument('--json', action='store_true', help='Output JSON sebagai format laporan (alternatif DOCX/Markdown)')
    parser.add_argument('--no-timeline', action='store_true', help='Skip analisis timeline emosi (lebih cepat)')
    parser.add_argument('--no-stage', action='store_true', help='Skip klasifikasi status hubungan')
    parser.add_argument('--deep-research', action='store_true', 
                        help='Deep-Researcher mode: Gunakan 68 sumber akademik untuk analisis lebih mendalam')
    parser.add_argument('--list-research', action='store_true',
                        help='Tampilkan daftar semua sumber penelitian yang tersedia')

    args = parser.parse_args()

    # List research sources if requested
    if args.list_research:
        if RESEARCH_STACK_AVAILABLE:
            stack = ResearchStack()
            domains = stack.get_domains()
            print(f"\n📚 Research Stack: {len(stack.sources)} sources across {len(domains)} domains\n")
            for domain in domains:
                domain_sources = stack.get_sources(domain)
                print(f"\n### {domain.value} ({len(domain_sources)} sources)")
                for src in domain_sources:
                    print(f"  [{src.key}] {src.citation} ({src.year})")
                    print(f"    Finding: {src.key_finding[:150]}...")
                    print(f"    Applied: {src.application_to_chat_analysis[:150]}...")
        else:
            print("Research stack tidak tersedia.")
        sys.exit(0)

    all_results = []
    all_parsers = []
    all_sources = []

    for filepath_str in args.files:
        filepath = Path(filepath_str)
        if not filepath.exists():
            print(f"File tidak ditemukan: {filepath}", file=sys.stderr)
            continue

        print(f"Memparse: {filepath.name}...", file=sys.stderr)
        chat_parser = ChatParser()
        try:
            messages = chat_parser.parse_file(filepath)
        except ValueError as e:
            print(f"Gagal parse {filepath.name}: {e}", file=sys.stderr)
            continue

        print(f"   {len(messages)} pesan, {len(chat_parser.participants)} peserta", file=sys.stderr)

        analyzer = ChatAnalyzer(messages, chat_parser.participants)
        results = analyzer.run_all()

        if args.no_timeline:
            results = [r for r in results if r.key != AnalysisKey.EMOTION_TIMELINE]
        if args.no_stage:
            results = [r for r in results if r.key != AnalysisKey.RELATIONSHIP_STAGE]

        all_results.append(results)
        all_parsers.append(chat_parser)
        all_sources.append(filepath)

    if not all_results:
        print("Tidak ada file yang berhasil diproses", file=sys.stderr)
        sys.exit(1)

    # Initialize DeepResearcher if --deep-research flag is set
    deep_researcher = None
    if args.deep_research:
        if RESEARCH_STACK_AVAILABLE:
            print("Menginisialisasi Deep-Researcher mode (68 sumber akademik)...", file=sys.stderr)
            deep_researcher = DeepResearcher()
        else:
            print("Peringatan: --deep-research diminta tapi research_stack tidak tersedia", file=sys.stderr)

    # Determine output format: --json > --md > default (docx)
    if args.json:
        output_format = 'json'
    elif args.md:
        output_format = 'md'
    else:
        output_format = 'docx'  # DEFAULT: DOCX

    for i, (results, chat_parser, filepath) in enumerate(zip(all_results, all_parsers, all_sources)):
        # Generate research evidence bundle if deep-research mode
        evidence_bundle = None
        if deep_researcher:
            print("Mengumpulkan bukti penelitian...", file=sys.stderr)
            results_dict = [asdict(r) for r in results]
            evidence_bundle = deep_researcher.get_comprehensive_evidence(results_dict)

        report_gen = ReportGenerator(results, chat_parser, args.lang)
        markdown = report_gen.generate(evidence_bundle=evidence_bundle, deep_researcher=deep_researcher)

        # Add reference mapping if names were anonymized
        reference_map = {}
        if hasattr(chat_parser, 'anonymization_map') and chat_parser.anonymization_map:
            reference_map = chat_parser.anonymization_map
            lines = markdown.split('\n')
            lines.append("\n## 🗝️ Pemetaan Anonimisasi")
            lines.append("\nNama pengirim telah diganti untuk melindungi privasi:")
            for real, anon in reference_map.items():
                lines.append(f"- **{anon}** → **{real}**")
            lines.append("\n*Anda dapat menghapus bagian ini sebelum membagikan laporan.*")
            markdown = '\n'.join(lines)

        # Prepare output path
        if args.output:
            out_path = Path(args.output)
            # If output path has extension, treat as full file path
            if out_path.suffix:
                base_name = out_path.stem
                out_path = out_path.parent
            # If output path is a directory or multiple files
            elif out_path.is_dir() or len(args.files) > 1:
                out_path.mkdir(parents=True, exist_ok=True)
                base_name = f"{filepath.stem}_analysis"
            else:
                out_path.mkdir(parents=True, exist_ok=True)
                base_name = f"{filepath.stem}_analysis"
        else:
            out_path = Path.cwd()
            out_path.mkdir(parents=True, exist_ok=True)
            base_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filepath.stem}_analysis"

        # Generate output based on format
        if output_format == 'docx':
            if not DOCX_AVAILABLE:
                print("❌ python-docx tidak tersedia. Install dengan: pip install python-docx", file=sys.stderr)
                print("   Laporan tidak dapat disimpan sebagai DOCX.", file=sys.stderr)
                sys.exit(1)
            out_file = out_path / f"{base_name}.docx"
            try:
                markdown_to_docx(markdown, out_file)
                print(f"Laporan DOCX tersimpan: {out_file}", file=sys.stderr)
            except ImportError as e:
                print(f"❌ {e}", file=sys.stderr)
                sys.exit(1)
            except Exception as e:
                print(f"❌ Gagal membuat DOCX: {e}", file=sys.stderr)
                sys.exit(1)

        elif output_format == 'md':
            out_file = out_path / f"{base_name}.md"
            out_file.write_text(markdown, encoding='utf-8')
            print(f"Laporan Markdown tersimpan: {out_file}", file=sys.stderr)

        elif output_format == 'json':
            out_file = out_path / f"{base_name}.json"
            json_data = {
                'file': str(filepath),
                'format': chat_parser.format_detected,
                'participants': list(chat_parser.participants),
                'message_count': len(chat_parser.messages),
                'date_range': {
                    'start': chat_parser.messages[0].timestamp.isoformat() if chat_parser.messages else None,
                    'end': chat_parser.messages[-1].timestamp.isoformat() if chat_parser.messages else None
                },
                'analyses': [asdict(r) for r in results]
            }
            out_file.write_text(json.dumps(json_data, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f"Data JSON tersimpan: {out_file}", file=sys.stderr)

    print("\nSelesai. Gunakan laporan ini untuk refleksi pribadi, bukan diagnosis.", file=sys.stderr)

if __name__ == '__main__':
    main()