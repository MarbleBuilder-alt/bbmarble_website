import os
import json
import re

def clean_location(raw):
    """Turn the leftover filename text into a clean caption, e.g. 'custom-cupertino- _' -> 'Cupertino'."""
    loc = re.sub(r'[^a-z ]', ' ', raw.replace('-', ' '))   # drop ~ . _ digits etc.
    words = loc.split()
    words = [w for w in words if w != 'custom']             # 'Custom Cupertino' -> 'Cupertino'
    if len(words) > 1 and words[0] == 'project':            # 'Project Showroom' -> 'Showroom'
        words = words[1:]
    if len(words) > 1 and len(words[-1]) == 1:              # 'Millbrae A' -> 'Millbrae'
        words = words[:-1]
    return ' '.join(words).title()


base_dir = './assets/projects' 
gallery_data = []

# Rooms we are looking for
room_types = ['kitchen', 'bathroom', 'laundry', 'outdoor', 'fireplace', 'office']

for root, dirs, files in os.walk(base_dir):
    # Skip photos sitting loose in assets/projects (not in a year/Archive folder):
    # their web paths come out wrong and they show as broken images.
    if os.path.normpath(root) == os.path.normpath(base_dir):
        continue
    for filename in files:
        if filename.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
            # Skip copies macOS/iCloud makes on a sync conflict, e.g. "Kitchen-Cupertino-2026_01 2.jpeg"
            if re.search(r' \d+\.[A-Za-z]+$', filename):
                continue

            clean_name = filename.lower().replace('.jpeg', '').replace('.jpg', '').replace('.png', '')
            
            # Default values
            filter_tag = "other"
            detected_loc = "Project"
            year_tag = os.path.basename(root) if os.path.basename(root).isdigit() else "Before"  # Archive: no known year

            # 1. Extract Room Type
            for room in room_types:
                if room in clean_name:
                    filter_tag = room
                    break
            
            # 2. Extract Year
            parts = clean_name.split('-')
            found_year = next((p for p in parts if p.isdigit() and len(p) == 4), year_tag)
            year_tag = found_year

            # 2b. Job number: a second job in the same city and year is named with
            # its number after the year, e.g. Kitchen-San Jose-2026-2_01.jpeg (default job 1)
            job_match = re.search(r'-' + re.escape(year_tag) + r'-(\d+)_\d+$', clean_name) if year_tag.isdigit() else None
            job = int(job_match.group(1)) if job_match else 1

            # 3. Extract Location (The part between Room and Year)
            loc_step = clean_name.replace(filter_tag, '').replace(year_tag, '')
            for i in range(10): loc_step = loc_step.replace(str(i), '')
            detected_loc = clean_location(loc_step)
            
            if not detected_loc: detected_loc = "Bay Area"

            relative_src = f"assets/projects/{os.path.basename(root)}/{filename}"
            
            gallery_data.append({
                "location": detected_loc,
                "filter_tag": filter_tag,
                "year": year_tag,
                "job": job,
                "src": relative_src
            })

# --- SORTING LOGIC ---
# Newest year first. Within a year, the most recently added photos come first,
# using the date each file was first committed to git (renames keep the original date).
# Photos not yet committed count as newest. Ties fall back to location (as before).
import subprocess, time

def get_added_dates():
    # -B -M: also follow photos renamed onto a name another photo just left (renumbering).
    # Renames inside one commit are applied together, so a reused number keeps the right date.
    dates = {}
    try:
        out = subprocess.run(
            ['git', 'log', '--reverse', '-B', '-M', '--format=C%ct', '--name-status', '--', 'assets/projects'],
            capture_output=True, text=True, check=True).stdout
    except Exception:
        return dates
    t, pending = 0, []
    def flush():
        snap = dict(dates)
        for kind, a, b in pending:
            if kind == 'A':
                dates[a] = t
            else:
                dates[b] = snap.get(a, t)
        pending.clear()
    for line in out.splitlines():
        if line.startswith('C') and line[1:].isdigit():
            flush()
            t = int(line[1:])
            continue
        parts = line.split('\t')
        if parts[0] == 'A' and len(parts) == 2:
            pending.append(('A', parts[1], None))
        elif parts[0].startswith('R') and len(parts) == 3:
            pending.append(('R', parts[1], parts[2]))
    flush()
    return dates

added = get_added_dates()
now = int(time.time())
for item in gallery_data:
    item['_added'] = added.get(item['src'], now)

gallery_data.sort(key=lambda x: (x['year'] if x['year'].isdigit() else '0000', x['_added'], x['location'], x['src']), reverse=True)
for item in gallery_data:
    del item['_added']

with open('gallery-data.json', 'w') as f:
    json.dump(gallery_data, f, indent=4)

print(f"--- Processed {len(gallery_data)} photos ---")
print(f"Filters found: {set(item['filter_tag'] for item in gallery_data)}")

# Rebuild projects.html (preview images + page) from the refreshed gallery-data.json
try:
    import build_projects
    build_projects.build()
except SystemExit as e:
    print(e)
    print("gallery-data.json was updated, but projects.html was not rebuilt.")
