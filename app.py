import sys
# Clear any partially initialized pandas/sklearn modules blocked by Windows App Control
for mod in list(sys.modules.keys()):
    if mod.startswith(("pandas", "sklearn", "transformers")):
        sys.modules.pop(mod, None)

import os
import re
import datetime
import tempfile
import fitz  # PyMuPDF (already installed!)
import streamlit as st

from extractor import extract_text_from_pdf, extract_questions
from analyzer import (
    extract_structured_syllabus,
    generate_study_cheat_sheet,
    generate_unit_quiz,
    analyze_pyq_weightage,
    ask_study_assistant,
)

st.set_page_config(
    page_title="AI Syllabus & PYQ Study Analyzer",
    page_icon="🎓",
    layout="wide",
)

# Initialize session state
for key, default in [
    ("syllabus_data", None),
    ("raw_syllabus_text", ""),
    ("pyq_questions", []),
    ("quiz_questions", []),
    ("chat_history", []),
    ("cheat_sheets", {}),
    ("theme_mode", "Dark Indigo"),
]:
    if key not in st.session_state:
        st.session_state[key] = default

# --- SIDEBAR: THEME SWITCHER, EXAM COUNTDOWN & FILE UPLOAD ---
with st.sidebar:
    st.markdown("### 🎨 Appearance")
    theme_choice = st.radio(
        "Theme Mode",
        ["Dark Indigo", "Light Mode"],
        horizontal=True,
        label_visibility="collapsed",
    )
    st.session_state.theme_mode = theme_choice

    st.markdown("---")
    st.markdown("### ⏳ Exam Countdown")
    default_exam_date = datetime.date.today() + datetime.timedelta(days=14)
    exam_date = st.date_input(
        "Target Exam Date",
        value=default_exam_date,
        min_value=datetime.date.today(),
    )
    days_left = (exam_date - datetime.date.today()).days

    st.markdown("---")
    st.header("📂 Upload Study PDFs")
    syllabus_file = st.file_uploader(
        "Upload Syllabus PDF (Required)", type=["pdf"], key="syllabus_uploader"
    )
    pyq_files = st.file_uploader(
        "Upload Past Question Papers (Optional)",
        type=["pdf"],
        accept_multiple_files=True,
        key="pyq_uploader",
    )

    analyze_btn = st.button("🚀 Analyze Uploaded PDFs", type="primary", use_container_width=True)
    demo_btn = st.button("⚡ Load Sample Syllabus", use_container_width=True)

    st.markdown("---")
    st.caption("Built with Python, PyMuPDF, NumPy, Gemini API & Streamlit")

# --- DYNAMIC THEME CSS ---
if st.session_state.theme_mode == "Dark Indigo":
    bg_main = "#0F172A"
    bg_sidebar = "#1E293B"
    card_bg = "#1E293B"
    card_border = "#334155"
    text_primary = "#F8FAFC"
    text_muted = "#CBD5E1"
    accent = "#6366F1"
    hero_grad = "linear-gradient(135deg, #1E1B4B 0%, #312E81 50%, #1E293B 100%)"
