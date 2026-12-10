with open('index.html', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'class="top"' in l:
        print(f"Match at line {i+1}:")
        for k in range(max(0, i-1), min(len(lines), i+15)):
            print(f"{k+1}: {repr(lines[k])}")
        break
