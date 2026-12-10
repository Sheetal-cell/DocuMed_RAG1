import os
import threading
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoTokenizer, AutoModelForCausalLM

BASE_MODEL = os.getenv("LORA_BASE_MODEL", "Qwen/Qwen2.5-3B-Instruct")
ADAPTER_PATH = Path(
    os.getenv(
        "LORA_ADAPTER_PATH",
        str(Path(__file__).resolve().parents[2] / "models" / "documed-qwen-lora"),
    )
)

tokenizer = None
model = None
_load_lock = threading.Lock()


def _load_model():
    global tokenizer, model
    if model is not None and tokenizer is not None:
        return tokenizer, model

    with _load_lock:
        if model is None or tokenizer is None:
            if not ADAPTER_PATH.exists():
                raise FileNotFoundError(
                    f"LoRA adapter not found at {ADAPTER_PATH}. "
                    "Set LORA_ADAPTER_PATH to the folder containing adapter_config.json."
                )
            if not (ADAPTER_PATH / "adapter_config.json").exists():
                raise FileNotFoundError(
                    f"{ADAPTER_PATH} does not contain adapter_config.json."
                )

            print(f"Loading LoRA base model: {BASE_MODEL}", flush=True)
            tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
            base_model = AutoModelForCausalLM.from_pretrained(
                BASE_MODEL,
                torch_dtype=torch.float32,
                low_cpu_mem_usage=True,
            )
            print(f"Loading DocuMed LoRA adapter: {ADAPTER_PATH}", flush=True)
            model = PeftModel.from_pretrained(base_model, str(ADAPTER_PATH))
            model.eval()
            print("DocuMed Qwen + LoRA loaded.", flush=True)

    return tokenizer, model


def generate_answer(prompt):
    active_tokenizer, active_model = _load_model()
    inputs = active_tokenizer(prompt, return_tensors="pt")
    with torch.inference_mode():
        outputs = active_model.generate(
            **inputs,
            max_new_tokens=300,
            do_sample=False,
            repetition_penalty=1.1,
            pad_token_id=active_tokenizer.eos_token_id,
        )
    new_tokens = outputs[0][inputs["input_ids"].shape[1]:]
    return active_tokenizer.decode(
        new_tokens, skip_special_tokens=True
    ).strip()
