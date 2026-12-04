"""Research evidence mapping and DeepResearcher integration."""

from collections import defaultdict
from typing import Any, Dict, List

from ..models import AnalysisKey, AnalysisResult
from .stack import Domain, ResearchSource, ResearchStack

RESEARCH_STACK_AVAILABLE = True

DEFAULT_RESEARCH_KEYS: Dict[str, List[str]] = {
    AnalysisKey.INITIATION_BALANCE: ["attachment_communication"],
    AnalysisKey.RESPONSE_TIME: ["text_expectations", "attachment_communication", "ghosting_correlates"],
    AnalysisKey.MESSAGE_LENGTH: ["attachment_communication"],
    AnalysisKey.QUESTION_PATTERNS: ["relational_aggression"],
    AnalysisKey.REPETITION_PATTERNS: ["emotional_abuse_attachment"],
    AnalysisKey.VALIDATION_SEEKING: ["emotional_abuse_attachment", "ghosting_correlates", "attachment_communication"],
    AnalysisKey.DOUBLE_TEXT: ["ghosting_breadcrumbing", "ghosting_correlates", "situationship_ambiguity"],
    AnalysisKey.EMOTION_TIMELINE: ["situationship_ambiguity"],
    AnalysisKey.RELATIONSHIP_STAGE: ["situationship_ambiguity", "situationship_scale", "attachment_communication"],
    AnalysisKey.LINGUISTIC_STYLE_MATCHING: ["linguistic_style_matching"],
    AnalysisKey.CONFLICT_REPAIR_RATIO: ["gottman_affect_ratio", "gottman_conflict_rebound", "conflict_repair_attempts"],
    AnalysisKey.RESPONSIVENESS_CLOSENESS: ["peak_end_responsiveness", "capitalization_sea", "conflict_repair_attempts"],
    AnalysisKey.DEMAND_WITHDRAW_DRY_TEXT: ["demand_withdraw_cmc"],
    AnalysisKey.SHARED_HUMOR_AFFECTION: ["shared_humor_meta"],
}


