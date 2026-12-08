import os
import re
import fitz  # PyMuPDF


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extracts and cleans text from all pages of a PDF file."""
    doc = fitz.open(pdf_path)
    pages_text = []
    for page_num, page in enumerate(doc, start=1):
        text = page.get_text("text")
        if text.strip():
            pages_text.append(f"--- Page {page_num} ---\n{text}")
    doc.close()
    return "\n".join(pages_text)


def extract_questions(text: str) -> list[str]:
    """Splits exam paper text into individual questions using regex patterns."""
    # Matches patterns like Q.1, Q1, Q. 1, 1., 1) at the start of a line
    pattern = r"(?m)^(?:Q\.?\s*\d+|\d+[\.\)])\s+"
    parts = re.split(pattern, text)
    matches = re.findall(pattern, text)

    questions = []
    for prefix, body in zip(matches, parts[1:]):
        cleaned = re.sub(r"\s+", " ", f"{prefix}{body}").strip()
        if len(cleaned) > 15:  # Ignore stray numbers or page headers
            questions.append(cleaned)
    return questions


def parse_syllabus_units(text: str) -> dict[str, str]:
    """Extracts Unit/Module sections from a syllabus PDF."""
    unit_pattern = r"(?i)(?:Unit|Module)\s*[-:]?\s*(?:I{1,3}|IV|V|VI|\d+)\b"
    splits = list(re.finditer(unit_pattern, text))

    units = {}
    if not splits:
        units["Full Syllabus"] = text[:6000]
        return units

    for i, match in enumerate(splits):
        start = match.start()
        end = splits[i + 1].start() if i + 1 < len(splits) else min(start + 2500, len(text))
        header = match.group(0).strip()
        key = f"{header} (#{i+1})"
        units[key] = re.sub(r"\s+", " ", text[start:end]).strip()
    return units


if __name__ == "__main__":
    data_folder = "data"
    pdf_files = [f for f in os.listdir(data_folder) if f.lower().endswith(".pdf")]

    if not pdf_files:
        print("No PDFs found in the 'data' folder!")
    else:
        sample_pdf = os.path.join(data_folder, pdf_files[0])
        print(f"Reading: {sample_pdf}\n")
        raw_text = extract_text_from_pdf(sample_pdf)
        print(f"Total characters extracted: {len(raw_text)}")

        units = parse_syllabus_units(raw_text)
        print(f"Detected {len(units)} syllabus unit blocks:")
        for title, content in list(units.items())[:5]:
            print(f"\n[{title}] -> {content[:180]}...")
            