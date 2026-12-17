# LLM setup

Everything in this repo talks to an **OpenAI-compatible** endpoint, configured in the repo-root `.env`
(copy `.env.example`). Local models are recommended for learning: free, private, and you can watch them think.

## Option A: Ollama (recommended, matches the book)

1. Install from https://ollama.com/download (Windows installer), or `winget install Ollama.Ollama`.
2. Pull the models used in this course:

```powershell
ollama pull gemma4:e4b
```

```powershell
ollama pull gemma3:4b
```

```powershell
ollama pull nomic-embed-text
```

3. Ollama serves `http://localhost:11434/v1` automatically. Test it:

```powershell
curl.exe http://localhost:11434/v1/models
```

| Model | Used for | Why |
|---|---|---|
| `gemma4:e4b` | `LLM_MODEL` | native tool calling + reasoning + vision, runs on a laptop |
| `gemma3:4b` | `LLM_MODEL_TEXT_ONLY` | **no** native tool calling: perfect for seeing raw prompt-based tools / ReAct (M06, M09) |
| `nomic-embed-text` | `EMBED_MODEL` | small, good embedding model for RAG (M05) |

> Low on RAM/VRAM? Try smaller variants. Have a big GPU? Try larger ones. Any chat model works for M00–M05.

## Option B: LM Studio / llama.cpp

- **LM Studio:** download a model in the UI, start the local server → `LLM_BASE_URL=http://127.0.0.1:1234/v1`.
- **llama.cpp:** `llama-server -m model.gguf --jinja` → `LLM_BASE_URL=http://127.0.0.1:8080/v1`.

## Option C: Cloud (OpenRouter, Gemini, …)

Set `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` in `.env` (examples in `.env.example`).
⚠️ Cloud models cost money per token, and agents use **many** tokens. Set spending limits.

## Verify

In `stage1_foundations/00_setup_first_llm_call.ipynb`, the first live cell should print a JSON response.
If live cells say *"Skipped live run"*, your server isn't reachable at `LLM_BASE_URL`.
