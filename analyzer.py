import os
import re
import json
import time
import math
from collections import Counter
import numpy as np
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

api_key = st.secrets.get("GEMINI_API_KEY") if "GEMINI_API_KEY" in st.secrets else os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

MODELS_TO_TRY = ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-3.5-flash"]


def call_gemini_with_retry(prompt: str, json_mode: bool = False, temperature: float = 0.2) -> str:
    """Calls Gemini with automatic retries and model fallback if a 503 spike occurs."""
    config_args = {"temperature": temperature}
    if json_mode:
        config_args["response_mime_type"] = "application/json"

    last_error = None
    for model_name in MODELS_TO_TRY:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(**config_args),
                )
                return response.text
            except Exception as e:
                last_error = e
                if "503" in str(e) or "429" in str(e):
                    time.sleep(2)
                    continue
                break
    raise last_error


def _pure_python_tfidf(texts: list[str]) -> np.ndarray:
    """Zero-dependency TF-IDF fallback using pure Python + NumPy."""
    tokenized = [re.findall(r"\b[a-zA-Z]{2,}\b", t.lower()) for t in texts]
    vocab = sorted({word for doc in tokenized for word in doc})
    word_to_idx = {w: i for i, w in enumerate(vocab)}
    n_docs = len(texts)

    df = Counter()
    for doc in tokenized:
        for w in set(doc):
            df[w] += 1

    matrix = np.zeros((n_docs, len(vocab)), dtype=float)
    for row, doc in enumerate(tokenized):
        counts = Counter(doc)
        for w, cnt in counts.items():
            idf = math.log((1 + n_docs) / (1 + df[w])) + 1
            matrix[row, word_to_idx[w]] = cnt * idf
    return matrix


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Computes cosine similarity between two 2D NumPy arrays."""
    a_norm = a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-10)
    b_norm = b / np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-10)
    return np.dot(a_norm, b_norm.T)


def get_embeddings(texts: list[str]) -> np.ndarray:
    """Generates semantic embeddings via Gemini API (with pure-Python TF-IDF fallback)."""
    try:
        response = client.models.embed_content(
            model="text-embedding-004",
            contents=texts,
        )
        return np.array([e.values for e in response.embeddings])
    except Exception:
        return _pure_python_tfidf(texts)


def extract_structured_syllabus(raw_text: str) -> dict:
    """Extracts subjects, units, and key topics as clean JSON."""
    prompt = f"""
    Analyze the following university syllabus text and extract all academic subjects and their units/modules.
    Ignore general exam rules, grading tables, or index pages.
    Focus on actual courses/subjects and their syllabus units and topics.

    Return a valid JSON object matching this exact schema:
    {{
      "subjects": [
        {{
          "subject_name": "Full Subject Name (with code if available)",
          "semester": "Semester if mentioned, else 'General'",
          "units": [
            {{
              "unit_title": "Unit I: Title",
              "topics": ["Topic 1", "Topic 2", "Topic 3"]
            }}
          ]
        }}
      ]
    }}

    Syllabus Text:
    {raw_text[:200000]}
    """
    text_response = call_gemini_with_retry(prompt, json_mode=True, temperature=0.2)
    data = json.loads(text_response)

    if isinstance(data, list):
        return {"subjects": data}
    return data


def generate_study_cheat_sheet(subject_name: str, semester: str, units: list[dict]) -> str:
    """Generates a structured exam study roadmap and quick-revision cheat sheet."""
    syllabus_summary = "\n".join(
        [f"- {u.get('unit_title')}: {', '.join(u.get('topics', []))}" for u in units]
    )
    prompt = f"""
    Create a clean, exam-focused Study Plan & Quick-Revision Cheat Sheet in Markdown for:
    Subject: {subject_name} ({semester})
    
    Units & Topics:
    {syllabus_summary}

    Include:
    1. **Subject Overview & Difficulty Rating** (Easy/Moderate/Challenging with a 1-line reason)
    2. **Recommended Study Order** (Which unit/topic to start from first and why)
    3. **Unit-by-Unit Key Concepts & Must-Know Formulas/Definitions** (concise bullet points)
    4. **7-Day Quick Revision Checklist**
    """
    return call_gemini_with_retry(prompt, json_mode=False, temperature=0.3)


def generate_unit_quiz(
    subject_name: str,
    unit_title: str,
    topics: list[str],
    difficulty: str = "Medium",
    num_questions: int = 5,
) -> list[dict]:
    """Generates syllabus-grounded MCQs with explanations using Structured JSON output."""
    prompt = f"""
    Create {num_questions} {difficulty}-difficulty multiple-choice questions (MCQs) for:
    Subject: {subject_name}
    Unit: {unit_title}
    Topics: {', '.join(topics)}

    Return a valid JSON array where each item has:
    - "question": string
    - "options": array of 4 strings (e.g., ["A) ...", "B) ...", "C) ...", "D) ..."])
    - "correct_option": string (exact match to one of the options)
    - "explanation": concise 2-sentence explanation of why it is correct
    """
    text_response = call_gemini_with_retry(prompt, json_mode=True, temperature=0.4)
    data = json.loads(text_response)
    if isinstance(data, dict) and "questions" in data:
        return data["questions"]
    return data


def analyze_pyq_weightage(units: list[dict], pyq_questions: list[str]) -> list[dict]:
    """Matches PYQ questions to syllabus units using semantic embeddings & cosine similarity."""
    if not units or not pyq_questions:
        return []

    unit_texts = [f"{u['unit_title']}: {', '.join(u['topics'])}" for u in units]
    all_embeddings = get_embeddings(unit_texts + pyq_questions)
    unit_embeddings = all_embeddings[: len(units)]
    question_embeddings = all_embeddings[len(units) :]

    sim_matrix = _cosine_similarity(question_embeddings, unit_embeddings)
    counts = [0] * len(units)
    matched_examples = [[] for _ in units]

    for q_idx, sims in enumerate(sim_matrix):
        best_unit_idx = int(np.argmax(sims))
        if sims[best_unit_idx] > 0.25:
            counts[best_unit_idx] += 1
            if len(matched_examples[best_unit_idx]) < 3:
                matched_examples[best_unit_idx].append(pyq_questions[q_idx])

    results = []
    for idx, unit in enumerate(units):
        results.append(
            {
                "unit_title": unit["unit_title"],
                "question_count": counts[idx],
                "sample_questions": matched_examples[idx],
            }
        )
    return results


def ask_study_assistant(question: str, subject_name: str, context_chunks: list[str]) -> str:
    """Answers student doubts grounded in the currently selected subject's syllabus/PYQs."""
    if not context_chunks:
        return "Please upload a syllabus or select a subject with units first."

    all_embeddings = get_embeddings([question] + context_chunks)
    query_embedding = all_embeddings[0:1]
    chunk_embeddings = all_embeddings[1:]
    sims = _cosine_similarity(query_embedding, chunk_embeddings)[0]

    top_indices = np.argsort(sims)[::-1][:5]
    retrieved_context = "\n\n".join(
        [f"[Unit Excerpt {i+1}]: {context_chunks[idx]}" for i, idx in enumerate(top_indices)]
    )

    prompt = f"""
    You are an engineering exam mentor helping a student study **{subject_name}**.
    Use the provided syllabus units/excerpts for **{subject_name}** below to answer the student's question.
    - If they ask about difficulty, study order, or where to start, give practical advice based on the units listed below.
    - If they ask a technical concept, explain it clearly using everyday analogies and cite which Unit Excerpt you used.

    Selected Subject Syllabus Context:
    {retrieved_context}

    Student Question: {question}
    """
    return call_gemini_with_retry(prompt, json_mode=False, temperature=0.3)