else:
    bg_main = "#F8FAFC"
    bg_sidebar = "#FFFFFF"
    card_bg = "#FFFFFF"
    card_border = "#CBD5E1"
    text_primary = "#0F172A"
    text_muted = "#475569"
    accent = "#4F46E5"
    hero_grad = "linear-gradient(135deg, #EEF2FF 0%, #E0E7FF 50%, #F8FAFC 100%)"

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Inter', sans-serif;
    }}
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{
        background-color: {bg_main} !important;
        color: {text_primary} !important;
    }}
    .stApp h1, .stApp h2, .stApp h3, .stApp h4,
    .stApp p, .stApp li, .stApp label, .stApp span,
    [data-testid="stMarkdownContainer"] * {{
        color: {text_primary} !important;
    }}
    .stApp small, [data-testid="stCaptionContainer"] * {{
        color: {text_muted} !important;
    }}
    section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div {{
        background-color: {bg_sidebar} !important;
        border-right: 1px solid {card_border};
    }}
    section[data-testid="stSidebar"] * {{
        color: {text_primary} !important;
    }}
    [data-testid="stFileUploader"] section,
    [data-baseweb="select"] > div,
    [data-testid="stExpander"],
    [data-testid="stChatInput"] textarea,
    [data-testid="stDateInput"] input,
    [data-testid="stAlert"],
    [data-testid="stAlert"] > div,
    [data-testid="stNotification"],
    [data-testid="stNotification"] > div {{
        background-color: {card_bg} !important;
        color: {text_primary} !important;
        border-color: {card_border} !important;
    }}
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary * {{
        color: {text_primary} !important;
        background-color: {card_bg} !important;
    }}
    button[kind="primary"], button[kind="primary"] * {{
        background-color: {accent} !important;
        color: #FFFFFF !important;
        border-color: {accent} !important;
    }}
    button[kind="secondary"], button[kind="secondary"] * {{
        background-color: {card_bg} !important;
        color: {text_primary} !important;
        border-color: {card_border} !important;
    }}
    .hero-card {{
        background: {hero_grad};
        border: 1px solid {card_border};
        border-radius: 16px;
        padding: 1.6rem 2rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
    }}
    .hero-title {{
        font-size: 2.1rem;
        font-weight: 700;
        color: {text_primary} !important;
        margin-bottom: 0.35rem;
        letter-spacing: -0.02em;
    }}
    .hero-subtitle {{
        color: {text_muted} !important;
        font-size: 1.02rem;
        line-height: 1.5;
    }}
    div[data-testid="stMetric"] {{
        background-color: {card_bg};
        border: 1px solid {card_border};
        border-radius: 14px;
        padding: 1rem 1.25rem;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.08);
        transition: transform 0.2s ease, border-color 0.2s ease;
    }}
    div[data-testid="stMetric"]:hover {{
        transform: translateY(-2px);
        border-color: {accent};
    }}
    div[data-testid="stMetric"] label {{
        color: {text_muted} !important;
        font-weight: 500;
    }}
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {{
        color: {text_primary} !important;
        font-weight: 700;
    }}
    .stTabs [data-baseweb="tab-list"] {{
        gap: 8px;
    }}
    .stTabs [data-baseweb="tab"] {{
        border-radius: 10px 10px 0 0;
        padding: 10px 18px;
        font-weight: 600;
        color: {text_primary} !important;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

# --- HERO HEADER ---
st.markdown(
    """
    <div class="hero-card">
        <div class="hero-title">🎓 AI Syllabus & PYQ Study Analyzer</div>
        <div class="hero-subtitle">
            Transform raw university syllabus PDFs and past exam papers into a structured study roadmap,
            one-click revision cheat sheets, unit-wise AI mock quizzes, and a subject-aware study mentor.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


def save_uploaded_file(uploaded_file) -> str:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(uploaded_file.getvalue())
        return tmp.name


def markdown_to_pdf_bytes(title: str, md_text: str) -> bytes:
    """Convert generated cheat sheet text into a clean multi-page PDF using PyMuPDF."""
    doc = fitz.open()
    clean_text = re.sub(r"[#*`]+", "", md_text)
    clean_text = clean_text.encode("latin-1", "replace").decode("latin-1")

    lines = clean_text.splitlines()
    page = doc.new_page(width=595, height=842)  # A4 size
    y = 50
    page.insert_text((45, y), f"{title} - Revision Cheat Sheet", fontsize=15, fontname="helv")
    y += 28

    for raw_line in lines:
        wrapped = [raw_line[i : i + 88] for i in range(0, max(len(raw_line), 1), 88)]
        for w_line in wrapped:
            if y > 790:
                page = doc.new_page(width=595, height=842)
                y = 50
            page.insert_text((45, y), w_line, fontsize=10, fontname="helv")
            y += 15

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


# Handle Sample PDF from data/ folder
if demo_btn:
    sample_files = [f for f in os.listdir("data") if f.lower().endswith(".pdf")] if os.path.exists("data") else []
    if not sample_files:
        st.sidebar.error("No PDF found in data/ folder.")
    else:
        with st.spinner("Extracting subjects & units from sample syllabus..."):
            sample_path = os.path.join("data", sample_files[0])
            raw_text = extract_text_from_pdf(sample_path)
            st.session_state.raw_syllabus_text = raw_text
            st.session_state.syllabus_data = extract_structured_syllabus(raw_text)
            st.session_state.quiz_questions = []
            st.sidebar.success("Sample syllabus loaded!")

# Handle Uploaded PDFs
if analyze_btn:
    if not syllabus_file:
        st.sidebar.warning("Please upload a Syllabus PDF first (or click Load Sample Syllabus).")
    else:
        with st.spinner("Reading PDFs and extracting syllabus structure with Gemini..."):
            syl_path = save_uploaded_file(syllabus_file)
            raw_text = extract_text_from_pdf(syl_path)
            os.remove(syl_path)

            st.session_state.raw_syllabus_text = raw_text
            st.session_state.syllabus_data = extract_structured_syllabus(raw_text)

            all_pyqs = []
            if pyq_files:
                for pf in pyq_files:
                    p_path = save_uploaded_file(pf)
                    p_text = extract_text_from_pdf(p_path)
                    os.remove(p_path)
                    all_pyqs.extend(extract_questions(p_text))
            st.session_state.pyq_questions = all_pyqs
            st.session_state.quiz_questions = []
            st.sidebar.success("Analysis complete!")

# --- MAIN WORKSPACE ---
if not st.session_state.syllabus_data:
    st.info("👈 Upload your Syllabus PDF in the left sidebar (or click **⚡ Load Sample Syllabus**) to get started.")
else:
    subjects = st.session_state.syllabus_data.get("subjects", [])
    if not subjects:
        st.error("Could not detect subjects in this PDF. Try another text-based syllabus PDF.")
    else:
        subject_names = [f"{s.get('subject_name', 'Unknown')} ({s.get('semester', 'General')})" for s in subjects]
        selected_idx = st.selectbox(
            "📘 Select Subject to Explore:",
            range(len(subject_names)),
            format_func=lambda i: subject_names[i],
        )
        selected_subject = subjects[selected_idx]
        subj_title = selected_subject.get("subject_name", "Selected Subject")
        subj_sem = selected_subject.get("semester", "General")
        units = selected_subject.get("units", [])

        # Calculate daily study pace from Exam Countdown
        if days_left > 0 and len(units) > 0:
            pace_label = f"{days_left} Days ({round(len(units) / days_left, 2)} units/day)"
        elif days_left == 0:
            pace_label = "Exam Today! 🔥"
        else:
            pace_label = f"{days_left} Days Left"

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Detected Subjects", len(subjects))
        m2.metric("Units in Subject", len(units))
        m3.metric("PYQs Parsed", len(st.session_state.pyq_questions))
        m4.metric("⏳ Exam Countdown", pace_label)

        st.write("")

        tab1, tab2, tab3, tab4 = st.tabs(
            [
                "📑 Syllabus & Cheat Sheet",
                "📊 PYQ Weightage Analysis",
                "🧠 AI Mock Quiz",
                "💬 Ask Study Tutor",
            ]
        )

        # TAB 1: SYLLABUS ROADMAP + ONE-CLICK CHEAT SHEET GENERATOR (MD + PDF)
        with tab1:
            col_left, col_right = st.columns([3, 2])
            with col_left:
                st.subheader(f"Syllabus Breakdown: {subj_title}")
            with col_right:
                gen_sheet_btn = st.button(
                    "📝 Generate Study Plan & Cheat Sheet",
                    type="primary",
                    use_container_width=True,
                )

            if gen_sheet_btn:
                if not units:
                    st.warning("No units available for this subject to build a cheat sheet.")
                else:
                    with st.spinner(f"Building exam study plan & cheat sheet for {subj_title}..."):
                        sheet_md = generate_study_cheat_sheet(subj_title, subj_sem, units)
                        st.session_state.cheat_sheets[subj_title] = sheet_md

            if subj_title in st.session_state.cheat_sheets:
                st.success(f"✨ AI Study Plan & Cheat Sheet Ready for **{subj_title}**")
                dl_col1, dl_col2 = st.columns(2)
                with dl_col1:
                    st.download_button(
                        label="⬇️ Download Cheat Sheet (.md)",
                        data=st.session_state.cheat_sheets[subj_title],
                        file_name=f"{subj_title.replace(' ', '_')}_Cheat_Sheet.md",
                        mime="text/markdown",
                        use_container_width=True,
                    )
                with dl_col2:
                    pdf_data = markdown_to_pdf_bytes(subj_title, st.session_state.cheat_sheets[subj_title])
                    st.download_button(
                        label="📄 Download Cheat Sheet (.pdf)",
                        data=pdf_data,
                        file_name=f"{subj_title.replace(' ', '_')}_Cheat_Sheet.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                    )
                with st.expander("📖 View Generated Study Plan & Revision Cheat Sheet", expanded=True):
                    st.markdown(st.session_state.cheat_sheets[subj_title])
                st.markdown("---")

            if not units:
                st.warning("No individual units were listed for this course in the PDF.")
            else:
                for u in units:
                    with st.expander(f"📌 {u.get('unit_title', 'Unit')}", expanded=True):
                        topics = u.get("topics", [])
                        if topics:
                            for t in topics:
                                st.markdown(f"- {t}")
                        else:
                            st.caption("No subtopics extracted.")

        # TAB 2: PYQ WEIGHTAGE ANALYSIS
        with tab2:
            st.subheader("📊 Topic & Unit Weightage from Past Papers")
            if not st.session_state.pyq_questions:
                st.info(
                    "💡 **Syllabus-Only Mode Active:** Upload 1 or more Previous Year Question (PYQ) PDFs in the sidebar and click **Analyze Uploaded PDFs** to see which units carry the highest exam frequency!"
                )
            elif not units:
                st.warning("No units available for this subject to map PYQs against.")
            else:
                with st.spinner("Computing semantic similarity between PYQs and syllabus units..."):
                    weightage = analyze_pyq_weightage(units, st.session_state.pyq_questions)

                chart_data = {item["unit_title"]: item["question_count"] for item in weightage}
                st.bar_chart(chart_data)

                for item in weightage:
                    if item["sample_questions"]:
                        with st.expander(
                            f"🔍 Sample Past Questions for {item['unit_title']} ({item['question_count']} matched)"
                        ):
                            for q in item["sample_questions"]:
                                st.markdown(f"- {q}")

        # TAB 3: INTERACTIVE MOCK QUIZ
        with tab3:
            st.subheader("🧠 Unit-Wise AI Mock Quiz Generator")
            if not units:
                st.warning("Select a subject that has extracted units to generate a quiz.")
            else:
                c1, c2, c3 = st.columns([2, 1, 1])
                with c1:
                    unit_titles = [u.get("unit_title", f"Unit {i+1}") for i, u in enumerate(units)]
                    chosen_u_idx = st.selectbox(
                        "Choose Unit:",
                        range(len(unit_titles)),
                        format_func=lambda i: unit_titles[i],
                    )
                with c2:
                    difficulty = st.selectbox("Difficulty:", ["Easy", "Medium", "Hard"], index=1)
                with c3:
                    num_q = st.slider("Questions:", min_value=3, max_value=10, value=5)

                if st.button("✨ Generate Mock Quiz", type="primary"):
                    chosen_unit = units[chosen_u_idx]
                    with st.spinner("Generating syllabus-grounded questions..."):
                        st.session_state.quiz_questions = generate_unit_quiz(
                            subject_name=subj_title,
                            unit_title=chosen_unit.get("unit_title", ""),
                            topics=chosen_unit.get("topics", []),
                            difficulty=difficulty,
                            num_questions=num_q,
                        )

                if st.session_state.quiz_questions:
                    st.markdown("---")
                    with st.form("quiz_form"):
                        user_answers = {}
                        for idx, q_item in enumerate(st.session_state.quiz_questions):
                            st.markdown(f"**Q{idx+1}. {q_item.get('question')}**")
                            user_answers[idx] = st.radio(
                                f"Select answer for Q{idx+1}:",
                                q_item.get("options", []),
                                key=f"q_radio_{idx}",
                                label_visibility="collapsed",
                            )
                            st.write("")

                        submitted = st.form_submit_button("✅ Submit & Grade Quiz")

                    if submitted:
                        score = 0
                        total = len(st.session_state.quiz_questions)
                        for idx, q_item in enumerate(st.session_state.quiz_questions):
                            correct = q_item.get("correct_option")
                            chosen = user_answers.get(idx)
                            if chosen == correct:
                                score += 1
                                st.success(f"**Q{idx+1}: Correct!** ({chosen})")
                            else:
                                st.error(f"**Q{idx+1}: Incorrect.** You chose: `{chosen}` | Correct: `{correct}`")
                            st.caption(f"💡 Explanation: {q_item.get('explanation')}")

                        st.metric("Final Score", f"{score} / {total} ({round((score/total)*100)}%)")

        # TAB 4: SUBJECT-SCOPED RAG STUDY TUTOR
        with tab4:
            st.subheader(f"💬 AI Study Mentor — {subj_title}")
            st.caption("Focused strictly on your selected subject's syllabus units & PYQs.")

            for msg in st.session_state.chat_history:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])

            user_prompt = st.chat_input(f"Ask anything about {subj_title}...")
            if user_prompt:
                st.session_state.chat_history.append({"role": "user", "content": user_prompt})
                with st.chat_message("user"):
                    st.markdown(user_prompt)

                chunks = [
                    f"{subj_title} - {u.get('unit_title')}: {', '.join(u.get('topics', []))}"
                    for u in units
                ]
                chunks.extend(st.session_state.pyq_questions)

                with st.chat_message("assistant"):
                    with st.spinner(f"Analyzing {subj_title} syllabus..."):
                        reply = ask_study_assistant(user_prompt, subj_title, chunks)
                        st.markdown(reply)
                st.session_state.chat_history.append({"role": "assista
