"""Refresh index.html with the latest NESO figures. Stops without changing the page if anything looks wrong."""
import csv, datetime, json, re, sys, urllib.request

URL = ("https://api.neso.energy/dataset/88313ae5-94e4-4ddc-a790-593554d8c6b9/resource/"
       "f93d1835-75bc-43e5-84ad-12472b180a98/download/df_fuel_ckan.csv")

if len(sys.argv) > 1:
    path = sys.argv[1]  # use a file already on disk
else:
    path = "neso.csv"
    urllib.request.urlretrieve(URL, path)

days = {}  # date -> [wind, solar, hydro, total, half hours]
with open(path, newline="", encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        d = days.setdefault(row["DATETIME"][:10], [0.0, 0.0, 0.0, 0.0, 0])
        d[0] += float(row["WIND"]) + float(row["WIND_EMB"])
        d[1] += float(row["SOLAR"])
        d[2] += float(row["HYDRO"])
        d[3] += float(row["GENERATION"])
        d[4] += 1

today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
complete = sorted(k for k, v in days.items() if v[4] >= 46 and k < today and v[3] > 0)

table = {}
for k in complete:
    wind, solar, hydro, total, _ = days[k]
    table.setdefault(k[5:], []).append([int(k[:4])] + [round(100 * x / total, 3) for x in (wind, solar, hydro)])

with open("index.html", encoding="utf-8") as f:
    page = f.read()
data = re.search(r"const A=(\{.*?\});\n", page)
if not data:
    sys.exit("Could not find the data in index.html")
old_count = sum(len(v) for v in json.loads(data.group(1)).values())
if len(table) != 366 or len(complete) < old_count:
    sys.exit(f"Download looks incomplete ({len(complete)} days, page has {old_count}). Page left unchanged.")

page = page[:data.start()] + "const A=" + json.dumps(table, separators=(",", ":")) + ";\n" + page[data.end():]
last = datetime.date.fromisoformat(complete[-1])
page, n = re.subn(r'(<span id="upto">)[^<]*(</span>)', rf"\g<1>{last.day} {last:%B %Y}\g<2>", page)
if n != 1:
    sys.exit("Could not find the date in the subtitle")
# from now on the figures come straight from NESO, so credit it directly
page = re.sub(r'Source: <a href="https://datahub\.io[^>]*>DataHub daily series</a> built from NESO Historic GB Generation Mix\.',
              'Source: <a href="https://www.neso.energy/data-portal/historic-generation-mix" style="color:var(--accent)">NESO Historic GB Generation Mix</a>.', page)
with open("index.html", "w", encoding="utf-8") as f:
    f.write(page)
print("Updated to", last)
