"""Download Role 5's Chroma folder from the team Drive into chroma_from_drive/ (NOT the app's chroma_db/),
then print what is inside: collections, chunk counts, files and metadata.
Run from the project root:   python scripts/get_drive_chroma.py"""
import collections, pathlib

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEST = ROOT / "chroma_from_drive"
SEG = "669bc1bf-069e-4598-b45f-0f4a36df65e8"
FILES = {
    "chroma.sqlite3": "1r6VvhjL_jzaq9zI82uIeQtOtJj2vAEU1",
    f"{SEG}/data_level0.bin": "1JDhuzA2ztnjaIgs9k-LZfiQJvic4pmES",
    f"{SEG}/header.bin": "1hv4BmzC1AQlrwtpnGoEeiCAuz1hf3qmF",
    f"{SEG}/index_metadata.pickle": "1v1TPuCUk928Ysr5XuX9NMYKl0bTbygsR",
    f"{SEG}/length.bin": "1VpoA5F_YHjRRHYfuaL6B6GR8d7V-sRLj",
    f"{SEG}/link_lists.bin": "1K2x26KbhjLfDBuxh8u1jkoH2wdhFzIy2",
}

for rel, fid in FILES.items():
    path = DEST / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if not (path.is_file() and path.stat().st_size > 0):
        r = requests.get("https://drive.usercontent.google.com/download",
                         params={"id": fid, "export": "download", "confirm": "t"}, timeout=600)
        r.raise_for_status()
        if r.headers.get("content-type", "").startswith("text/html"):
            raise SystemExit(f"Drive returned a web page for {rel}")
        path.write_bytes(r.content)
    print(f"have  {rel}  ({path.stat().st_size // 1024} KB)", flush=True)

import chromadb  # noqa: E402

client = chromadb.PersistentClient(path=str(DEST))
for col in client.list_collections():
    c = client.get_collection(col.name if hasattr(col, "name") else col)
    n = c.count()
    got = c.get(include=["metadatas", "embeddings"], limit=n)
    metas = got["metadatas"] or []
    dims = len(got["embeddings"][0]) if got.get("embeddings") is not None and len(got["embeddings"]) else "?"
    keys = collections.Counter(k for m in metas for k in (m or {}))
    sources = collections.Counter((m or {}).get("source") or (m or {}).get("file_name") for m in metas)
    courses = collections.Counter(str((m or {}).get("course_id")) for m in metas)
    print(f"\ncollection {c.name}: {n} chunks, embedding size {dims}")
    print("  metadata keys:", dict(keys))
    print("  course_id values:", dict(courses))
    print("  files:")
    for s, k in sources.most_common():
        print(f"    {k:5d}  {s}")
    if metas:
        print("  sample metadata:", metas[0])
