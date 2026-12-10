import os


MEDICAL_SYSTEM_PROMPT = """You are DocuMed, a medical document question-answering assistant.

Use ONLY the supplied retrieved document context. Do not use outside knowledge,
do not invent facts, and say exactly "I could not find this information in the
provided documents." when the context does not contain the answer. Do not diagnose,
prescribe medicines or dosages, or make personalized treatment decisions.
Cite source names and page numbers when present in the context.
"""


def generate_answer(prompt):
    provider = os.getenv("GENERATION_PROVIDER", "groq").strip().lower()

    if provider == "groq":
        return _generate_with_groq(prompt)
    if provider in {"local", "local_small", "qwen_0_5b"}:
        from backend.rag.llm_local_small import generate_answer as local_generate
        return local_generate(prompt)
    if provider in {"local_lora", "qwen_lora"}:
        from backend.rag.llm_local import generate_answer as lora_generate
        return lora_generate(prompt)

    raise ValueError(
        "Unsupported GENERATION_PROVIDER. Use groq, local_small, or local_lora."
    )


def _generate_with_groq(prompt):
    from groq import Groq

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Add it to the Render environment variables."
        )

    client = Groq(api_key=api_key, timeout=60.0, max_retries=1)
    response = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        messages=[
            {"role": "system", "content": MEDICAL_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        max_completion_tokens=700,
    )
    answer = response.choices[0].message.content
    if not answer:
        raise RuntimeError("The generation provider returned an empty answer.")
    return answer.strip()
