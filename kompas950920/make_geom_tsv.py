import base64, gzip, json, pathlib

root = pathlib.Path("/workspace")
src = root / "kompas950920" / "geometry.json.gz.b64"
raw = gzip.decompress(base64.b64decode(src.read_text(encoding="utf-8").strip()))
g = json.loads(raw.decode("utf-8"))

out = pathlib.Path("/tmp/950920_geom.tsv")
with out.open("w", encoding="ascii", newline="\n") as f:
    for x1,y1,x2,y2,sty in g["lines"]:
        f.write(f"L\t{x1:.12g}\t{y1:.12g}\t{x2:.12g}\t{y2:.12g}\t{sty}\n")
    for x,y,r in g["circles"]:
        f.write(f"C\t{x:.12g}\t{y:.12g}\t{r:.12g}\n")
    for x,y,r in g["fills"]:
        f.write(f"F\t{x:.12g}\t{y:.12g}\t{r:.12g}\n")
    for x,y,s,h,a,ang in g["texts"]:
        f.write(f"T\t{x:.12g}\t{y:.12g}\t{h:.12g}\t{int(a)}\t{ang:.12g}\t{s.encode('utf-8').hex()}\n")

print({k: len(v) for k,v in g.items()})
print(out, out.stat().st_size)
