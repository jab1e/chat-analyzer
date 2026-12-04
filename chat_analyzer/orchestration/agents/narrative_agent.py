from typing import Dict, Any, List
import json
from ...analysis.analyzer import ChatAnalyzer
class NarrativeAgent:
    """
    Agent responsible for generating human-readable reports.
    """
    
    def generate_report(self, insights: Dict[str, Any], 
                       metrics: Dict[str, Any]) -> str:
        report_parts = []
        
        report_parts.append(self._generate_header(metrics))
        
        for function_name, insight in insights.items():
            if "error" in insight:
                report_parts.append(self._generate_error_section(function_name, insight))
            else:
                report_parts.append(self._generate_analysis_section(
                    function_name, insight, metrics
                ))
        
        report_parts.append(self._generate_summary_section(insights, metrics))
        
        return "\n\n".join(report_parts)
    
    def generate_specific_report(self, insights: Dict[str, Any], 
                                metrics: Dict[str, Any], 
                                function_name: str) -> str:
        report_parts = []
        
        report_parts.append(self._generate_specific_header(function_name))
        
        if "error" not in insights:
            report_parts.append(self._generate_analysis_section(
                function_name, insights, metrics
            ))
        else:
            report_parts.append(self._generate_error_section(function_name, insights))
        
        report_parts.append(self._generate_specific_summary(insights, metrics, function_name))
        
        return "\n\n".join(report_parts)
    
    def _generate_header(self, metrics: Dict[str, Any]) -> str:
        from datetime import datetime
        import textwrap

        participants = metrics.get("participants", set())
        total_messages = metrics.get("total_messages", 0)

        return textwrap.dedent(f"""\
            # Laporan Analisis Percakapan Chat

            **Tanggal Analisis:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            **Total Peserta:** {len(participants)}
            **Total Pesan:** {total_messages}
            **Versi Pipeline:** 2.0.0

            ---

            Laporan ini dihasilkan menggunakan metode analisis berbasis agent yang melibatkan tiga fase:
            1. **Ekstraksi Metrik** - Mengumpulkan data mentah
            2. **Evaluasi Kontekstual** - Menerapkan analisis yang mendalam
            3. **Generasi Narasi** - Menghasilkan laporan yang mudah dibaca

            ---
            """)
    
    def _generate_specific_header(self, function_name: str) -> str:
        return f"# Laporan Analisis Khusus: {function_name.replace('analyze_', '').replace('_', ' ').title()}\n\n"
    
    def _generate_error_section(self, function_name: str, error_insight: Dict[str, Any]) -> str:
        return f"## {function_name.replace('analyze_', '').replace('_', ' ').title()}\n\n❌ **Analisis Gagal:** {error_insight.get('error', 'Kesalahan tidak diketahui')}\n\n"
    
    def _generate_analysis_section(self, function_name: str, insight: Dict[str, Any], 
                                 metrics: Dict[str, Any]) -> str:
        function_display_name = function_name.replace("analyze_", "").replace("_", " ").title()
        
        section = f"## {function_display_name}\n\n"
        
        section += f"### Pemahaman Kontekstual\n"
        section += f"{insight.get('insight', 'Tidak ada pemahaman kontekstual yang tersedia')}\n\n"
        
        if "interpretation" in insight:
            section += f"### Interpretasi\n"
            section += f"{insight['interpretation']}\n\n"
        
        if "dynamics" in insight:
            section += f"### Dinamika Komunikasi\n"
            section += f"{insight['dynamics']}\n\n"
        
        if "risk" in insight:
            section += f"### Penilaian Risiko\n"
            risk_text = {
                "high_imbalance": "Ketidakseimbangan tinggi - mungkin menunjukkan dinamika relasi yang tidak sehat",
                "moderate_imbalance": "Ketidakseimbangan sedang - mungkin menunjukkan masalah komunikasi yang tersembunyi",
                "balanced": "Keseimbangan yang baik - tidak ada risiko yang teridentifikasi"
            }.get(insight["risk"], insight["risk"])
            section += f"{risk_text}\n\n"
        
        if "confidence_level" in insight or "data_quality" in insight:
            section += f"### Kualitas Analisis\n"
            if "confidence_level" in insight:
                confidence_map = {
                    1: "Sangat rendah - sangat sedikit data pendukung",
                    2: "Rendah - dukungan data yang terbatas",
                    3: "Sedang - dukungan data yang moderat",
                    4: "Tinggi - dukungan data yang kuat",
                    5: "Sangat tinggi - dukungan data yang komprehensif"
                }
                section += f"- **Tingkat Keyakinan:** {confidence_map.get(insight['confidence_level'], 'Tidak diketahui')}\n"
            
            if "data_quality" in insight:
                quality = insight["data_quality"]
                section += f"- **Skor Kualitas Data:** {quality.get('overall_score', 'N/A')}/5\n"
                if quality.get("issues"):
                    section += f"- **Masalah Kualitas:** {', '.join(quality['issues'][:3])}\n"
            
            section += "\n"
        
        if function_name in metrics.get("analysis_results", {}):
            result_data = metrics["analysis_results"][function_name]
            if "findings" in result_data:
                for sender, data in result_data["findings"].items():
                    section += f"- **{sender}:** "
                    section += self._format_finding_summary(data)
                    section += "\n"
            else:
                section += "- Tidak ada data rinci yang tersedia\n"
        
        section += "\n"
        
        return section
    
    def _format_finding_summary(self, finding_data: Any) -> str:
        if finding_data is None:
            return "Tidak ada data"
        
        if isinstance(finding_data, dict):
            summary_parts = []
            
            if "count" in finding_data:
                summary_parts.append(f"{finding_data['count']} pesan")
            
            if "avg_words" in finding_data and finding_data["avg_words"] is not None:
                summary_parts.append(f"rata-rata {finding_data['avg_words']:.0f} kata")
            
            if "avg_minutes" in finding_data and finding_data["avg_minutes"] is not None:
                avg_minutes = finding_data["avg_minutes"]
                if avg_minutes < 60:
                    summary_parts.append(f"rata-rata {avg_minutes:.0f} menit")
                else:
                    avg_hours = avg_minutes / 60
                    summary_parts.append(f"rata-rata {avg_hours:.1f} jam")
            
            if "percentage" in finding_data:
                summary_parts.append(f"{finding_data['percentage']}% partisipasi")
            
            if "questions_asked" in finding_data:
                summary_parts.append(f"{finding_data['questions_asked']} pertanyaan")
            
            if "activity_opening_count" in finding_data:
                summary_parts.append(f"{finding_data['activity_opening_count']} pembukaan")
            
            # For other dict keys, summarize the values
            for key, value in finding_data.items():
                if key in ["count", "avg_words", "avg_minutes", "percentage", "questions_asked", "activity_opening_count"]:
                    continue
                if value is not None:
                    if isinstance(value, (int, float, str, bool)):
                        summary_parts.append(f"{key}={value}")
                    elif isinstance(value, (list, tuple)):
                        if len(value) > 0 and isinstance(value[0], (int, float, str, bool)):
                            summary_parts.append(f"{key}: {len(value)} item")
                        else:
                            summary_parts.append(f"{key}: {type(value).__name__} ({len(value)} elemen)")
        
            return ", ".join(summary_parts) if summary_parts else "Tidak ada metrik yang teridentifikasi"
        
        if isinstance(finding_data, (list, tuple)):
            if len(finding_data) > 0 and isinstance(finding_data[0], (int, float, str, bool)):
                return f"{len(finding_data)} item"
            return f"{len(finding_data)} elemen"
        
        if isinstance(finding_data, bool):
            return "Ya" if finding_data else "Tidak"
        
        if isinstance(finding_data, (int, float)):
            return str(finding_data)
        
        if isinstance(finding_data, str):
            return finding_data
        
        return "Tidak ada data"    
    def _generate_summary_section(self, insights: Dict[str, Any], 
                                metrics: Dict[str, Any]) -> str:
        summary = """## Ringkasan Keseluruhan

### Pemahaman Terakhir
{key_insights}

### Rekomendasi untuk Perbaikan
{recommendations}

### Metrik Penting
{key_metrics}

---
*Laporan ini dihasilkan secara otomatis menggunakan pipeline analisis berbasis agent. Silakan gunakan temuan ini sebagai panduan untuk keputusan yang lebih baik.*
"""
        
        key_insights = []
        for function_name, insight in insights.items():
            if "score" in insight and insight["score"] >= 3:
                key_insights.append(f"- **{function_name.replace('analyze_', '').replace('_', ' ')}:** {insight.get('insight', '')}")
        
        if not key_insights:
            key_insights = ["- Tidak ada insight yang signifikan teridentifikasi"]
        
        recommendations = []
        for function_name, insight in insights.items():
            if insight.get("risk") == "high_imbalance":
                recommendations.append(f"- **{function_name.replace('analyze_', '').replace('_', ' ')}:** Pertimbangkan intervensi untuk menyeimbangkan dinamika komunikasi")
            elif insight.get("risk") == "moderate_imbalance":
                recommendations.append(f"- **{function_name.replace('analyze_', '').replace('_', ' ')}:** Perhatikan potensi masalah komunikasi tersembunyi")
        
        if not recommendations:
            recommendations = ["- Tidak ada rekomendasi spesifik yang diperlukan berdasarkan data saat ini"]
        
        key_metrics = []
        if "participants" in metrics:
            key_metrics.append(f"- **Peserta:** {len(metrics['participants'])}")
        
        if "analysis_results" in metrics:
            total_analyses = len(metrics["analysis_results"]) - sum(
                1 for result in metrics["analysis_results"].values() 
                 if "error" in result
            )
            failed_analyses = sum(
                1 for result in metrics["analysis_results"].values() 
                if "error" in result
            )
            key_metrics.append(f"- **Analisis Berhasil:** {total_analyses}/{len(metrics['analysis_results'])}")
            if failed_analyses > 0:
                key_metrics.append(f"- **Analisis Gagal:** {failed_analyses}")
        
        return summary.format(
            key_insights="\n".join(key_insights[:3]),
            recommendations="\n".join(recommendations[:3]),
            key_metrics="\n".join(key_metrics)
        )