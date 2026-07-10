"""
The heart of the project.

Pipeline:
  1. RETRIEVE  - pull top-k chunks from the PDF vector store for the question.
  2. GRADE     - ask the LLM to judge, with a numeric confidence score,
                 whether those chunks actually contain enough information
                 to answer the question (this is the "self-correction" step,
                 modeled loosely on the Self-RAG / Corrective-RAG pattern).
  3. FALLBACK  - if confidence is below the threshold, perform a live web
                 search and bring those results in as extra context.
  4. SYNTHESIZE- generate the final answer, explicitly citing PDF page
                 numbers and/or web URLs depending on where each fact came from.

Every step's reasoning is returned to the caller so the UI can show *why*
the agent decided to go to the web or not (this is what makes the demo
compelling: you can literally watch the agent decide it doesn't know
something).
"""
import json
import re
from typing import List, Dict, Tuple

from backend.config import settings
from backend.rag.llm import get_chat_model
from backend.rag.ingest import get_vectorstore
from backend.rag.web_search import web_search
from backend.models.schemas import SourceCitation


GRADER_PROMPT = """You are a strict grader deciding whether the CONTEXT below \
contains enough information to fully and accurately answer the QUESTION.

QUESTION: {question}

CONTEXT:
{context}

Respond with ONLY a JSON object (no markdown fences, no extra text) in exactly \
this shape:
{{"score": <float between 0.0 and 1.0>, "reasoning": "<one or two sentence explanation>"}}

score = 1.0 means the context fully answers the question.
score = 0.0 means the context is completely irrelevant or missing the answer.
Be strict: partial or vague coverage should score below 0.5.
"""

SYNTHESIS_PROMPT_PDF_ONLY = """You are a helpful assistant answering questions using \
ONLY the provided PDF context. Cite the page number for every claim you make, \
like this: (Source: {filename}, p. X).

QUESTION: {question}

PDF CONTEXT:
{pdf_context}

Write a clear, well-cited answer. If the context truly does not support a claim, \
say so rather than guessing.
"""

SYNTHESIS_PROMPT_WITH_WEB = """You are a helpful assistant. The internal PDF knowledge \
base did NOT fully answer the question, so you were also given live web search \
results. Combine both sources into one coherent answer.

Rules:
- Cite PDF facts like: (Source: {{filename}}, p. X)
- Cite web facts like: (Source: <page title>, <url>)
- Be explicit when a fact comes from the web vs. the PDF.
- If the PDF was partially relevant, use what's useful from it plus the web results.

QUESTION: {question}

PDF CONTEXT (may be partial or insufficient):
{pdf_context}

WEB SEARCH RESULTS:
{web_context}

Write the final, well-cited answer now.
"""


def _format_pdf_context(docs) -> str:
    parts = []
    for d in docs:
        fname = d.metadata.get("filename", "unknown.pdf")
        page = d.metadata.get("page", "?")
        parts.append(f"[{fname} | page {page}]\n{d.page_content}")
    return "\n\n---\n\n".join(parts) if parts else "(no relevant chunks found)"


def _format_web_context(results: List[Dict]) -> str:
    parts = []
    for r in results:
        parts.append(f"[{r['title']} | {r['url']}]\n{r['content']}")
    return "\n\n---\n\n".join(parts) if parts else "(no web results)"


def _parse_grade(raw: str) -> Tuple[float, str]:
    """Robustly extract {score, reasoning} JSON even if the LLM adds stray text."""
    try:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        payload = json.loads(match.group(0) if match else raw)
        return float(payload.get("score", 0.0)), str(payload.get("reasoning", ""))
    except Exception:
        # Fail safe: if we can't parse the grade, assume low confidence so
        # the agent prefers to fall back to the web rather than hallucinate.
        return 0.0, "Could not parse grader output; defaulting to low confidence."


def retrieve(question: str, k: int = None):
    store = get_vectorstore()
    k = k or settings.RETRIEVAL_K
    return store.similarity_search(question, k=k)


def grade_context(question: str, docs) -> Tuple[float, str]:
    llm = get_chat_model()
    context = _format_pdf_context(docs)
    prompt = GRADER_PROMPT.format(question=question, context=context)
    response = llm.invoke(prompt)
    return _parse_grade(response.content)


def answer_question(question: str, k: int = None, threshold: float = None) -> Dict:
    """
    Full self-correcting pipeline. Returns a dict matching AskResponse.
    `k` and `threshold` optionally override the .env defaults per-request
    (used by the Streamlit sidebar sliders).
    """
    llm = get_chat_model()
    threshold = threshold if threshold is not None else settings.RELEVANCE_THRESHOLD

    # 1. Retrieve
    docs = retrieve(question, k=k)
    pdf_context = _format_pdf_context(docs)

    # 2. Grade (self-correction checkpoint)
    score, reasoning = grade_context(question, docs)
    used_web_fallback = score < threshold

    sources: List[SourceCitation] = []
    for d in docs:
        sources.append(SourceCitation(
            type="pdf",
            label=f"{d.metadata.get('filename', 'unknown.pdf')} - page {d.metadata.get('page', '?')}",
            reference=str(d.metadata.get("page", "?")),
            snippet=d.page_content[:220].strip() + "...",
        ))

    # 3. Fallback if needed
    if used_web_fallback:
        web_results = web_search(question)
        web_context = _format_web_context(web_results)

        for r in web_results:
            sources.append(SourceCitation(
                type="web",
                label=r["title"],
                reference=r["url"],
                snippet=r["content"][:220].strip() + "...",
            ))

        prompt = SYNTHESIS_PROMPT_WITH_WEB.format(
            question=question,
            pdf_context=pdf_context,
            web_context=web_context,
        )
    else:
        # filename is only well-defined if there's at least one doc
        filename = docs[0].metadata.get("filename", "the document") if docs else "the document"
        prompt = SYNTHESIS_PROMPT_PDF_ONLY.format(
            question=question,
            filename=filename,
            pdf_context=pdf_context,
        )

    # 4. Synthesize final answer
    final = llm.invoke(prompt)

    return {
        "answer": final.content,
        "used_web_fallback": used_web_fallback,
        "grading_reasoning": reasoning,
        "relevance_score": score,
        "sources": sources,
    }
