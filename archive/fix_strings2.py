with open('chat_analyzer_enhanced.py', 'r') as f:
    content = f.read()

# Fix the broken strings in markdown_to_docx
content = content.replace("lines = markdown.split('\n1415|')", "lines = markdown.split('\\n')")
content = content.replace("code_text = '\\n1425|'.join(code_lines)", "code_text = '\\n'.join(code_lines)")

with open('chat_analyzer_enhanced.py', 'w') as f:
    f.write(content)
print('Fixed broken strings')