# DocuMed deployment (Render)

## Architecture
- Retrieval and embeddings remain local: ChromaDB + all-MiniLM-L6-v2.
- Generation defaults to Groq so the free web service does not have to keep a Qwen model resident in limited RAM.
- Both local Qwen paths remain in the repository: Qwen2.5-0.5B-Instruct and the Qwen + PEFT LoRA adapter path.
- Set GENERATION_PROVIDER=local_small to use Qwen 0.5B, or local_lora to use the adapter.

## Deploy
1. Push this branch and create a Render Blueprint from the repository, or create a Python web service manually.
2. Use repository root as the service root directory (do not set it to backend).
3. Build command: pip install -r backend/requirements.txt
4. Start command: uvicorn backend.main:app --host 0.0.0.0 --port $PORT
5. Add GROQ_API_KEY as a secret environment variable in Render.
6. Set FRONTEND_URL to the exact deployed frontend origin, e.g. https://your-frontend.vercel.app (no trailing slash).
7. Keep GENERATION_PROVIDER=groq for the free Render service.
8. Deploy and test GET /health, then POST /ask with a question.

## Selecting a local Qwen model
- For Qwen 0.5B set GENERATION_PROVIDER=local_small.
- For the fine-tuned adapter set GENERATION_PROVIDER=local_lora and set LORA_BASE_MODEL to the exact base model used during LoRA training. The current code default is Qwen/Qwen2.5-3B-Instruct only because that was the base model in the previous llm_local.py. If the adapter was trained against Qwen2.5-1.5B, set LORA_BASE_MODEL=Qwen/Qwen2.5-1.5B-Instruct instead.
- The adapter folder must contain adapter_config.json and adapter weights. Upload it to persistent/private artifact storage and set LORA_ADAPTER_PATH to its mounted/downloaded folder. The Git repository ignores models/; do not commit large model weights or secrets.
- Local inference on Render free instances may exceed memory or boot/request limits. The local code is retained and lazy-loaded, but use a machine with sufficient RAM for reliable local inference. Groq is a generation fallback/provider, not a replacement for the saved Qwen model files.

## Persistence warning
Render free filesystems are ephemeral. Uploaded PDFs and changes to data/chroma may be lost on restart/redeploy. For a durable knowledge base, use a persistent disk on a paid instance or restore Chroma data from a durable backup during deploy. Do not assume a free instance preserves uploaded documents.

## API checks
- GET /health
- POST /ask with JSON {"question":"..."}
- POST /graph-ask with JSON {"question":"..."}
- GET /graph

If /ask returns no sources, verify that the Chroma collection contains the expected documents and that its data directory is present in the service working directory.
