# 🎓 AI Syllabus & PYQ Study Analyzer

An AI-powered academic study assistant that transforms raw university syllabus PDFs and Previous Year Question (PYQ) papers into structured study roadmaps, one-click revision cheat sheets, unit-wise mock quizzes, and a subject-aware RAG study mentor.

🔗 **Live App:** [ai-syllabus-pyq-analyzer.streamlit.app](https://ai-syllabus-pyq-analyzer.streamlit.app)

---

## ✨ Key Features

- **📑 Automated Syllabus Extraction:** Parses multi-subject university syllabus PDFs into structured subjects, semesters, units, and subtopics using the Google Gemini API.
- **📝 One-Click Revision Cheat Sheets:** Generates structured exam study plans and downloadable Markdown (`.md`) revision guides for any selected subject.
- **📊 PYQ Weightage Analysis:** Maps past exam questions against syllabus units using semantic similarity to highlight high-frequency exam topics.
- **🧠 Unit-Wise AI Mock Quiz Generator:** Creates customizable MCQ quizzes (Easy, Medium, Hard) grounded strictly in the selected unit's syllabus with instant grading and explanations.
- **💬 Subject-Scoped AI Study Tutor:** Interactive Q&A assistant tailored to the active subject's syllabus units and past questions.
- **🎨 Dual Theme UI:** Supports both **Dark Indigo** and **Light Mode** with full contrast styling.

---

## 🛠️ Tech Stack

- **Frontend & Deployment:** Streamlit, Streamlit Community Cloud
- **AI & NLP:** Google Gemini API (`google-genai`), Custom TF-IDF / Cosine Similarity Weightage Engine (`NumPy`)
- **PDF Processing:** PyMuPDF (`fitz`)
- **Language:** Python 3

---

## 🚀 Run Locally

1. Clone the repository:
   ```bash
   git clone [https://github.com/siddhimane5927-lab/pyq-study-analyzer.git](https://github.com/siddhimane5927-lab/pyq-study-analyzer.git)
   cd pyq-study-analyzer
