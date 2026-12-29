# Azure OpenAI inference from `.env`

The Azure resource exposes the OpenAI-compatible **v1** endpoint (`.../openai/v1/`),
so the plain `openai` client works — no `AzureOpenAI` class, no `api_version`.

## 1. `.env` keys (already in the repo-root `.env`)

```dotenv
AZURE_BASE_URL=https://<resource>.openai.azure.com/openai/v1/
AZURE_API_KEY=<key>
AZURE_MODEL=gpt-5-mini                      # deployment name, not a model id
AZURE_EMBEDDING_MODEL=text-embedding-3-small
```

## 2. Script

`openai` and `python-dotenv` are already in `.venv`.

```python
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # reads .env from the current directory

client = OpenAI(
    base_url=os.environ["AZURE_BASE_URL"],
    api_key=os.environ["AZURE_API_KEY"],
)

# Chat
resp = client.chat.completions.create(
    model=os.environ["AZURE_MODEL"],
    messages=[{"role": "user", "content": "Say hello in one word."}],
)
print(resp.choices[0].message.content)

# Embeddings
emb = client.embeddings.create(
    model=os.environ["AZURE_EMBEDDING_MODEL"],
    input="hello world",
)
print(len(emb.data[0].embedding))
```

Run from the repo root:

```powershell
.\.venv\Scripts\python.exe azure_test.py
```

## Inside the app

Don't read env vars directly; use settings (`app/config.py`), which loads the same keys:

```python
from app.config import get_settings
s = get_settings()
client = OpenAI(base_url=s.azure_base_url, api_key=s.azure_api_key.get_secret_value())
```

## Notes

- `gpt-5-mini` is a reasoning model: it rejects `temperature`, and wants
  `max_completion_tokens`, not `max_tokens`.
- `PermissionError` / 500 on this machine → `SSLKEYLOGFILE` (Avast) is set; unset it.
- `RecursionError` in `ssl.py` → `pip-system-certs` is installed in the venv; uninstall it.
