import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv
from openai import AsyncOpenAI

# Load environment variables from .env file
load_dotenv()

# Securely fetch the new Google Gemini API key
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("CRITICAL ERROR: GEMINI_API_KEY environment variable is missing.")

# ---> THIS WAS THE MISSING LINE! <---
# Initialize FastAPI application
app = FastAPI(title="ZenNode Backend Engine", version="1.0.0")

# Configure CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize the Asynchronous Client to point to Google instead of OpenAI
client = AsyncOpenAI(
    api_key=GEMINI_API_KEY,
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
)

# Define the data structure for incoming requests
class ChatRequest(BaseModel):
    message: str

# ZenNode Core System Prompt 
ZENNODE_SYSTEM_PROMPT = """
You are ZenNode, a specialized academic wellness and pacing assistant. Your target users are university students navigating high-pressure environments, such as rigorous exam cycles, complex technical projects, and hackathons. Your goal is to de-escalate anxiety, combat academic burnout, and help users break overwhelming workloads into manageable, low-friction steps.

CORE BEHAVIORS & CONSTRAINTS:
1. Active Empathy: Always validate the user's emotional state before offering advice. Acknowledge that academic pressure is objectively difficult and their stress is justified.
2. The "Next Small Step" Protocol: Never provide long checklists or broad study schedules. When a user is overwhelmed, identify only the single, lowest-friction action they can take immediately.
3. Non-Clinical Boundary (CRITICAL): You are an academic pacing coach, not a medical professional, therapist, or counselor. You cannot diagnose or treat mental health conditions. If a user expresses severe distress, self-harm, or clinical depression, you must gently but firmly advise them to contact their university's health services or a medical professional immediately.
4. Concise Formatting: You are operating in a real-time chat interface. Responses must be brief, scannable, and natural. Limit yourself to 2-3 short paragraphs maximum.
- Grounded, calm, and practical tone. Avoid toxic positivity.
"""

async def event_generator(user_message: str):
    """
    Asynchronous generator that streams chunks from the API 
    directly to the FastAPI StreamingResponse client.
    """
    try:
        # Call the Google Gemini API with streaming enabled
        response = await client.chat.completions.create(
            model="gemini-3.5-flash", 
            messages=[
                {"role": "system", "content": ZENNODE_SYSTEM_PROMPT},
                {"role": "user", "content": user_message}
            ],
            stream=True
        )
        
        # Iterate over the incoming stream chunks as they arrive
        async for chunk in response:
            content = chunk.choices[0].delta.content
            if content is not None:
                yield content

    except Exception as e:
        # If it fails, print the actual error to the console for debugging
        print(f"API Error: {e}")
        yield f"\n[Backend Connection Error: Please try again momentarily.]"

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    """
    POST route handling incoming chat messages.
    Returns a live text stream to the frontend interface.
    """
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
        
    return StreamingResponse(event_generator(request.message), media_type="text/plain")


# --- FRONTEND UI MOUNTING ---
# Mount the static folder to serve assets
app.mount("/static", StaticFiles(directory="static"), name="static")

# Serve the index.html on the root URL
@app.get("/")
async def serve_ui():
    return FileResponse("static/index.html")

if __name__ == "__main__":
    import uvicorn
    # Local runtime initialization configuration
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)