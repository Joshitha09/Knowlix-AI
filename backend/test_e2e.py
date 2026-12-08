import httpx, json, sys

BASE    = "http://localhost:8000/api"
HEADERS = {"Authorization": "Bearer test-token"}

# ── 1. List documents ─────────────────────────────────────────────────────────
print("=" * 60)
print("1. DOCUMENTS IN DB")
r = httpx.get(f"{BASE}/documents", headers=HEADERS, timeout=10)
docs = r.json()
print(f"   Count: {len(docs)}")
for d in docs:
    fname  = d.get("filename", "?")
    status = d.get("status", "?")
    chunks = d.get("chunk_count", 0)
    print(f"   - {fname}  status={status}  chunks={chunks}")

if not docs:
    print("   (in-memory store is empty after restart — checking ChromaDB directly)")
    # Skip to query test — ChromaDB still has the indexed data

# ── 2. Test exact-match roll number query ─────────────────────────────────────
print()
print("=" * 60)
print("2. QUERY: give all details of roll number 23WH1A1231")

payload = {"query": "give all details of roll number 23WH1A1231"}
r = httpx.post(f"{BASE}/query", headers=HEADERS, json=payload, timeout=60)

if r.status_code != 200:
    print(f"   ERROR {r.status_code}: {r.text[:300]}")
    sys.exit(1)

data = r.json()
print("\n   --- AGENT STEPS ---")
for step in data.get("agent_steps", []):
    print(f"   {step}".encode('ascii', 'replace').decode('ascii'))

print("\n   --- ANSWER ---")
print(data.get("answer", "(no answer)"))

print("\n   --- CITATIONS ---")
for c in data.get("citations", []):
    print(f"   • {c.get('document_name')} page {c.get('page_number')}: {c.get('snippet','')[:80]}")

# ── 3. Test a roll number that should have multiple records ────────────────────
print()
print("=" * 60)
print("3. QUERY: show all certifications of 23WH1A1244")
payload2 = {"query": "show all certifications of 23WH1A1244"}
r2 = httpx.post(f"{BASE}/query", headers=HEADERS, json=payload2, timeout=60)
data2 = r2.json()
print("\n   --- ANSWER ---")
print(data2.get("answer", "(no answer)")[:500])
print(f"\n   Citations: {len(data2.get('citations', []))}")
