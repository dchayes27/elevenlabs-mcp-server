import os
import socket
import asyncio
from typing import Dict, Any, List, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Security, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
import uvicorn
from elevenlabs import ElevenLabs, Voice
import httpx


class Settings(BaseSettings):
    # Server settings
    mcp_port: int = Field(default=8080, env="MCP_PORT")
    mcp_host: str = Field(default="0.0.0.0", env="MCP_HOST")
    mcp_secret_token: str = Field(env="MCP_SECRET_TOKEN")
    
    # ElevenLabs settings
    elevenlabs_api_key: str = Field(env="ELEVENLABS_API_KEY")
    elevenlabs_voice_id: str = Field(env="ELEVENLABS_VOICE_ID")
    
    # MCP Protocol settings
    mcp_server_name: str = Field(default="dans-mcp-server", env="MCP_SERVER_NAME")
    mcp_version: str = Field(default="1.0.0", env="MCP_VERSION")
    
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    
    class Config:
        env_file = ".env"


# Pydantic models for requests/responses
class MCPRequest(BaseModel):
    method: str
    params: Dict[str, Any] = Field(default_factory=dict)
    id: Optional[str] = None


class MCPResponse(BaseModel):
    result: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None
    id: Optional[str] = None


class ElevenLabsRequest(BaseModel):
    text: str
    voice_id: Optional[str] = None
    model_id: str = "eleven_monolingual_v1"
    voice_settings: Optional[Dict[str, Any]] = None


class HealthResponse(BaseModel):
    status: str
    server_name: str
    version: str
    port: int
    elevenlabs_connected: bool


# Global settings and clients
settings = Settings()
security = HTTPBearer()


def verify_token(credentials: HTTPAuthorizationCredentials = Security(security)):
    """Verify the bearer token"""
    if credentials.credentials != settings.mcp_secret_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token"
        )
    return credentials.credentials


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    print(f"🚀 Starting {settings.mcp_server_name} v{settings.mcp_version}")
    print(f"📡 Server running on {settings.mcp_host}:{settings.mcp_port}")
    
    # Initialize ElevenLabs client
    try:
        client = ElevenLabs(api_key=settings.elevenlabs_api_key)
        app.state.elevenlabs_client = client
        print("✅ ElevenLabs client initialized")
    except Exception as e:
        print(f"⚠️  ElevenLabs initialization failed: {e}")
        app.state.elevenlabs_client = None
    
    yield
    
    print("🛑 Shutting down MCP server")


# FastAPI app
app = FastAPI(
    title=settings.mcp_server_name,
    description="Model Context Protocol server for ElevenLabs ConvAI integration",
    version=settings.mcp_version,
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Routes
@app.get("/", response_model=Dict[str, str])
async def root():
    """Root endpoint"""
    return {
        "message": f"Welcome to {settings.mcp_server_name}",
        "version": settings.mcp_version,
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    elevenlabs_connected = hasattr(app.state, 'elevenlabs_client') and app.state.elevenlabs_client is not None
    
    return HealthResponse(
        status="healthy",
        server_name=settings.mcp_server_name,
        version=settings.mcp_version,
        port=settings.mcp_port,
        elevenlabs_connected=elevenlabs_connected
    )


@app.post("/mcp", response_model=MCPResponse)
async def mcp_endpoint(
    request: MCPRequest,
    token: str = Depends(verify_token)
):
    """Main MCP protocol endpoint"""
    try:
        # Handle different MCP methods
        if request.method == "initialize":
            return MCPResponse(
                result={
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": ["text_to_speech", "list_voices", "get_voice_info"],
                        "resources": ["voice_library"],
                        "prompts": ["voice_selection_prompt"]
                    },
                    "serverInfo": {
                        "name": settings.mcp_server_name,
                        "version": settings.mcp_version
                    }
                },
                id=request.id
            )
        
        elif request.method == "tools/list":
            return MCPResponse(
                result={
                    "tools": [
                        {
                            "name": "text_to_speech",
                            "description": "Convert text to speech using ElevenLabs",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "text": {"type": "string", "description": "Text to convert to speech"},
                                    "voice_id": {"type": "string", "description": "Voice ID (optional)"},
                                    "model_id": {"type": "string", "description": "Model ID (optional)"}
                                },
                                "required": ["text"]
                            }
                        },
                        {
                            "name": "list_voices",
                            "description": "List available ElevenLabs voices",
                            "inputSchema": {"type": "object", "properties": {}}
                        }
                    ]
                },
                id=request.id
            )
        
        elif request.method == "tools/call":
            tool_name = request.params.get("name")
            tool_args = request.params.get("arguments", {})
            
            if tool_name == "text_to_speech":
                result = await handle_text_to_speech(tool_args)
            elif tool_name == "list_voices":
                result = await handle_list_voices()
            else:
                raise HTTPException(status_code=400, detail=f"Unknown tool: {tool_name}")
            
            return MCPResponse(result=result, id=request.id)
        
        else:
            raise HTTPException(status_code=400, detail=f"Unknown method: {request.method}")
    
    except Exception as e:
        return MCPResponse(
            error={"code": -1, "message": str(e)},
            id=request.id
        )


