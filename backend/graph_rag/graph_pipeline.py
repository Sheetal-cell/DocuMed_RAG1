from backend.graph_rag.graph_retriever import retrieve_graph_context
from backend.rag.generation import generate_answer


def create_graph_prompt(question):
    context = retrieve_graph_context(question)
    if not context:
        return None, []

    graph_context = "\n".join(context)
    prompt = f"""You are DocuMed, a medical document question-answering assistant.
Use ONLY the knowledge graph facts below. Do not add outside medical knowledge.
If the graph does not contain enough information, say that it is not available
in the knowledge graph. Do not diagnose or prescribe.

Knowledge graph facts:
{graph_context}

Question:
{question}

Answer clearly and concisely.
"""
    return prompt, context


def graph_answer(question):
    prompt, context = create_graph_prompt(question)
    if prompt is None:
        return {
            "answer": "No relevant information found in the knowledge graph.",
            "graph_context": [],
        }

    return {
        "answer": generate_answer(prompt),
        "graph_context": context,
    }
