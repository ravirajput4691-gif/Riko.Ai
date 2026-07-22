# Ollama model configuration (Riko)

## 1) Check what model Riko is configured to use
Riko reads `OLLAMA_MODEL` from environment variables (with a default).

Current default is in:
- `backend/Ollama/config/settings.py`

## 2) List models installed in Ollama
Run:

```bat
ollama list
```

## 3) Pull the model you want (example)
If you want Llama 3, run:

```bat
ollama pull llama3
```

## 4) Configure Riko to use a specific exact model tag
Set `OLLAMA_MODEL` to an installed exact name from `ollama list`, e.g.:
- `llama3:latest`
- `llama3.2:latest`
- `mistral:latest`

In Windows cmd:

```bat
set OLLAMA_MODEL=llama3:latest
python main.py
```

