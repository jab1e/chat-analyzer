"""T-012 HTML Report Export Module - Self-contained offline HTML report with SVG charts."""
from pathlib import Path
from typing import List, Optional
import html

from ..models import AnalysisKey, AnalysisResult
from ..parsers import ChatParser

HTML_REPORT_AVAILABLE = True

def generate_html_report(
    results: List[AnalysisResult],
    parser: ChatParser,
    language: str = 'id',
    output_path: Optional[str] = None
) -> str:
    """
    Generate a self-contained offline HTML report with SVG emotion timeline
    and response-time charts.

    Args:
        results: List of AnalysisResult objects
        parser: ChatParser instance with messages
        language: 'id' or 'en'
        output_path: Optional path to save HTML file

    Returns:
        HTML string
    """
    # Use the existing ReportGenerator to produce Markdown first
    from ..reporting.markdown import ReportGenerator

    # Generate the markdown report
    md_gen = ReportGenerator(results, parser, language)
    markdown = md_gen.generate()

    # Convert markdown to HTML with basic styling and SVG charts
    html_content = _markdown_to_html(markdown, results, language)

    # Save if path provided
    if output_path:
        Path(output_path).write_text(html_content, encoding='utf-8')

    return html_content

def _markdown_to_html(markdown: str, results: List[AnalysisResult], language: str = 'id') -> str:
    """Convert markdown report to styled HTML with SVG charts."""
    # Basic markdown to HTML conversion
    lines = markdown.split('\n')
    html_lines = []
    in_code = False

    # Add HTML head with styling
    html_lines.append('''<!DOCTYPE html>
<html lang="''' + html.escape(language) + '''">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Laporan Analisis Pola Komunikasi Chat</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; max-width: 900px; margin: 0 auto; padding: 20px; background: #f9f9f9; }
        h1, h2, h3 { color: #2c3e50; border-bottom: 2px solid #e0e0e0; padding-bottom: 5px; }
        blockquote { border-left: 5px solid #4CAF50; margin: 1.5em 10px; padding: 1em 15px; background: #f0f8f0; color: #555; }
        table { border-collapse: collapse; width: 100%; margin: 1.5em 0; box-shadow: 0 2px 3px rgba(0,0,0,0.1); }
        th, td { border: 1px solid #ddd; padding: 10px; text-align: left; }
        th { background-color: #4CAF50; color: white; }
        tr:nth-child(even) { background-color: #f2f2f2; }
        code { background: #f4f4f4; padding: 2px 5px; border-radius: 3px; }
        .chart-container { margin: 2em 0; padding: 1em; background: white; border-radius: 5px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); }
        .chart-title { font-weight: bold; margin-bottom: 10px; color: #2c3e50; }
        .footer { margin-top: 3em; font-size: 0.9em; color: #666; border-top: 1px solid #ddd; padding-top: 1em; }
        .emoji { font-size: 1.2em; }
    </style>
</head>
<body>
''')

    # Process each line
    for line in lines:
        if line.startswith('# '):
            html_lines.append(f'<h1>{html.escape(line[2:])}</h1>')
        elif line.startswith('## '):
            html_lines.append(f'<h2>{html.escape(line[3:])}</h2>')
        elif line.startswith('### '):
            html_lines.append(f'<h3>{html.escape(line[4:])}</h3>')
        elif line.startswith('> '):
            # Collect blockquote lines
            html_lines.append(f'<blockquote>{html.escape(line[2:])}</blockquote>')
        elif line.startswith('- ') or line.startswith('* '):
            # List item - simplified
            html_lines.append(f'<p>• {html.escape(line[2:])}</p>')
        elif line.startswith('|') and '|' in line[1:]:
            # Table line - simplified handling
            # We'll let the browser render markdown tables by converting to simple HTML
            cells = [c.strip() for c in line.split('|')[1:-1]]
            if all(set(c) <= set('-: ') for c in cells if c):  # Separator line
                continue
            if not any(html_lines) or '<table' not in html_lines[-1]:
                html_lines.append('<table>')
                html_lines.append('<tr>' + ''.join(f'<th>{html.escape(c)}</th>' for c in cells) + '</tr>')
            else:
                html_lines.append('<tr>' + ''.join(f'<td>{html.escape(c)}</td>' for c in cells) + '</tr>')
        elif line.strip() == '':
            html_lines.append('<br>')
        else:
            # Paragraph
            if line.strip():
                html_lines.append(f'<p>{html.escape(line)}</p>')

    # Close any open table
    if '<table>' in html_lines and '</table>' not in html_lines:
        html_lines.append('</table>')

    # Add SVG charts if emotion timeline data is present
    for r in results:
        if r.key == AnalysisKey.EMOTION_TIMELINE and 'timeline' in r.findings:
            timeline_data = r.findings['timeline']
            if timeline_data and len(timeline_data) >= 1:
                html_lines.append(_generate_emotion_svg(timeline_data))
        elif r.key == AnalysisKey.RESPONSE_TIME and r.findings:
            html_lines.append(_generate_response_svg(r.findings))

    html_lines.append('''
<div class="footer">
    <p><em>Laporan ini dihasilkan secara otomatis. Gunakan untuk refleksi pribadi, bukan diagnosis.</em></p>
</div>
</body>
</html>''')

    return '\n'.join(html_lines)

