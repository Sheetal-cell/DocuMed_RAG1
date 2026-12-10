import threading
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

MODEL_NAME = "Qwen/Qwen2.5-0.5B-Instruct"
tokenizer = None
model = None
_load_lock = threading.Lock()

SYSTEM_PROMPT = """You are DocuMed, a medical information assistant.

STRICT RULES:
1. Answer ONLY from the medical context provided by the user.
2. Do not use outside knowledge.
3. Do not invent, assume, or add medical facts.
4. Answer the exact question asked.
5. Keep the answer concise and easy to understand.
6. Include the source and page when the context provides them.
7. Do not diagnose.
8. Do not prescribe medicines or dosages.
9. Do not make personalized treatment decisions.
10. If the information is not present in the context, respond exactly:
"I could not find this information in the provided documents."
"""


def _load_model():
    global tokenizer, model
    if model is not None and tokenizer is not None:
        return tokenizer, model

    with _load_lock:
        if model is None or tokenizer is None:
            print(f"Loading local DocuMed model: {MODEL_NAME}", flush=True)
            tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
            model = AutoModelForCausalLM.from_pretrained(
                MODEL_NAME,
                torch_dtype=torch.float32,
                low_cpu_mem_usage=True,
            )
            model.eval()
            print("Local Qwen 0.5B loaded.", flush=True)

    return tokenizer, model


def generate_answer(prompt):
    active_tokenizer, active_model = _load_model()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    rendered_prompt = active_tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
    )
    inputs = active_tokenizer(rendered_prompt, return_tensors="pt")
    with torch.inference_mode():
        outputs = active_model.generate(
            **inputs,
            max_new_tokens=180,
            do_sample=False,
            pad_token_id=active_tokenizer.eos_token_id,
        )

    new_tokens = outputs[0][inputs["input_ids"].shape[1]:]
    return active_tokenizer.decode(
        new_tokens, skip_special_tokens=True
    ).strip()
