#!/usr/bin/env python3
"""
Chat Communication Pattern Analyzer
Analisis pola komunikasi dari export WhatsApp (dan format lain)
Tujuan: Identifikasi pola yang bisa diperbaiki untuk hubungan lebih sehat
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


@dataclass
class Message:
    timestamp: datetime
    sender: str
    content: str
    raw_line: str
    is_question: bool = False
    word_count: int = 0
    char_count: int = 0


try:
    from chat_analyzer_enhanced import AnalysisKey
except ImportError:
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
    key: str = ""


class ChatParser:
    """Parse berbagai format chat export"""

    # WhatsApp format: [DD/MM/YYYY, HH:MM:SS] Name: Message
    WHATSAPP_PATTERN = re.compile(
        r'^\[(\d{1,2}/\d{1,2}/\d{4}),\s*(\d{1,2}:\d{2}:\d{2})\]\s*([^:]+):\s*(.+)$'
    )

    # Alternative WhatsApp: DD/MM/YYYY, HH:MM - Name: Message
    WHATSAPP_ALT_PATTERN = re.compile(
        r'^(\d{1,2}/\d{1,2}/\d{4}),\s*(\d{1,2}:\d{2})\s*-\s*([^:]+):\s*(.+)$'
    )

    # Generic: timestamp sender: message
    GENERIC_PATTERN = re.compile(
        r'^(\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2})\s+([^:]+):\s*(.+)$'
    )

    def __init__(self):
        self.messages: List[Message] = []
        self.participants: set = set()
        self.format_detected: str = "unknown"

    def parse_file(self, filepath: Path) -> List[Message]:
        """Parse file chat, deteksi format otomatis"""
        content = filepath.read_text(encoding='utf-8', errors='ignore')
        lines = content.splitlines()

        # Coba deteksi format dari baris pertama yang valid
        for line in lines[:50]:
            line = line.strip()
            if not line:
                continue
            for pattern, fmt in [
                (self.WHATSAPP_PATTERN, "whatsapp"),
                (self.WHATSAPP_ALT_PATTERN, "whatsapp_alt"),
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

        for line_num, line in enumerate(lines, 1):
            line = line.rstrip('\n')
            if not line.strip():
                continue

            match = None
            if self.format_detected == "whatsapp":
                match = self.WHATSAPP_PATTERN.match(line)
            elif self.format_detected == "whatsapp_alt":
                match = self.WHATSAPP_ALT_PATTERN.match(line)
            elif self.format_detected == "generic":
                match = self.GENERIC_PATTERN.match(line)

            if match:
                # Simpan pesan sebelumnya
                if current_msg:
                    self.messages.append(current_msg)

                # Parse pesan baru
                if self.format_detected in ("whatsapp", "whatsapp_alt"):
                    date_str, time_str, sender, content = match.groups()
                    dt = datetime.strptime(f"{date_str} {time_str}", "%d/%m/%Y %H:%M:%S" if ":" in time_str and len(time_str) > 5 else "%d/%m/%Y %H:%M")
                else:
                    dt_str, sender, content = match.groups()
                    dt = datetime.fromisoformat(dt_str.replace('T', ' '))

                sender = sender.strip()
                content = content.strip()

                # Skip system messages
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
                # Continuation line (multi-line message)
                if current_msg:
                    current_msg.content += "\n" + line
                    current_msg.raw_line += "\n" + line
                    current_msg.word_count = len(current_msg.content.split())
                    current_msg.char_count = len(current_msg.content)
                    current_msg.is_question = self._is_question(current_msg.content)

        # Simpan pesan terakhir
        if current_msg:
            self.messages.append(current_msg)

        # Sort by timestamp
        self.messages.sort(key=lambda m: m.timestamp)

        return self.messages

    def _is_system_message(self, sender: str, content: str) -> bool:
        """Deteksi pesan sistem WhatsApp"""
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
        """Deteksi apakah pesan mengandung pertanyaan"""
        # Hapus URL, mention, dll
        cleaned = re.sub(r'https?://\S+', '', content)
        cleaned = re.sub(r'@\w+', '', cleaned)

        # Tanda tanya di akhir atau kata tanya di awal
        question_patterns = [
            r'\?$',  # tanda tanya di akhir
            r'^(apa|siapa|kapan|dimana|mengapa|kenapa|bagaimana|berapa)\b',  # kata tanya indo
            r'^(what|who|when|where|why|how|which)\b',  # kata tanya eng
            r'(kah|ya|tidak)\?$',  # partikel tanya indo
        ]
        return any(re.search(p, cleaned.strip(), re.IGNORECASE) for p in question_patterns)


class ChatAnalyzer:
    """Analisis pola komunikasi"""

    def __init__(self, messages: List[Message], participants: set):
        self.messages = messages
        self.participants = list(participants)
        self.sender_stats = self._compute_sender_stats()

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

        # Hitung response times dan initiations
        for i in range(1, len(self.messages)):
            prev = self.messages[i-1]
            curr = self.messages[i]
            if prev.sender != curr.sender:
                # curr merespons prev
                delta = (curr.timestamp - prev.timestamp).total_seconds() / 60  # menit
                if delta <= 1440:  # max 24 jam
                    stats[curr.sender]['response_times'].append(delta)
                # curr menginisiasi (karena prev beda pengirim)
                stats[curr.sender]['initiations'] += 1

        # First message counts as initiation
        if self.messages:
            stats[self.messages[0].sender]['initiations'] += 1

        return dict(stats)

    def analyze_balance(self) -> AnalysisResult:
        """1. Keseimbangan inisiatif"""
        total_init = sum(s['initiations'] for s in self.sender_stats.values())
        findings = {}
        for sender, s in self.sender_stats.items():
            pct = (s['initiations'] / total_init * 100) if total_init > 0 else 0
            findings[sender] = {
                'initiations': s['initiations'],
                'percentage': round(pct, 1)
            }

        # Insight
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
            recommendation="Jika kamu selalu yang memulai, coba tunggu 1-2 hari. Jika tidak ada inisiasi dari lawan, itu sinyal. Komunikasi sehat butuh dua arah."
        )

    def analyze_response_time(self) -> AnalysisResult:
        """2. Kecepatan respons"""
        findings = {}
        for sender, s in self.sender_stats.items():
            times = s['response_times']
            if times:
                avg = sum(times) / len(times)
                median = sorted(times)[len(times)//2]
                findings[sender] = {
                    'count': len(times),
                    'avg_minutes': round(avg, 1),
                    'median_minutes': round(median, 1),
                    'avg_hours': round(avg/60, 2)
                }
            else:
                findings[sender] = {'count': 0, 'avg_minutes': 0, 'median_minutes': 0, 'avg_hours': 0}

        sender_list = list(findings.keys())
        if len(sender_list) == 2:
            a, b = sender_list
            insight = f"Rata-rata respons: {a} {findings[a]['avg_minutes']:.0f} menit ({findings[a]['avg_hours']:.1f} jam), {b} {findings[b]['avg_minutes']:.0f} menit ({findings[b]['avg_hours']:.1f} jam)."
            if findings[a]['avg_hours'] > 4 and findings[b]['avg_hours'] < 1:
                insight += f" {a} jauh lebih lambat merespons."
        else:
            insight = "Kecepatan respons: " + ", ".join(f"{k}: {v['avg_minutes']:.0f} menit" for k, v in findings.items())

        return AnalysisResult(
            key=AnalysisKey.RESPONSE_TIME,
            name="Kecepatan Respons",
            description="Berapa lama masing-masing merespons pesan lawan",
            findings=findings,
            insight=insight,
            recommendation="Jika kamu selalu balas instan tapi lawan butuh jam, hentikan kebiasaan menunggu di layar. Balas saat kamu luang, bukan saat notifikasi datang."
        )

    def analyze_message_length(self) -> AnalysisResult:
        """3. Panjang pesan rata-rata"""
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
            recommendation="Pesan pendek bukan berarti tidak peduli. Pesan panjang bukan berarti lebih jujur. Cocokkan gaya: jika lawan singkat, kamu juga singkat. Jika butuh penjelasan, minta eksplisit."
        )

    def analyze_questions(self) -> AnalysisResult:
        """4. Pola pertanyaan"""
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

        # Estimasi jawaban: pertanyaan diikuti respons dari lawan dalam 24 jam
        answered = defaultdict(int)
        for i in range(len(self.messages) - 1):
            msg = self.messages[i]
            if msg.is_question:
                # Cek apakah ada respons dari lawan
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
            recommendation="Pertanyaan yang tidak dijawab berulang = batasan. Hentikan tanya hal yang sama. Jika butuh jawaban, tanya sekali dengan jelas: 'Aku butuh jawaban ya, bukan sekadar respons'."
        )

    def analyze_repetition(self) -> AnalysisResult:
        """5. Pola repetisi frasa kunci"""
        # Frasa yang sering mengindikasikan pola tidak sehat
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

        # Insight: cari yang paling signifikan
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
            recommendation="Jika 'maaf' atau 'ya udah' muncul terus, tanya pada dirimu: 'Aku minta maaf apa? Aku setuju apa?' Frasa berulang biasanya menutupi perasaan asli yang tidak diungkapkan."
        )

    def analyze_validation_seeking(self) -> AnalysisResult:
        """6. Pola mencari validasi"""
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
            findings[sender] = {
                'count': count,
                'examples': examples
            }

        sender_list = list(findings.keys())
        if len(sender_list) == 2:
            a, b = sender_list
            insight = f"{a} mencari validasi ~{findings[a]['count']} kali, {b} ~{findings[b]['count']} kali."
            if findings[a]['count'] > 5 and findings[a]['count'] > findings[b]['count'] * 3:
                insight += f" {a} sangat butuh konfirmasi emosional berulang."
        else:
            insight = "Validasi: " + ", ".join(f"{k}: {v['count']}x" for k, v in findings.items())

        return AnalysisResult(
            key=AnalysisKey.VALIDATION_SEEKING,
            name="Mencari Validasi Emosional",
            description="Kebutuhan berulang akan konfirmasi cinta/perhatian/komitmen",
            findings=findings,
            insight=insight,
            recommendation="Butuh validasi itu wajar. Butuh *setiap hari* atau *setiap chat* = kecemasan attachment. Coba catat: saat butuh validasi, apa yang sebenarnya dirasakan? Takut ditinggal? Tidak dihargai? Tangani akarnya, bukan gejalanya."
        )

    def analyze_after_read(self) -> AnalysisResult:
        """7. Pola kirim ulang setelah dibaca tapi tidak dibalas (double/triple text)"""
        # Estimasi: pesan dari sender yang sama berurutan tanpa respons lawan
        # dan gap waktu < 30 menit
        findings = {}

        for sender in self.participants:
            count = 0
            sequences = []
            current_seq = []

            for i, msg in enumerate(self.messages):
                if msg.sender == sender:
                    current_seq.append(msg)
                else:
                    # Lawan balas, cek sequence sebelumnya
                    if len(current_seq) >= 2:
                        # Cek gap waktu antar pesan dalam sequence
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

            # Check last sequence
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
            recommendation="Kirim satu pesan. Tunggu. Jika tidak dibalas dalam waktu wajar (beberapa jam), itu *sudah* jawabannya. Mengirim lanjutan hanya menambah tekanan dan menurunkan nilai diri sendiri."
        )

    def analyze_emotion_timeline(self) -> AnalysisResult:
        """8. Perubahan emosi sepanjang waktu (berbulan)"""
        # Sederhana: hitung kata positif/negatif per bulan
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

        # Buat ringkasan per bulan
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

        # Insight: tren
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
            recommendation="Jika tren negatif naik tajam di bulan tertentu, itu biasanya titik balik hubungan. Identifikasi bulan itu -> apa yang terjadi? Gunakan untuk belajar mengenali tanda-tanda awal."
        )

    def run_all(self) -> List[AnalysisResult]:
        return [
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
    """Generate laporan Markdown"""

    _LEGACY_NAME_TO_KEY = {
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

    def generate(self) -> str:
        lines = []
        lines.append("# Laporan Analisis Pola Komunikasi Chat")
        lines.append("")
        lines.append(f"**File:** {self.parser.messages[0].raw_line.split(']')[0][1:] if self.parser.messages else 'N/A'}")
        lines.append(f"**Format terdeteksi:** {self.parser.format_detected}")
        lines.append(f"**Total pesan:** {len(self.parser.messages)}")
        lines.append(f"**Peserta:** {', '.join(self.parser.participants)}")
        lines.append(f"**Rentang waktu:** {self.parser.messages[0].timestamp.strftime('%d %b %Y') if self.parser.messages else 'N/A'} - {self.parser.messages[-1].timestamp.strftime('%d %b %Y') if self.parser.messages else 'N/A'}")
        lines.append(f"**Tanggal analisis:** {datetime.now().strftime('%d %b %Y %H:%M')}")
        lines.append("")
        lines.append("---")
        lines.append("")

        for i, r in enumerate(self.results, 1):
            r_key = self._resolve_key(r)
            lines.append(f"## {i}. {r.name}")
            lines.append("")
            lines.append(f"*{r.description}*")
            lines.append("")

            # Findings summary
            lines.append("### Temuan")
            lines.append("")

            if r_key == AnalysisKey.INITIATION_BALANCE:
                for sender, data in r.findings.items():
                    lines.append(f"- **{sender}**: {data['initiations']} inisiasi ({data['percentage']}%)")

            elif r_key == AnalysisKey.RESPONSE_TIME:
                for sender, data in r.findings.items():
                    if data['count'] > 0:
                        lines.append(f"- **{sender}**: rata-rata {data['avg_minutes']:.0f} menit ({data['avg_hours']:.1f} jam), median {data['median_minutes']:.0f} menit, dari {data['count']} respons")
                    else:
                        lines.append(f"- **{sender}**: tidak ada data respons")

            elif r_key == AnalysisKey.MESSAGE_LENGTH:
                for sender, data in r.findings.items():
                    lines.append(f"- **{sender}**: {data['total_messages']} pesan, {data['total_words']} total kata, rata-rata {data['avg_words']:.1f} kata/pesan")

            elif r_key == AnalysisKey.QUESTION_PATTERNS:
                for sender, data in r.findings.items():
                    lines.append(f"- **{sender}**: {data['questions_asked']} pertanyaan, ~{data['estimated_answered']} terjawab ({data['answer_rate']}%)")

            elif r_key == AnalysisKey.REPETITION_PATTERNS:
                for sender, cats in r.findings.items():
                    if cats:
                        lines.append(f"- **{sender}**:")
                        for cat, count in sorted(cats.items(), key=lambda x: -x[1]):
                            lines.append(f"  - {cat.replace('_', ' ').title()}: {count}x")
                    else:
                        lines.append(f"- **{sender}**: tidak ada pola repetisi signifikan")

            elif r_key == AnalysisKey.VALIDATION_SEEKING:
                for sender, data in r.findings.items():
                    lines.append(f"- **{sender}**: {data['count']} kali")
                    for ex in data['examples']:
                        lines.append(f"  - Contoh: \"{ex}...\"")

            elif r_key == AnalysisKey.DOUBLE_TEXT:
                for sender, data in r.findings.items():
                    lines.append(f"- **{sender}**: {data['double_text_count']} kali")
                    for seq in data['sequences'][:3]:
                        lines.append(f"  - {seq['count']} pesan berurutan ({seq['first']} - {seq['last']})")

            elif r_key == AnalysisKey.EMOTION_TIMELINE:
                for t in r.findings['timeline'][:12]:
                    sender_info = ""
                    if t['senders']:
                        sender_info = " | " + " | ".join(
                            f"{s}: pos {sd['pos_ratio']:.0%} neg {sd['neg_ratio']:.0%}"
                            for s, sd in t['senders'].items()
                        )
                    lines.append(f"- **{t['month']}**: {t['total_messages']} pesan | pos {t['pos_ratio']:.0%} neg {t['neg_ratio']:.0%}{sender_info}")
                if len(r.findings['timeline']) > 12:
                    lines.append(f"- ... dan {len(r.findings['timeline'])-12} bulan lagi")

            lines.append("")
            lines.append("### Insight")
            lines.append("")
            lines.append(r.insight)
            lines.append("")
            lines.append("### Rekomendasi")
            lines.append("")
            lines.append(r.recommendation)
            lines.append("")
            lines.append("---")
            lines.append("")

        # Ringkasan akhir
        lines.append("## Ringkasan & Langkah Selanjutnya")
        lines.append("")
        lines.append("### Pola yang Perlu Diperhatikan")
        lines.append("")

        # Auto-detect pola merah
        red_flags = []
        for r in self.results:
            r_key = self._resolve_key(r)
            if r_key == AnalysisKey.INITIATION_BALANCE:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    diff = abs(r.findings[a]['percentage'] - r.findings[b]['percentage'])
                    if diff > 40:
                        red_flags.append(f"⚠️ Inisiasi sangat tidak seimbang ({diff:.0f}% selisih)")
            elif r_key == AnalysisKey.RESPONSE_TIME:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    if r.findings[a]['avg_hours'] > 6 and r.findings[b]['avg_hours'] < 0.5:
                        red_flags.append(f"⚠️ Respons asimetris: {a} {r.findings[a]['avg_hours']:.1f} jam vs {b} {r.findings[b]['avg_hours']:.1f} jam")
            elif r_key == AnalysisKey.MESSAGE_LENGTH:
                sender_list = list(r.findings.keys())
                if len(sender_list) == 2:
                    a, b = sender_list
                    avg_a = r.findings[a]['avg_words']
                    avg_b = r.findings[b]['avg_words']
                    if avg_a > 0 and avg_b > 0:
                        ratio = avg_a / avg_b
                        if ratio > 4 or ratio < 0.25:
                            red_flags.append(f"⚠️ Panjang pesan sangat tidak seimbang (ratio {max(ratio, 1/ratio):.1f}x)")
            elif r_key == AnalysisKey.QUESTION_PATTERNS:
                for sender, data in r.findings.items():
                    if data['questions_asked'] > 5 and data['answer_rate'] < 30:
                        red_flags.append(f"⚠️ {sender}: banyak pertanyaan ({data['questions_asked']}) tapi jarang dijawab ({data['answer_rate']}%)")
            elif r_key == AnalysisKey.VALIDATION_SEEKING:
                for sender, data in r.findings.items():
                    if data['count'] > 8:
                        red_flags.append(f"⚠️ {sender}: mencari validasi emosional berulang ({data['count']}x)")
            elif r_key == AnalysisKey.DOUBLE_TEXT:
                for sender, data in r.findings.items():
                    if data['double_text_count'] > 5:
                        red_flags.append(f"⚠️ {sender}: double/triple text sering ({data['double_text_count']}x)")
            elif r_key == AnalysisKey.EMOTION_TIMELINE:
                if 'menjadi lebih negatif' in r.findings['trend'].lower():
                    red_flags.append(f"⚠️ Tren emosi menurun: {r.findings['trend']}")

        if red_flags:
            for flag in red_flags:
                lines.append(f"- {flag}")
        else:
            lines.append("- Tidak ada pola merah signifikan yang terdeteksi.")

        lines.append("")
        lines.append("### Aksi yang Direkomendasikan")
        lines.append("")
        lines.append("1. **Pilih satu pola** yang paling mengganggu kamu, bukan semuanya sekaligus.")
        lines.append("2. **Amati 1 minggu** tanpa mengubah apa-apa, catat kapan pola itu muncul.")
        lines.append("3. **Coba ubah satu perilaku kecil**: misalnya, tunggu 2 jam sebelum balas, atau hentikan double-text.")
        lines.append("4. **Evaluasi perasaanmu** setelah minggu itu: apakah lebih tenang? Apakah lawan bereaksi berbeda?")
        lines.append("5. **Komunikasi eksplisit** jika butuh: \"Aku butuh kamu jawab pertanyaan ini, bukan cuma reaksi.\"")
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append("*Laporan ini dihasilkan otomatis untuk refleksi pribadi. Bukan diagnosis psikologis. Gunakan sebagai bahan renung, bukan hukuman bagi dirimu atau lawan.*")

        return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Chat Communication Pattern Analyzer - Analisis pola komunikasi dari export WhatsApp",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Contoh penggunaan:
  python chat_analyzer.py chat.txt
  python chat_analyzer.py chat.txt -o laporan.md
  python chat_analyzer.py chat.txt --lang en
  python chat_analyzer.py chat1.txt chat2.txt -o combined/
        """
    )
    parser.add_argument('files', nargs='+', help='File chat export (WhatsApp .txt atau format lain)')
    parser.add_argument('-o', '--output', help='File output atau direktori (default: stdout / nama_file_analysis.md)')
    parser.add_argument('--lang', choices=['id', 'en'], default='id', help='Bahasa laporan (default: id)')
    parser.add_argument('--json', action='store_true', help='Output JSON mentah selain Markdown')
    parser.add_argument('--no-timeline', action='store_true', help='Skip analisis timeline emosi (lebih cepat)')

    args = parser.parse_args()

    all_results = []
    all_parsers = []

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

        all_results.append(results)
        all_parsers.append(chat_parser)

    if not all_results:
        print("Tidak ada file yang berhasil diproses", file=sys.stderr)
        sys.exit(1)

    # Generate reports
    for i, (results, chat_parser) in enumerate(zip(all_results, all_parsers)):
        report_gen = ReportGenerator(results, chat_parser, args.lang)
        markdown = report_gen.generate()

        if args.output:
            out_path = Path(args.output)
            if len(args.files) > 1 and out_path.is_dir():
                out_file = out_path / f"{chat_parser.messages[0].timestamp.strftime('%Y%m%d')}_{filepath.stem}_analysis.md"
            elif out_path.suffix == '' or len(args.files) > 1:
                out_path.mkdir(parents=True, exist_ok=True)
                out_file = out_path / f"{filepath.stem}_analysis.md"
            else:
                out_file = out_path
                out_file.parent.mkdir(parents=True, exist_ok=True)

            out_file.write_text(markdown, encoding='utf-8')
            print(f"Laporan tersimpan: {out_file}", file=sys.stderr)

            if args.json:
                json_file = out_file.with_suffix('.json')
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
                json_file.write_text(json.dumps(json_data, ensure_ascii=False, indent=2), encoding='utf-8')
                print(f"Data JSON tersimpan: {json_file}", file=sys.stderr)
        else:
            print(markdown)

    print("\nSelesai. Gunakan laporan ini untuk refleksi, bukan penghakiman.", file=sys.stderr)


if __name__ == '__main__':
    main()