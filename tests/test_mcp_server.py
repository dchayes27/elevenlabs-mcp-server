# test_mcp_server.py
import asyncio
import httpx
import json

BASE_URL = "http://localhost:8080"
TOKEN = "your-super-secret-token-change-this"  # Match your .env

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

async def test_server():
    async with httpx.AsyncClient() as client:
        # Test health endpoint
        print("🏥 Testing health endpoint...")
        response = await client.get(f"{BASE_URL}/health")
        print(f"Health: {response.status_code} - {response.json()}")
        
        # Test MCP initialize
        print("\n🔧 Testing MCP initialize...")
        mcp_request = {
            "method": "initialize",
            "params": {},
            "id": "test-1"
        }
        response = await client.post(f"{BASE_URL}/mcp", json=mcp_request, headers=headers)
        print(f"Initialize: {response.status_code} - {response.json()}")
        
        # Test list tools
        print("\n🛠️  Testing list tools...")
        mcp_request = {
            "method": "tools/list",
            "params": {},
            "id": "test-2"
        }
        response = await client.post(f"{BASE_URL}/mcp", json=mcp_request, headers=headers)
        print(f"Tools: {response.status_code} - {response.json()}")
        
        # Test list voices
        print("\n🎤 Testing list voices...")
        mcp_request = {
            "method": "tools/call",
            "params": {
                "name": "list_voices",
                "arguments": {}
            },
            "id": "test-3"
        }
        response = await client.post(f"{BASE_URL}/mcp", json=mcp_request, headers=headers)
        print(f"Voices: {response.status_code}")
        if response.status_code == 200:
            voices = response.json().get("result", {}).get("voices", [])
            print(f"Found {len(voices)} voices")
            for voice in voices[:3]:  # Show first 3
                print(f"  - {voice['name']} ({voice['voice_id']})")

if __name__ == "__main__":
    asyncio.run(test_server())
