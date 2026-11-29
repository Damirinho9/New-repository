import gzip, pathlib, re, sys

name = sys.argv[1]
p = pathlib.Path("out") / f"{name}.warc.gz"
raw = gzip.decompress(p.read_bytes())

def split_once(data, seps):
    for sep in seps:
        i = data.find(sep)
        if i >= 0:
            return data[:i], data[i+len(sep):]
    raise RuntimeError("separator not found")

warc_headers, http = split_once(raw, [b"\r\n\r\n", b"\n\n"])
http_headers, body = split_once(http, [b"\r\n\r\n", b"\n\n"])

out = pathlib.Path("out")
out.joinpath(f"{name}.warc_headers.txt").write_text(warc_headers.decode("latin1", "replace"), encoding="utf-8")
out.joinpath(f"{name}.http_headers.txt").write_text(http_headers.decode("latin1", "replace"), encoding="utf-8")
out.joinpath(f"{name}.html").write_bytes(body)

text = body.decode("utf-8", "replace")
links = re.findall(r"""(?:href|src)\s*=\s*["']([^"']+)["']""", text, flags=re.I)
interesting = [
    x for x in links
    if re.search(r"kovcheg|\.zip(?:$|\?)|\.rar(?:$|\?)|\.7z(?:$|\?)|\.exe(?:$|\?)|download|sapr", x, re.I)
]
out.joinpath(f"{name}.links.txt").write_text("\n".join(links), encoding="utf-8")
out.joinpath(f"{name}.interesting_links.txt").write_text("\n".join(interesting), encoding="utf-8")

print("=== HTTP HEADERS ===")
print(http_headers.decode("latin1", "replace"))
print("=== INTERESTING LINKS ===")
for x in interesting:
    print(x)