def enrich_results_with_research(results: List[AnalysisResult]) -> List[AnalysisResult]:
    """Attach static ResearchEvidence entries to AnalysisResult objects after ChatAnalyzer.run_all()."""
    for r in results:
        if r.research_evidence is None:
            keys = DEFAULT_RESEARCH_KEYS.get(r.key)
            if keys:
                r.research_evidence = ResearchEvidence.format_evidence(keys)
    return results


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
        },
        "linguistic_style_matching": {
            "citation": "Ireland & Henderson (2014). Language Style Matching, Engagement, and Impasse in Negotiations. Negotiation and Conflict Management Research, 7(1), 1-16. DOI: 10.1111/ncmr.12025 (mengutip Gonzales, Hancock, & Pennebaker, 2010)",
            "key_finding": "Linguistic Style Matching (LSM) mengukur kemiripan penggunaan kata fungsi (kata ganti, preposisi, konjungsi, negasi) antar pasangan sebagai indeks keterlibatan sosial dan sinkronisasi psikologis.",
            "application": "Skor LSM mendekati 1.0 menunjukkan keselarasan gaya bahasa yang tinggi. Penurunan LSM saat topik sensitif dapat menandakan jarak emosional sementara, namun LSM tinggi saat konflik juga bisa mencerminkan keterlibatan intens."
        },
        "gottman_affect_ratio": {
            "citation": "Gottman & Levenson (2004). What Predicts Change in Marital Interaction Over Time? Family Process, 38(2), 143-158. DOI: 10.1111/j.1545-5300.1999.00143.x",
            "key_finding": "Dalam model keseimbangan afek, pasangan yang stabil mempertahankan rasio ekspresi positif terhadap negatif sekitar 5:1 selama diskusi konflik, sementara pasangan yang tertekan berada di sekitar 0.8:1.",
            "application": "Menjadi acuan deskriptif rasio afek positif:negatif dalam chat (bukan diagnosis klinis), terutama untuk melihat apakah kehangatan harian masih mengimbangi gesekan konflik."
        },
        "gottman_conflict_rebound": {
            "citation": "Gottman & Levenson (2004). Rebound from Marital Conflict and Divorce Prediction. Family Process, 38(3), 287-292. DOI: 10.1111/j.1545-5300.1999.00287.x",
            "key_finding": "Kemampuan pasangan untuk pulih (rebound) dari afek negatif konflik menuju interaksi positif berikutnya membedakan dinamika hubungan yang sehat vs tertekan.",
            "application": "Melacak apakah setelah episode konflik pasangan berhasil kembali ke nada hangat/netral pada sesi chat berikutnya atau tetap terbawa ketegangan."
        },
        "conflict_repair_attempts": {
            "citation": "Meunier & Bumberry (2017). The Natural Principles of Love: Commentary from the Trainer's Perspective. Journal of Family Theory & Review, 9(1), 27-32. DOI: 10.1111/jftr.12184",
            "key_finding": "Upaya perbaikan (repair attempts seperti minta maaf, mengambil tanggung jawab, humor ringan, validasi) meredakan keadaan afek negatif, terutama jika fondasi keakraban/responsivitas kuat.",
            "application": "Mengidentifikasi frasa upaya perbaikan saat/setelah ketegangan dan apakah pasangan meresponsnya secara konstruktif."
        },
        "peak_end_responsiveness": {
            "citation": "Sels, Ceulemans, & Kuppens (2018). All's well that ends well? A test of the peak-end rule in couples' conflict discussions. European Journal of Social Psychology, 49(4), 794-806. DOI: 10.1002/ejsp.2547",
            "key_finding": "Puncak emosi negatif maupun positif selama konflik (bukan hanya emosi di akhir percakapan) memengaruhi perasaan pascakonflik dan persepsi responsivitas pasangan (perceived partner responsiveness).",
            "application": "Mengukur intensitas puncak negatif dibanding nada penutup saat konflik, serta seberapa sering pasangan merespons pengungkapan emosi/keterbukaan diri (turning toward)."
        },
        "demand_withdraw_cmc": {
            "citation": "Mosley, Yoshida, & Turner (2025), J. Marital and Family Therapy, DOI: 10.1111/jmft.70053; Pollmann et al. (2020), Personal Relationships, DOI: 10.1111/pere.12345",
            "key_finding": "Pola demand-withdraw (satu pihak mengejar/menuntut penjelasan, pihak lain menarik diri atau membalas minimal) memediasi penurunan kepuasan hubungan di era komunikasi digital.",
            "application": "Mendeteksi balasan sangat singkat (dry text) dan rangkaian pesan beruntun yang dibalas dingin atau jeda diam panjang."
        },
        "capitalization_sea": {
            "citation": "De Netto et al. (2026), Family Relations, DOI: 10.1111/fare.70149; Peters, Reis, & Gable (2018), Social and Personality Psychology Compass, DOI: 10.1111/spc3.12407",
            "key_finding": "Dalam konteks Asia Tenggara (Malaysia), responsivitas pasangan saat merayakan kabar baik (capitalization) sama pentingnya dengan dukungan saat masa sulit dalam membangun keintiman dan kepercayaan.",
            "application": "Mengukur seberapa antusias pasangan menyambut kabar baik atau pencapaian yang dibagikan di chat."
        },
        "shared_humor_meta": {
            "citation": "Hall (2017), Personal Relationships, 24(2), 306-322, DOI: 10.1111/pere.12183; Coyne et al. (2011), Family Relations, 60(2), 150-162, DOI: 10.1111/j.1741-3729.2010.00639.x",
            "key_finding": "Meta-analisis 43 studi (N = 15.177) menunjukkan humor positif bersama berasosiasi kuat dengan kepuasan hubungan, didukung ekspresi afeksi hangat di chat.",
            "application": "Menghitung tawa bersama (reciprocal laughter) dan pesan bernada hangat/afektif dalam percakapan harian."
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


class DeepResearcher:
    """
    Deep-researcher mode: Uses full 68-source research stack to provide
    comprehensive evidence-backed analysis across all domains.
    """

    def __init__(self):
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
            for src in sources[:3]:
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

            key_to_finding_key = {
                AnalysisKey.INITIATION_BALANCE: 'initiation_asymmetry',
                AnalysisKey.RESPONSE_TIME: 'response_time_asymmetry',
                AnalysisKey.MESSAGE_LENGTH: 'attachment_communication',
                AnalysisKey.QUESTION_PATTERNS: None,
                AnalysisKey.REPETITION_PATTERNS: 'validation_seeking',
                AnalysisKey.VALIDATION_SEEKING: 'validation_seeking',
                AnalysisKey.DOUBLE_TEXT: 'double_texting',
                AnalysisKey.EMOTION_TIMELINE: 'emotional_dysregulation',
                AnalysisKey.RELATIONSHIP_STAGE: 'situationship_classification',
                AnalysisKey.LINGUISTIC_STYLE_MATCHING: 'attachment_communication',
                AnalysisKey.CONFLICT_REPAIR_RATIO: 'conflict_escalation',
                AnalysisKey.RESPONSIVENESS_CLOSENESS: 'emotional_dysregulation',
            }
            name_to_keys = {
                'Keseimbangan Inisiasi': 'initiation_asymmetry',
                'Response Time': 'response_time_asymmetry',
                'Panjang Pesan': 'response_time_asymmetry',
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

            by_domain = defaultdict(list)
            for ev in evidence_list:
                by_domain[ev['domain']].append(ev)

            lines.append(f"### {analysis_name}")
            lines.append("")

            for domain, evs in by_domain.items():
                domain_label = domain.replace('_', ' ').title()
                lines.append(f"**{domain_label}** ({len(evs)} sources)")
                lines.append("")

                for ev in evs[:2]:
                    lines.append(f"- **{ev['citation']}**")
                    lines.append(f"  - *Finding:* {ev['key_finding'][:200]}...")
                    lines.append(f"  - *Applied to chat analysis:* {ev['application'][:200]}...")
                    if ev.get('effect_size'):
                        lines.append(f"  - *Effect:* {ev['effect_size']}")
                    lines.append("")

        return "\n".join(lines)