def _generate_emotion_svg(timeline_data: list) -> str:
    """Generate SVG for emotion timeline."""
    if not timeline_data:
        return ''

    # Take first 12 months
    data = timeline_data[:12]
    # Use max ratio (pos or neg) for 0-100% ratio-based scaling, not total_messages volume
    max_val = max(
        max(d.get('pos_ratio', 0), d.get('neg_ratio', 0)) for d in data
    ) or 1

    svg_parts = []
    if timeline_data:
        svg_parts = ['<div class="chart-container">', '<div class="chart-title">📈 Timeline Emosi (Bulan)</div>', '<svg width="100%" height="250" viewBox="0 0 800 250">']

        # Bars
        bar_width = 600 / len(data)
        for i, d in enumerate(data):
            # Ratio-based scaling (0.0 to 1.0)
            # Each bar represents the total ratio space (pos + neg)
            # We scale to 180px height
            height = 180
            x = 50 + i * bar_width
            y = 200 - height

            # Positive bar
            pos_h = d.get('pos_ratio', 0) * height
            svg_parts.append(f'<rect class="emotion-bar" x="{x}" y="{y}" width="{bar_width-2}" height="{pos_h}" />')

            # Negative bar (stacked)
            neg_h = d.get('neg_ratio', 0) * height
            svg_parts.append(f'<rect class="negative-bar" x="{x}" y="{y + pos_h}" width="{bar_width-2}" height="{neg_h}" />')

            # Month label
            svg_parts.append(f'<text class="month-label" x="{x + bar_width/2}" y="220" text-anchor="middle">{html.escape(d.get("month", ""))}</text>')

        svg_parts.append('</svg>')
        svg_parts.append('</div>')

    return '\n'.join(svg_parts) if svg_parts else ''

def _generate_response_svg(findings: dict) -> str:
    """Generate SVG for response time."""
    senders = [k for k in findings.keys() if k not in ['skipped_mixed_tz_pairs', 'total_skipped_mixed_tz_pairs']]
    if not senders:
        return ''

    # Filter out senders with None avg_hours (and also collect median_hours)
    senders_with_data = []
    for s in senders:
        ah = findings[s].get('avg_hours')
        mh = findings[s].get('median_minutes')  # median in minutes, convert to hours
        if ah is not None:
            # Convert median from minutes to hours if available
            median_h = (mh / 60) if mh is not None else None
            senders_with_data.append((s, ah, median_h, mh))

    if not senders_with_data:
        return ''

    max_hours = max(ah for _, ah, _, _ in senders_with_data) or 1

    svg_parts = ['<div class="chart-container">', '<div class="chart-title">⏱️ Waktu Respons Rata-rata & Median</div>', '<svg width="100%" height="200" viewBox="0 0 600 200">']

    bar_width = 400 / len(senders_with_data)
    for i, (sender, ah, median_h, mh) in enumerate(senders_with_data):
        height = (ah / max_hours) * 150
        median_height = 0
        if median_h is not None:
            median_height = (median_h / max_hours) * 150
        x = 50 + i * bar_width
        y = 180 - height

        # Draw average bar
        svg_parts.append(f'<rect class="response-bar avg" x="{x}" y="{y}" width="{bar_width-2}" height="{height}" />')
        # Draw median bar (stacked on top or as separate indicator)
        if median_h is not None:
            svg_parts.append(f'<rect class="response-bar median" x="{x}" y="{y - median_height}" width="{bar_width-2}" height="{median_height}" />')
        # Axis label with avg
        svg_parts.append(f'<text class="axis-label" x="{x + bar_width/2}" y="{y - 5}" text-anchor="middle">{ah:.1f}h avg/{mh:.1f}min median</text>' if median_h is not None else f'<text class="axis-label" x="{x + bar_width/2}" y="{y - 5}" text-anchor="middle">{ah:.1f}h</text>')
        svg_parts.append(f'<text class="month-label" x="{x + bar_width/2}" y="195" text-anchor="middle">{html.escape(sender)}</text>')

    svg_parts.append('</svg>')
    svg_parts.append('</div>')
    return '\n'.join(svg_parts)