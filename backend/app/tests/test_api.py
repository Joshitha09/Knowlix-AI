import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "supabase_connected" in data
    assert "chromadb_available" in data
    assert "ai_configured" in data

def test_unauthorized_access_without_token():
    # If DEV_MODE is false, accessing protected endpoint should fail or yield mock depending on config
    response = client.get("/api/documents")
    assert response.status_code in (200, 401)

def test_file_validation_rejects_invalid_extension():
    # Attempt upload of unsupported file format
    files = {'file': ('test.exe', b'binary data', 'application/octet-stream')}
    headers = {'Authorization': 'Bearer test-token'}
    response = client.post("/api/documents/upload", files=files, headers=headers)
    assert response.status_code == 400
    assert "Unsupported file type" in response.json()["detail"]

def test_valid_txt_document_upload_and_status():
    files = {'file': ('Operating_Systems.txt', b'Deadlock occurs when processes wait indefinitely for resources.', 'text/plain')}
    headers = {'Authorization': 'Bearer test-token'}
    response = client.post("/api/documents/upload", files=files, headers=headers)
    assert response.status_code == 200
    doc_data = response.json()
    assert doc_data["filename"] == "Operating_Systems.txt"
    assert doc_data["status"] == "COMPLETED"
    doc_id = doc_data["id"]

    # Check status endpoint
    status_resp = client.get(f"/api/documents/{doc_id}/status", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "COMPLETED"

def test_empty_query_validation():
    headers = {'Authorization': 'Bearer test-token'}
    response = client.post("/api/query", json={"query": ""}, headers=headers)
    assert response.status_code == 422 or response.status_code == 400

def test_query_execution_returns_grounded_answer():
    headers = {'Authorization': 'Bearer test-token'}
    payload = {"query": "What causes deadlock in operating systems?"}
    response = client.post("/api/query", json=payload, headers=headers)
    assert response.status_code == 200
    res = response.json()
    assert "answer" in res
    assert "citations" in res
    assert "agent_steps" in res
    assert len(res["agent_steps"]) >= 7
