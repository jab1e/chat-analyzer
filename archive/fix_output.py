with open('chat_analyzer_enhanced.py', 'r') as f:
    content = f.read()

# Replace the output logic to support DOCX
old = '''        if args.output:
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
            print(markdown)'''

new = '''        if args.output:
            out_path = Path(args.output)
            if len(args.files) > 1 and out_path.is_dir():
                base_name = f"{chat_parser.messages[0].timestamp.strftime('%Y%m%d')}_{filepath.stem}_analysis"
            elif out_path.suffix == '' or len(args.files) > 1:
                out_path.mkdir(parents=True, exist_ok=True)
                base_name = f"{filepath.stem}_analysis"
            else:
                base_name = out_path.stem
                out_path.parent.mkdir(parents=True, exist_ok=True)

            if args.docx:
                out_file = out_path if out_path.suffix == '.docx' else out_path / f"{base_name}.docx"
                markdown_to_docx(markdown, out_file)
            else:
                out_file = out_path if out_path.suffix == '.md' else out_path / f"{base_name}.md"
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
            if args.docx:
                import tempfile
                with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as tmp:
                    markdown_to_docx(markdown, Path(tmp.name))
                    print(f"DOCX generated at: {tmp.name}", file=sys.stderr)
            else:
                print(markdown)'''

content = content.replace(old, new)
with open('chat_analyzer_enhanced.py', 'w') as f:
    f.write(content)
print('Updated output logic')