import requests

BASE_URL = "https://embedding.ssl.qom.ac.ir"

payload = {
    "model": "BAAI/bge-m3",
    "input": ["سلام این یک تست امبدینگ است"],
    "encoding_format": "float"
}

r = requests.post(
    f"{BASE_URL}/v1/embeddings",
    headers={"Content-Type": "application/json"},
    json=payload,
    timeout=60
)

print("Status:", r.status_code)
print("Body (first 500 chars):", r.text[:500])

r.raise_for_status()
data = r.json()

vec = data["data"][0]["embedding"]
print("Embedding length:", len(vec))
print("First 10:", vec[:10])