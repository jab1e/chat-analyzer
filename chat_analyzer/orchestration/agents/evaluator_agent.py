from typing import Dict, Any, List
from ...analysis.analyzer import ChatAnalyzer
from ...models import AnalysisResult

class EvaluatorAgent:
    """
    Agent responsible for contextual analysis and insight generation.
    """

    def evaluate(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        insights = {}

        if "analysis_results" not in metrics:
            insights["error"] = "No analysis results found in metrics"
            return insights

        for function_name, result_data in metrics["analysis_results"].items():
            if "error" in result_data:
                insights[function_name] = {
                    "status": "failed",
                    "error": result_data["error"]
                }
                continue

            insights[function_name] = self._evaluate_analysis_result(
                result_data, function_name
            )

        return insights

    def evaluate_specific(self, metrics: Dict[str, Any],
                         function_name: str) -> Dict[str, Any]:
        if "analysis_results" not in metrics:
            return {"error": "No analysis results found in metrics"}

        if function_name not in metrics["analysis_results"]:
            return {"error": f"Function {function_name} not found in analysis results"}

        result_data = metrics["analysis_results"][function_name]

        if "error" in result_data:
            return {
                "status": "failed",
                "error": result_data["error"],
                "function_name": function_name
            }

        return self._evaluate_analysis_result(result_data, function_name)

    def _evaluate_analysis_result(self, result_data: Dict[str, Any],
                                 function_name: str) -> Dict[str, Any]:
        evaluation = {}

        evaluation["function_name"] = function_name
        evaluation["status"] = "success"

        findings = result_data.get("findings", {})

        if "analyze_message_length" in function_name:
            evaluation.update(self._evaluate_message_length_context(findings, function_name))
        elif "analyze_response_time" in function_name:
            evaluation.update(self._evaluate_response_time_context(findings, function_name))
        elif "analyze_balance" in function_name:
            evaluation.update(self._evaluate_balance_context(findings, function_name))
        elif "analyze_questions" in function_name:
            evaluation.update(self._evaluate_questions_context(findings, function_name))
        elif "analyze_repetition" in function_name:
            evaluation.update(self._evaluate_repetition_context(findings, function_name))
        elif "analyze_validation_seeking" in function_name:
            evaluation.update(self._evaluate_validation_seeking_context(findings, function_name))
        elif "analyze_after_read" in function_name:
            evaluation.update(self._evaluate_after_read_context(findings, function_name))
        elif "analyze_emotion_timeline" in function_name:
            evaluation.update(self._evaluate_emotion_timeline_context(findings, function_name))
        elif "analyze_relationship_stage" in function_name:
            evaluation.update(self._evaluate_relationship_stage_context(findings, function_name))
        else:
            evaluation.update(self._evaluate_generic_context(findings, function_name))

        evaluation["confidence_level"] = self._calculate_confidence_level(findings)
        evaluation["data_quality"] = self._assess_data_quality(findings)

        return evaluation

    def _evaluate_message_length_context(self, findings: Dict[str, Any],
                                       function_name: str) -> Dict[str, Any]:
        evaluation = {}

        if not findings:
            evaluation["insight"] = "Tidak ada data pesan untuk dianalisis."
            evaluation["score"] = 0
            return evaluation

        sender_list = list(findings.keys())

        if len(sender_list) == 2:
            a, b = sender_list
            avg_a = findings[a].get("avg_words", 0) or 0
            avg_b = findings[b].get("avg_words", 0) or 0
            total_a = findings[a].get("total_messages", 0) or 0
            total_b = findings[b].get("total_messages", 0) or 0

            if avg_a == 0 and avg_b == 0:
                evaluation["insight"] = f"Kedua peserta ({a} dan {b}) memiliki rata-rata 0 kata/pesan."
                evaluation["interpretation"] = "Potensi disfunktion komunikasi sangat tinggi - kurangnya pertukaran verbal."
                evaluation["score"] = 1
            elif avg_a == 0 or avg_b == 0:
                sender_with_messages = a if avg_a > 0 else b
                evaluation["insight"] = f"{sender_with_messages} memulai pertukaran dengan pesan, sementara yang lain tidak merespons."
                evaluation["interpretation"] = "Asimetri komunikasi yang signifikan - mungkin menunjukkan ketidakseimbangan dalam dinamika relasi."
                evaluation["score"] = 2
            else:
                ratio = avg_a / avg_b if avg_b > 0 else 1
                if ratio > 3:
                    evaluation["insight"] = f"{a} menulis {avg_a:.0f} kata/pesan, {b} hanya {avg_b:.0f} kata (ratio {ratio:.1f}x)."
                    evaluation["interpretation"] = f"Mungkin menunjukkan over-explaining atau over-sharing dari {a}."
                    evaluation["score"] = 3
                elif ratio < 0.33:
                    evaluation["insight"] = f"{b} menulis {avg_b:.0f} kata/pesan, {a} hanya {avg_a:.0f} kata (ratio {1/ratio:.1f}x)."
                    evaluation["interpretation"] = f"Mungkin menunjukkan {a} yang lebih sedikit menulis sedang over-compensating atau menghindari konflik."
                    evaluation["score"] = 3
                else:
                    evaluation["insight"] = f"Panjang pesan seimbang: {a} {avg_a:.0f} kata, {b} {avg_b:.0f} kata."
                    evaluation["interpretation"] = "Dinamika pertukaran yang seimbang - mungkin menunjukkan keselarasan dalam gaya komunikasi."
                    evaluation["score"] = 4
        else:
            evaluation["insight"] = f"Banyak peserta ({len(sender_list)}) terlibat dalam pertukaran pesan."
            evaluation["interpretation"] = "Komposisi percakapan yang kompleks - mungkin melibatkan grup atau jaringan relasi yang lebih luas."
            evaluation["score"] = 2

        return evaluation

    def _evaluate_response_time_context(self, findings: Dict[str, Any],
                                       function_name: str) -> Dict[str, Any]:
        evaluation = {}

        if not findings:
            evaluation["insight"] = "Tidak ada data waktu respons untuk dianalisis."
            evaluation["score"] = 0
            return evaluation

        sender_list = list(findings.keys())

        if len(sender_list) != 2:
            evaluation["insight"] = f"Banyak peserta ({len(sender_list)}) terlibat dalam analisis waktu respons."
            evaluation["interpretation"] = "Dinamika respons yang kompleks - mungkin menunjukkan jaringan komunikasi yang lebih luas."
            evaluation["score"] = 2
            return evaluation

        a, b = sender_list
        fa = findings[a]
        fb = findings[b]

        a_available = fa.get("response_time_available", False)
        b_available = fb.get("response_time_available", False)
        a_count = fa.get("count", 0)
        b_count = fb.get("count", 0)
        a_avg_min = fa.get("avg_minutes")
        b_avg_min = fb.get("avg_minutes")
        a_median = fa.get("median_minutes")
        b_median = fb.get("median_minutes")

        if not a_available and not b_available:
            evaluation["insight"] = "Tidak ada sampel respons yang valid untuk kedua peserta."
            evaluation["interpretation"] = "Kemungkinan masalah teknis atau kurangnya pertukaran respons dalam dataset."
            evaluation["score"] = 1
            return evaluation

        if a_available and b_available:
            a_str = f"{a_avg_min:.1f} menit" if a_avg_min is not None else "N/A"
            b_str = f"{b_avg_min:.1f} menit" if b_avg_min is not None else "N/A"
            evaluation["insight"] = f"Rata-rata waktu respons: {a} {a_str}, {b} {b_str}."
            
            if a_avg_min is not None and b_avg_min is not None:
                diff = abs(a_avg_min - b_avg_min)
                if diff > 30:
                    slower = a if a_avg_min > b_avg_min else b
                    faster = b if slower == a else a
                    evaluation["interpretation"] = f"{slower} merespons signifikan lebih lambat (cenderung menunda). {faster} merespons cepat (pro-aktif)."
                    evaluation["dynamics"] = "asimetri menunggu vs pro-aktif"
                    evaluation["score"] = 3
                elif diff > 5:
                    evaluation["interpretation"] = "Perbedaan waktu respons yang cukup terlihat namun masih dalam rentang normal."
                    evaluation["dynamics"] = "perbedaan ritme respons"
                    evaluation["score"] = 4
                else:
                    evaluation["interpretation"] = "Keduanya merespons dengan ritme yang mirip (pertukaran interaktif seimbang)."
                    evaluation["dynamics"] = "keduanya pro-aktif"
                    evaluation["score"] = 5
            else:
                evaluation["interpretation"] = "Data rata-rata tersedia tapi tidak lengkap untuk perbandingan mendalam."
                evaluation["score"] = 3

        elif a_available:
            a_str = f"{a_avg_min:.1f} menit" if a_avg_min is not None else "N/A"
            evaluation["insight"] = f"{a} memiliki {a_count} sampel respons (rata-rata {a_str}). {b} tidak memiliki sampel respons yang valid."
            evaluation["interpretation"] = f"{b} tidak merespons dalam dataset - mungkin tidak terlibat atau tidak ada interaksi dalam periode analisis."
            evaluation["dynamics"] = "unilateral engagement"
            evaluation["score"] = 2
        else:
            b_str = f"{b_avg_min:.1f} menit" if b_avg_min is not None else "N/A"
            evaluation["insight"] = f"{b} memiliki {b_count} sampel respons (rata-rata {b_str}). {a} tidak memiliki sampel respons yang valid."
            evaluation["interpretation"] = f"{a} tidak merespons dalam dataset - mungkin tidak terlibat atau tidak ada interaksi dalam periode analisis."
            evaluation["dynamics"] = "unilateral engagement"
            evaluation["score"] = 2

        return evaluation

    def _evaluate_balance_context(self, findings: Dict[str, Any],
                                 function_name: str) -> Dict[str, Any]:
        evaluation = {}

        if not findings:
            evaluation["insight"] = "Tidak ada data keseimbangan inisiasi untuk dianalisis."
            evaluation["score"] = 0
            return evaluation

        sender_list = list(findings.keys())

        if len(sender_list) == 2:
            a, b = sender_list
            fa = findings[a]
            fb = findings[b]

            pct_a = fa.get("percentage", 0.0) or 0.0
            pct_b = fb.get("percentage", 0.0) or 0.0
            init_a = fa.get("initiations", 0) or 0
            init_b = fb.get("initiations", 0) or 0
            gap_a = fa.get("gap_observed_episode_opening_count", 0) or 0
            gap_b = fb.get("gap_observed_episode_opening_count", 0) or 0
            episode_gap = fa.get("episode_gap_minutes", 0.0) or 0.0
            low_sample = fa.get("low_sample_caveat", False)

            evaluation["insight"] = f"Inisiasi percakapan: {a} {pct_a:.0f}% ({init_a} inisiasi), {b} {pct_b:.0f}% ({init_b} inisiasi)."

            diff = abs(pct_a - pct_b)
            if diff > 30:
                evaluation["interpretation"] = "Sangat tidak seimbang - mungkin menunjukkan dinamika kekuasaan yang tidak setara."
                evaluation["risk"] = "high_imbalance"
                evaluation["score"] = 2
            elif diff > 15:
                evaluation["interpretation"] = "Cukup tidak seimbang - mungkin menunjukkan dinamika harapan yang berbeda."
                evaluation["risk"] = "moderate_imbalance"
                evaluation["score"] = 3
            else:
                evaluation["interpretation"] = "Agak seimbang - berbagi tanggung jawab inisiasi yang cukup baik."
                evaluation["risk"] = "balanced"
                evaluation["score"] = 4

            if gap_a > 0 or gap_b > 0:
                evaluation["gap_context"] = f"Episode gap teramati: {a} {gap_a}, {b} {gap_b} (gap episode rata-rata {episode_gap:.0f} menit)."
            if low_sample:
                evaluation["caveat"] = "Ukuran sampel kecil - interpretasi dengan hati-hati."
        else:
            evaluation["insight"] = f"Banyak peserta ({len(sender_list)}) terlibat dalam analisis keseimbangan inisiasi."
            evaluation["interpretation"] = "Komposisi peserta yang kompleks - keseimbangan mungkin sulit dinilai dalam grup yang lebih besar."
            evaluation["score"] = 2

        return evaluation

    def _evaluate_questions_context(self, findings: Dict[str, Any],
                                   function_name: str) -> Dict[str, Any]:
        evaluation = {}

        if not findings:
            evaluation["insight"] = "Tidak ada data pertanyaan untuk dianalisis."
            evaluation["score"] = 0
            return evaluation

        sender_list = list(findings.keys())

        if len(sender_list) == 2:
            a, b = sender_list
            fa = findings[a]
            fb = findings[b]

            q_a = fa.get("questions_asked", 0) or 0
            q_b = fb.get("questions_asked", 0) or 0
            qpm_a = fa.get("questions_per_message", 0.0) or 0.0
            qpm_b = fb.get("questions_per_message", 0.0) or 0.0
            ans_a = fa.get("estimated_answered", 0) or 0
            ans_b = fb.get("estimated_answered", 0) or 0
            rate_a = fa.get("answer_rate", 0.0) or 0.0
            rate_b = fb.get("answer_rate", 0.0) or 0.0
            avail_a = fa.get("answer_rate_available", False)
            avail_b = fb.get("answer_rate_available", False)

            evaluation["insight"] = f"Pertanyaan diajukan: {a} {q_a} ({qpm_a:.1f}/pesan), {b} {q_b} ({qpm_b:.1f}/pesan)."

            total_q = q_a + q_b
            if total_q == 0:
                evaluation["interpretation"] = "Tidak ada pertanyaan dalam percakapan - pertukaran pernyataan semata."
                evaluation["dynamics"] = "declarative_only"
                evaluation["score"] = 2
            elif q_a == 0 or q_b == 0:
                only_asker = a if q_a > 0 else b
                evaluation["interpretation"] = f"Hanya {only_asker} yang bertanya - dinamis interrogarif/jawar."
                evaluation["dynamics"] = "one_sided_questioning"
                evaluation["score"] = 2
            else:
                if avail_a and avail_b:
                    evaluation["interpretation"] = f"Keduanya bertanya dan menjawab: {a} jawab rate {rate_a:.0f}%, {b} jawab rate {rate_b:.0f}%."
                    evaluation["dynamics"] = "reciprocal_inquiry"
                    evaluation["score"] = 4
                else:
                    evaluation["interpretation"] = "Keduanya bertanya namun data jawaban tidak lengkap."
                    evaluation["dynamics"] = "mutual_questioning"
                    evaluation["score"] = 3

            if qpm_a > 0.5 or qpm_b > 0.5:
                evaluation["caveat"] = "Frekuensi pertanyaan tinggi - mungkin tipe wawancara atau investigasi."
        else:
            evaluation["insight"] = f"Banyak peserta ({len(sender_list)}) terlibat dalam analisis pertanyaan."
            evaluation["interpretation"] = "Pola pertanyaan yang kompleks dalam grup."
            evaluation["score"] = 2

        return evaluation

    def _evaluate_repetition_context(self, findings: Dict[str, Any],
                                    function_name: str) -> Dict[str, Any]:
        evaluation = {}

        if not findings:
            evaluation["insight"] = "Tidak ada data repetisi untuk dianalisis."
            evaluation["score"] = 0
            return evaluation

        sender_list = list(findings.keys())
        total_repetitions = 0
        for sender in sender_list:
            for category, count in findings.get(sender, {}).items():
                total_repetitions += count

        if total_repetitions == 0:
            evaluation["insight"] = "Tidak terdeteksi frasa berulang yang signifikan."
            evaluation["interpretation"] = "Percakapan bervariasi dengan baik, tidak menunjukkan pola pengulangan berlebihan."
            evaluation["score"] = 4
        else:
            all_reps = []
            for sender in sender_list:
                for cat, count in findings.get(sender, {}).items():
                    if count > 0:
                        all_reps.append((sender, cat, count))
            all_reps.sort(key=lambda x: x[2], reverse=True)
            top = all_reps[:3]
            rep_str = ", ".join([f"{s}: '{c}' ({n}x)" for s, c, n in top])
            evaluation["insight"] = f"Terdeteksi {total_repetitions} frasa berulang. Teratas: {rep_str}."
            
            if total_repetitions > 10:
                evaluation["interpretation"] = "Repetisi tinggi - mungkin menunjukkan kegundahan, emphasis, atau gaya komunikasi ritualistik."
                evaluation["dynamics"] = "high_repetition"
                evaluation["score"] = 2
            elif total_repetitions > 3:
                evaluation["interpretation"] = "Repetisi moderat - beberapa frasa digunakan berulang untuk penekanan."
                evaluation["dynamics"] = "moderate_repetition"
                evaluation["score"] = 3
            else:
                evaluation["interpretation"] = "Repetisi rendah - percakapan alami dengan pengulangan minimal."
                evaluation["dynamics"] = "low_repetition"
                evaluation["score"] = 4

        return evaluation

    def _evaluate_validation_seeking_context(self, findings: Dict[str, Any],
                                            function_name: str) -> Dict[str, Any]:
        evaluation = {}

        if not findings:
            evaluation["insight"] = "Tidak ada data pencarian validasi untuk dianalisis."
            evaluation["score"] = 0
            return evaluation

        sender_list = list(findings.keys())
        total_seeking = 0
        for sender in sender_list:
            total_seeking += findings.get(sender, {}).get("count", 0)

        if total_seeking == 0:
            evaluation["insight"] = "Tidak terdeteksi perilaku mencari validasi secara eksplisit."
            evaluation["interpretation"] = "Percakapan tidak menunjukkan kebutuhan validasi yang terlihat - mungkin sudah aman/percaya diri."
            evaluation["score"] = 4
        else:
            details = []
            for sender in sender_list:
                count = findings.get(sender, {}).get("count", 0)
                sample = findings.get(sender, {}).get("sample_size", 0)
                prop = findings.get(sender, {}).get("proportion", 0.0)
                if count > 0:
                    details.append(f"{sender}: {count}/{sample} ({prop:.0%})")
            evaluation["insight"] = f"Perilaku mencari validasi terdeteksi: {', '.join(details)}."
            evaluation["interpretation"] = "Seorang atau kedua peserta mencari konfirmasi/reassurance - mungkin menunjukkan kecemasan atau ketidakpastian."
            evaluation["dynamics"] = "validation_seeking_present"
            evaluation["score"] = 3

        return evaluation

    def _evaluate_after_read_context(self, findings: Dict[str, Any],
                                    function_name: str) -> Dict[str, Any]:
        evaluation = {}

        if not findings:
            evaluation["insight"] = "Tidak ada data double-text untuk dianalisis."
            evaluation["score"] = 0
            return evaluation

        sender_list = list(findings.keys())
        total_double = 0
        details = []
        for sender in sender_list:
            count = findings.get(sender, {}).get("double_text_count", 0)
            total_double += count
            if count > 0:
                details.append(f"{sender}: {count}x")

        if total_double == 0:
            evaluation["insight"] = "Tidak ada double-text (pesan beruntun tanpa respons) terdeteksi."
            evaluation["interpretation"] = "Pola pertukaran sehat - peserta menunggu respons sebelum mengirim pesan baru."
            evaluation["score"] = 4
        else:
            evaluation["insight"] = f"Double-text terdeteksi: {', '.join(details)} (total {total_double}x)."
            if total_double > 5:
                evaluation["interpretation"] = "Double-text sering - mungkin menunjukkan kecemasan, ketidaksabaran, atau asimetri keterlibatan."
                evaluation["dynamics"] = "high_double_text"
                evaluation["score"] = 2
            else:
                evaluation["interpretation"] = "Double-text occasionally - mungkin follow-up alami atau klarifikasi."
                evaluation["dynamics"] = "occasional_double_text"
                evaluation["score"] = 3

        return evaluation

    def _evaluate_emotion_timeline_context(self, findings: Dict[str, Any],
                                          function_name: str) -> Dict[str, Any]:
        evaluation = {}

        if not findings:
            evaluation["insight"] = "Tidak ada data timeline emosi untuk dianalisis."
            evaluation["score"] = 0
            return evaluation

        timeline = findings.get("timeline", [])
        trend = findings.get("trend", "Data tidak cukup untuk tren bulanan")
        trend_dir = findings.get("trend_direction", "Tidak ada data")
        trend_avail = findings.get("trend_available", False)
        total_months = findings.get("total_months", 0)
        qualifying = findings.get("qualifying_months", 0)
        low_sample = findings.get("low_sample_months", 0)
        pos_ratio = findings.get("pos_slope_per_month", 0.0)
        neg_ratio = findings.get("neg_slope_per_month", 0.0)
        net_ratio = findings.get("net_slope_per_month", 0.0)

        if not timeline:
            evaluation["insight"] = "Timeline emosi kosong - tidak ada data bulanan."
            evaluation["score"] = 1
            return evaluation

        if not trend_avail:
            evaluation["insight"] = f"Data emosi tersedia untuk {total_months} bulan ({qualifying} bulan memenuhi syarat, {low_sample} sampel kecil). Tidak cukup untuk analisis tren."
            evaluation["interpretation"] = "Data tidak memadai untuk menentukan arah perubahan emosi seiring waktu."
            evaluation["score"] = 2
            return evaluation

        evaluation["insight"] = f"Tren emosi {total_months} bulan: {trend_dir}. Positif slope: {pos_ratio:.3f}/bulan, Negatif slope: {neg_ratio:.3f}/bulan, Net: {net_ratio:.3f}/bulan."

        if "meningkat" in trend.lower() or "improving" in trend.lower() or pos_ratio > neg_ratio:
            evaluation["interpretation"] = "Tren emosi cenderung membaik seiring waktu - dinamika relasi positif."
            evaluation["dynamics"] = "improving_sentiment"
            evaluation["score"] = 4
        elif "menurun" in trend.lower() or "declining" in trend.lower() or neg_ratio > pos_ratio:
            evaluation["interpretation"] = "Tren emosi cenderung memburuk - perlu perhatian pada kesehatan relasi."
            evaluation["dynamics"] = "declining_sentiment"
            evaluation["score"] = 2
        else:
            evaluation["interpretation"] = "Emosi relatif stabil tanpa tren dominan."
            evaluation["dynamics"] = "stable_sentiment"
            evaluation["score"] = 3

        return evaluation

    def _evaluate_relationship_stage_context(self, findings: Dict[str, Any],
                                            function_name: str) -> Dict[str, Any]:
        evaluation = {}

        if not findings:
            evaluation["insight"] = "Tidak ada data klasifikasi tahap relasi."
            evaluation["score"] = 0
            return evaluation

        pattern_key = findings.get("pattern_key", "unknown")
        pattern_label = findings.get("pattern_label", "Tidak diketahui")
        classification_avail = findings.get("classification_available", False)
        confidence = findings.get("heuristic_confidence", 0.0)
        ci = findings.get("confidence_interval_95", 0.0)
        n_messages = findings.get("sample_size_messages", 0)
        n_participants = findings.get("sample_size_participants", 0)
        duration = findings.get("duration_days", 0.0)
        implications = findings.get("communication_implications", [])
        limitations = findings.get("limitations", [])

        if not classification_avail:
            evaluation["insight"] = f"Klasifikasi tidak tersedia: {findings.get('classification_unavailable_reason', 'alasan tidak diketahui')}."
            evaluation["score"] = 1
            return evaluation

        evaluation["insight"] = f"Pola diklasifikasikan: {pattern_label} (confidence {confidence:.2f}, n={n_messages} pesan, {duration:.1f} hari)."

        if confidence >= 0.7:
            evaluation["interpretation"] = f"Klasifikasi dengan keyakinan tinggi: {pattern_label}. Komunikasi konsisten dengan pola ini."
            evaluation["score"] = 5
        elif confidence >= 0.4:
            evaluation["interpretation"] = f"Klasifikasi moderat: {pattern_label}. Pola terlihat tapi dengan variasi."
            evaluation["score"] = 3
        else:
            evaluation["interpretation"] = f"Klasifikasi keyakinan rendah: {pattern_label}. Perlu lebih banyak data untuk konfirmasi."
            evaluation["score"] = 2

        if implications:
            evaluation["implications"] = implications[:3]
        if limitations:
            evaluation["limitations"] = limitations[:3]

        return evaluation

    def _evaluate_generic_context(self, findings: Dict[str, Any],
                                 function_name: str) -> Dict[str, Any]:
        evaluation = {}

        sender_list = list(findings.keys())

        evaluation["insight"] = f"Data analisis tersedia dari {len(sender_list)} peserta."
        evaluation["interpretation"] = "Data representasi percakapan yang memadai."
        evaluation["score"] = 3

        return evaluation

    def _calculate_confidence_level(self, findings: Dict[str, Any]) -> int:
        if not findings:
            return 1

        confidence_score = 5

        for sender_data in findings.values():
            if sender_data is not None and isinstance(sender_data, dict):
                if "total_messages" in sender_data and sender_data["total_messages"] < 5:
                    confidence_score -= 1
                if "count" in sender_data and sender_data["count"] < 3:
                    confidence_score -= 1
                if "sample_size" in sender_data and sender_data["sample_size"] < 3:
                    confidence_score -= 1

        for sender_data in findings.values():
            if sender_data is not None and isinstance(sender_data, dict):
                if any(value is None for key, value in sender_data.items()
                       if key not in ["name", "type", "sender"]):
                    confidence_score -= 1

        return max(1, min(5, confidence_score))

    def _assess_data_quality(self, findings: Dict[str, Any]) -> Dict[str, Any]:
        quality = {
            "completeness": 5,
            "consistency": 5,
            "validity": 5
        }

        if not findings:
            return {"overall_score": 1, "issues": ["Tidak ada data"]}

        for sender_data in findings.values():
            if sender_data is not None and isinstance(sender_data, dict):
                if sender_data.get("total_messages", 0) == 0:
                    quality["completeness"] -= 1
                if sender_data.get("count", 0) == 0:
                    quality["completeness"] -= 1

        sender_values = []
        for sender_data in findings.values():
            if sender_data is not None and isinstance(sender_data, dict):
                sender_values.append(sender_data.get("total_messages", 0))

        if len(sender_values) >= 2:
            if max(sender_values) / (min(sender_values) if min(sender_values) > 0 else 1) > 10:
                quality["consistency"] -= 1

        for sender_data in findings.values():
            if sender_data is not None and isinstance(sender_data, dict) and "avg_words" in sender_data and sender_data["avg_words"] is not None:
                if sender_data["avg_words"] < 0 or sender_data["avg_words"] > 10000:
                    quality["validity"] -= 1

        overall_score = (quality["completeness"] + quality["consistency"] + quality["validity"]) // 3

        issues = []
        if quality["completeness"] < 3:
            issues.append("Banyak pengirim memiliki sedikit atau tidak ada pesan")
        if quality["consistency"] < 3:
            issues.append("Variasi besar dalam nilai di antara pengirim")
        if quality["validity"] < 3:
            issues.append("Beberapa nilai tampak tidak valid atau ekstrim")

        return {
            "overall_score": overall_score,
            "completeness": quality["completeness"],
            "consistency": quality["consistency"],
            "validity": quality["validity"],
            "issues": issues if issues else ["Tidak ada masalah kualitas yang teridentifikasi"]
        }
