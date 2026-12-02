import ollama


# ============================================================
# Ollama Configuration
# ============================================================

MODEL_NAME = "llama3.1:8b"


# ============================================================
# Send Chat Request to Ollama
# ============================================================

def chat(messages, tools=None):

    print("Sending request to Ollama...")

    request = {
        "model": MODEL_NAME,
        "messages": messages
    }

    if tools:
        request["tools"] = tools

    response = ollama.chat(**request)

    return response