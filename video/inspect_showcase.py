import re

with open('feature_showcase.html', 'r', encoding='utf-8') as f:
    text = f.read()

frames = re.findall(r'<div class="frame[^"]*" id="f(\d+)">([\s\S]*?)</div>\s*<!--\s*FRAME', text + '<!-- FRAME')
print(f"Found {len(frames)} frames")
for fid, body in frames:
    title = re.search(r'<div class="card-title">([\s\S]*?)</div>', body)
    t_text = re.sub(r'<[^>]+>', ' ', title.group(1)).strip() if title else "NO TITLE"
    sub = re.search(r'<div class="sub-bar">([\s\S]*?)</div>', body)
    s_text = re.sub(r'<[^>]+>', ' ', sub.group(1)).strip() if sub else "NO SUB"
    print(f"Frame {fid}:")
    print(f"  Title: {' '.join(t_text.split())}")
    print(f"  Sub:   {' '.join(s_text.split())}")
