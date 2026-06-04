import os
import fitz  # This is PyMuPDF


def extract_text_from_pdf(pdf_path: str) -> dict:
    """
    Tool: Extracts text from PDF using PyMuPDF (fast, low-memory, Mac-friendly).
    Returns text and a confidence/quality flag for the agent to evaluate.
    """
    if not os.path.exists(pdf_path):
        return {"text": "", "status": "FAILED", "note": f"File not found: {pdf_path}"}

    try:
        doc = fitz.open(pdf_path)
        text = ""
        low_confidence_pages = []

        for i in range(len(doc)):
            page = doc[i]
            # get_text() automatically handles both native text and basic OCR-like extraction
            page_text = page.get_text()
            text += f"--- Page {i+1} ---\n{page_text}\n"

            # Heuristic: If a page yields very little text, it's likely illegible/blank
            if len(page_text.strip()) < 30:
                low_confidence_pages.append(i+1)

        doc.close()

        if low_confidence_pages:
            return {
                "text": text,
                "status": "PARTIAL",
                "note": f"Extraction yielded very little text on pages {low_confidence_pages}. Document may be blurry, scanned poorly, or incomplete."
            }

        return {"text": text, "status": "SUCCESS", "note": "Extracted successfully."}

    except Exception as e:
        return {"text": "", "status": "FAILED", "note": f"PDF reading failed entirely: {str(e)}"}