async def handle_text_to_speech(args: Dict[str, Any]) -> Dict[str, Any]:
    """Handle text-to-speech conversion"""
    if not app.state.elevenlabs_client:
        raise HTTPException(status_code=503, detail="ElevenLabs client not available")
    
    text = args.get("text")
    voice_id = args.get("voice_id", settings.elevenlabs_voice_id)
    model_id = args.get("model_id", "eleven_monolingual_v1")
    
    try:
        # Generate audio
        audio = app.state.elevenlabs_client.generate(
            text=text,
            voice=voice_id,
            model=model_id
        )
        
        # Save audio file (you might want to return base64 or URL instead)
        filename = f"audio_{hash(text)}.mp3"
        filepath = f"./data/{filename}"
        
        with open(filepath, "wb") as f:
            for chunk in audio:
                f.write(chunk)
        
        return {
            "success": True,
            "message": "Audio generated successfully",
            "filename": filename,
            "filepath": filepath,
            "text": text,
            "voice_id": voice_id
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {str(e)}")


async def handle_list_voices() -> Dict[str, Any]:
    """Handle listing available voices"""
    if not app.state.elevenlabs_client:
        raise HTTPException(status_code=503, detail="ElevenLabs client not available")
    
    try:
        voices = app.state.elevenlabs_client.voices.get_all()
        
        voice_list = []
        for voice in voices.voices:
            voice_list.append({
                "voice_id": voice.voice_id,
                "name": voice.name,
                "category": voice.category,
                "description": getattr(voice, 'description', ''),
                "preview_url": getattr(voice, 'preview_url', '')
            })
        
        return {
            "voices": voice_list,
            "count": len(voice_list)
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list voices: {str(e)}")


def find_free_port(start_port=8080):
    """Find the next available port starting from start_port"""
    for port in range(start_port, start_port + 100):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('localhost', port))
                return port
        except OSError:
            continue
    raise RuntimeError("No free ports found in range")


def get_available_port():
    """Get an available port, falling back if the preferred port is taken"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('localhost', settings.mcp_port))
            return settings.mcp_port
    except OSError:
        print(f"Port {settings.mcp_port} is taken, finding alternative...")
        free_port = find_free_port(settings.mcp_port)
        print(f"Using port {free_port} instead")
        return free_port


if __name__ == "__main__":
    available_port = get_available_port()
    print(f"🚀 Starting MCP Server on port {available_port}")
    print(f"📝 Docs available at: http://localhost:{available_port}/docs")
    print(f"🔗 ElevenLabs Server URL: http://localhost:{available_port}")
    
    uvicorn.run(
        "main:app",
        host=settings.mcp_host,
        port=available_port,
        reload=True,
        log_level=settings.log_level.lower()
    )
