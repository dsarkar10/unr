***

```markdown
# Agentic AI for Discharge Summaries

## Overview
This project implements a local, API-free agentic AI system that reads raw patient source notes (PDFs) and produces a structured, clinically safe discharge summary draft. Designed with a "safety-first" architecture, the system prioritizes the refusal to invent clinical facts over producing a seemingly complete document. It features robust failure handling, strict observability, and explicit escalation flags for clinician review.

## Quick Start
This system is designed to run entirely locally, ensuring zero patient data leaves the machine.

1. **Install Local LLM**: Ensure [Ollama](https://ollama.com/) is installed and running. Pull the lightweight model optimized for constrained hardware:
   ```bash
   ollama pull qwen2.5:1.5b
   ```
2. **Install Dependencies**: Create a virtual environment and install the required packages (including `pymupdf` for fast, low-memory PDF extraction):
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. **Prepare Data**: Place the patient PDF(s) in the `data/` directory.
4. **Run the Agent**: 
   ```bash
   python -m src.main
   ```
5. **View Output**: The structured draft, clinical flags, and step-by-step agent trace will be saved as JSON files in the `output/` directory.

---

## Agent Loop Design
The agent operates on a strict, 4-step iterative loop with a hard cap (`max_steps=4`) to prevent infinite execution:
1. **Ingestion**: Calls the `extract_text_from_pdf` tool. Attempts native text extraction first; falls back to lightweight page-by-page extraction if needed.
2. **Context Management**: Evaluates the extracted text length. If it exceeds 6,000 characters, it safely truncates the input to protect the local LLM's context window and immediately generates a `SYSTEM LIMITATION` flag for the clinician.
3. **Information Extraction**: Sends the processed text to the local LLM with a strict system prompt demanding structured JSON output and forbidding hallucination.
4. **Safety Evaluation**: Parses the LLM's JSON response. It programmatically scans for `"NOT_FOUND"` or `"ILLEGIBLE"` values and any `"FLAG:"` keywords, elevating them to the `CLINICAL_FLAGS_AND_ESCALATIONS` array before finalizing the draft.

---

## Clinical Safety & Guardrails
Clinical safety is the highest priority. The system enforces the "no fabrication" rule through a defense-in-depth approach:
- **Prompt-Level Constraint**: The LLM is explicitly instructed: *"NEVER fabricate, guess, or hallucinate clinical facts. If a section is not explicitly in the text, output exactly 'NOT_FOUND'."*
- **Programmatic Validation**: The Python layer does not trust the LLM blindly. It iterates through the required output schema. If a value is empty, null, or matches `"NOT_FOUND"`/`"ILLEGIBLE"`, it is overwritten with `[MISSING/ILLEGIBLE IN SOURCE - REQUIRES CLINICIAN REVIEW]`.
- **Explicit Escalation**: Any missing field automatically triggers an entry in the `CLINICAL_FLAGS` list, ensuring the reviewing clinician's attention is drawn directly to the gap.

---

## Handling Failures and Conflicts
- **Scanned/Blurry Documents**: If extraction yields suspiciously low character counts per page (e.g., the provided `patient_2.pdf`), the tool returns a `PARTIAL` status. The agent accepts this, processes what little text exists, and aggressively flags all missing sections rather than guessing.
- **Document Read Failures**: If a PDF is corrupted, the tool returns a `FAILED` status. The agent catches this, halts further processing, and flags the entire document for critical manual review.
- **Conflicting Information**: The LLM prompt instructs the model to detect contradictions (e.g., differing diagnoses between notes) and append a `[FLAG: CONFLICT DETECTED]` tag, which the agent then escalates.
- **Medication Reconciliation**: The prompt specifically asks the model to identify medication changes lacking a documented reason, appending a `[FLAG: RECONCILIATION REQUIRED]` tag for pharmacist/clinician review.
- **JSON Parsing Failures**: A robust `try/except` block with regex fallback ensures that if the LLM outputs malformed JSON, the agent catches the error, logs it, and flags the output for manual review rather than crashing.

---

## Observability and Control
- **Observability**: Every action is logged in the `AGENT_TRACE` array within the output JSON. Each entry contains the `step`, `reasoning`, `action` (tool called), and `result_summary`, providing a complete audit trail of the agent's decision-making process.
- **Control**: A hard `max_steps=4` limit is enforced in the agent's initialization, guaranteeing termination even in edge-case failure loops.

---

## Part 2: Learning from Doctor Edits (Deferred)
To adhere to the 2-day timebox and ensure a rock-solid, fully tested Phase 1 safety baseline, Part 2 was intentionally deferred. The assignment guidelines state: *"partial work is fine. if you run out of time, say clearly in the readme what is done, what isn't, and what you'd do next."*

**What I would do with more time:**
1. **Simulated Reviewer**: Build a rule-based "doctor" agent that applies a consistent, hidden editing policy to drafts (e.g., expanding abbreviations, enforcing strict medication formatting) to generate `(draft, edited)` pairs.
2. **Reward Signal**: Define a section-level normalized Levenshtein edit distance. Lower edit distance = higher reward.
3. **Learning Mechanism**: Implement a lightweight "Correction Memory" system. Instead of expensive fine-tuning (DPO/SFT), I would store successful edit patterns in a local vector store. For future patients with similar missing-data profiles, the top 3 most relevant past corrections would be injected into the system prompt as few-shot examples, dynamically reducing the edit burden over time while preserving the base model's safety guarantees.

---

## Limitations
- **Context Window Truncation**: To guarantee stability on an 8GB RAM machine, the agent truncates documents to 6,000 characters. While this is safely flagged, a production system would require a Retrieval-Augmented Generation (RAG) pipeline to chunk and query specific sections without truncation.
- **Local OCR Limits**: `PyMuPDF` is fast but may struggle with highly degraded, handwritten, or complex multi-column scanned tables. A production system would route low-confidence pages to a dedicated, high-accuracy OCR API (e.g., AWS Textract) with appropriate HIPAA-compliant safeguards.

---

## Video Demo
**[https://drive.google.com/file/d/1icEcw1bcHqD6QbikzkgBTqjHHeaaKPp0/view?usp=sharing]**

*The video demonstrates the agent processing the provided messy/scanned PDF live. It highlights the console output and the final JSON, specifically pointing out the moment the agent chooses to flag missing/illegible data rather than guessing, satisfying the core clinical safety requirement.*
```


