# Fix CRLF in string literals
with open('chat_analyzer_enhanced.py', 'rb') as f:
    data = f.read()

# Replace literal CRLF inside string with \n escape
# Pattern: markdown.split('<CR><LF>')
data = data.replace(b"markdown.split('\\r\\n')", b"markdown.split('\\\\n')")
data = data.replace(b"code_text = '\\r\\n'.join", b"code_text = '\\\\n'.join")

with open('chat_analyzer_enhanced.py', 'wb') as f:
    f.write(data)

print("Fixed. Now checking...")
with open('chat_analyzer_enhanced.py', 'rb') as f:
    content = f.read()
idx = content.find(b'lines = markdown.split')
print(content[idx:idx+50])
