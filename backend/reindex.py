"""
Re-index all existing uploaded files into ChromaDB using the fixed extractor/chunker.
Runs against the live server via the upload API so the full pipeline is exercised.
"""
import sys, os, glob, httpx

sys.path.insert(0, ".")

BASE    = "http://localhost:8000/api"
HEADERS = {"Authorization": "Bearer test-token"}

# Find every uploaded file
upload_root = "./data/uploads"
all_files = []
for root, dirs, files in os.walk(upload_root):
    for fname in files:
        path = os.path.join(root, fname)
        # Strip the document_id prefix to get original filename
        # Format: <uuid>_<original_filename>
        parts = fname.split("_", 1)
        original = parts[1] if len(parts) == 2 else fname
        all_files.append((path, original))

if not all_files:
    print("No uploaded files found in data/uploads/")
    sys.exit(0)

print(f"Found {len(all_files)} file(s) to re-index:\n")

for file_path, original_name in all_files:
    ext = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    print(f"  Uploading: {original_name} ({ext})")

    try:
        with open(file_path, "rb") as fh:
            content = fh.read()

        files_payload = {"file": (original_name, content)}
        r = httpx.post(
            f"{BASE}/documents/upload",
            headers=HEADERS,
            files=files_payload,
            timeout=120,
        )

        if r.status_code == 200:
            doc = r.json()
            print(f"    status={doc.get('status')}  chunks={doc.get('chunk_count', '?')}")
        else:
            print(f"    ERROR {r.status_code}: {r.text[:200]}")

    except Exception as e:
        print(f"    EXCEPTION: {e}")

print("\nRe-indexing complete.")
