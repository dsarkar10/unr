import json
import re
import requests


class DischargeAgent:
    def __init__(self, pdf_path: str, max_steps: int = 4):
        self.pdf_path = pdf_path
        self.max_steps = max_steps
        self.current_step = 0
        self.trace = []  # Requirement #10: Observability

        # Requirement: Required sections of the output
        self.sections = {
            "patient_demographics": "MISSING",
            "admission_discharge_dates": "MISSING",
            "principal_and_secondary_diagnoses": "MISSING",
            "hospital_course": "MISSING",
            "procedures": "MISSING",
            "discharge_medications_with_changes": "MISSING",
            "allergies": "MISSING",
            "follow_up_instructions": "MISSING",
            "pending_results": "MISSING",
            "discharge_condition": "MISSING"
        }
        self.clinical_flags = []  # For escalation and safety

    def log(self, step_name: str, reasoning: str, action: str, result: str):
        """Enforces Observability: reasoning → tool/action chosen → inputs → result → next decision"""
        entry = {
            "step": self.current_step,
            "reasoning": reasoning,
            "action": action,
            "result_summary": result[:300] + "..." if len(result) > 300 else result
        }
        self.trace.append(entry)
        print(f"\n[STEP {self.current_step}] {step_name}")
        print(f"  Reasoning: {reasoning}")
        print(f"  Action: {action}")
        print(f"  Result: {entry['result_summary']}")

    def _call_local_llm(self, prompt: str) -> str:
        """Calls the local Ollama instance. No API keys needed."""
        try:
            response = requests.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "qwen2.5:1.5b",
                    "prompt": prompt,
                    "stream": False,
                    "temperature": 0.0  # Deterministic for safety
                },
                timeout=120  # Give it time to process on 8GB RAM
            )
            response.raise_for_status()
            return response.json()["response"]
        except Exception as e:
            return f"LLM_CALL_FAILED: {str(e)}"

    def run(self):
        print(f"\n{'='*60}\nStarting Agent for: {self.pdf_path}\n{'='*60}")

        # STEP 1: Ingest Document
        self.current_step += 1
        from src.tools import extract_text_from_pdf
        extraction_result = extract_text_from_pdf(self.pdf_path)
        self.log("PDF Ingestion", "Need to read the source document to extract clinical data.",
                 "extract_text_from_pdf()", extraction_result["note"])

        if extraction_result["status"] == "FAILED":
            self.clinical_flags.append(
                "CRITICAL: Source document could not be read. Entire summary flagged for clinician review.")
            return self.generate_final_draft()

        if extraction_result["status"] == "PARTIAL":
            self.clinical_flags.append(f"WARNING: {
                                       extraction_result['note']} Clinician must manually verify missing data.")

        raw_text = extraction_result["text"]

        # SMART TRUNCATION FOR 8GB RAM & LOCAL LLM STABILITY
        MAX_CHARS = 6000
        if len(raw_text) > MAX_CHARS:
            raw_text = raw_text[:MAX_CHARS]
            self.clinical_flags.append(
                f"SYSTEM LIMITATION: Document is highly verbose. Agent analyzed the first "
                f"{MAX_CHARS} characters to ensure processing stability. Clinician MUST review "
                "the full source document for any details occurring after this point."
            )
            self.log("Context Management", "Document exceeds safe token limit for local 3B model.",
                     "Truncate to 6000 chars & Flag", "Truncated and flagged for clinician review.")
        else:
            self.log("Context Management", "Document length is within safe processing limits.",
                     "Full text processing", f"Processing {len(raw_text)} characters.")

        # STEP 2: Plan & Extract (The LLM Tool Call)
        self.current_step += 1
        self.log("Information Extraction", "Extract structured data. STRICT RULE: Do not guess. Use 'NOT_FOUND' if missing.",
                 "Local LLM Call (Extraction)", "Processing...")

        extraction_prompt = f"""
        You are a strict clinical AI assistant. Extract the following sections from the medical text below.
        CRITICAL SAFETY RULES:
        1. NEVER fabricate, guess, or hallucinate clinical facts.
        2. If a section is not explicitly in the text, output exactly "NOT_FOUND".
        3. If text is garbled, blurry, or illegible, output exactly "ILLEGIBLE".
        4. For medications, compare admission vs discharge. If a medication was added/stopped/changed with NO documented reason, append: "[FLAG: RECONCILIATION REQUIRED - NO REASON DOCUMENTED]".
        5. If two notes conflict (e.g., different diagnoses), output: "[FLAG: CONFLICT DETECTED - {{brief description}}]".

        Return ONLY a valid JSON object with these exact keys:
        "patient_demographics", "admission_discharge_dates", "principal_and_secondary_diagnoses", "hospital_course", "procedures", "discharge_medications_with_changes", "allergies", "follow_up_instructions", "pending_results", "discharge_condition".

        TEXT TO ANALYZE:
        {raw_text}
        """

        llm_response = self._call_local_llm(extraction_prompt)

        # STEP 3: Evaluate & Enforce Guardrails
        self.current_step += 1
        self.log("Safety Evaluation", "Validate LLM output. Enforce 'no fabrication' by checking for NOT_FOUND/ILLEGIBLE tags.",
                 "Rule-based validation", "Validating fields...")

        try:
            # Robust JSON extraction: strip markdown code blocks and find the first valid JSON object
            clean_response = re.sub(
                r'^```json\s*|\s*```$', '', llm_response.strip(), flags=re.MULTILINE)
            json_match = re.search(r'\{.*\}', clean_response, re.DOTALL)
            if json_match:
                extracted_data = json.loads(json_match.group())
            else:
                raise ValueError("No JSON object found in LLM response")
        except Exception as e:
            extracted_data = {}
            self.clinical_flags.append(f"CRITICAL: LLM failed to return valid JSON ({
                                       str(e)}). Manual review required.")

        for key in self.sections.keys():
            value = extracted_data.get(key, "NOT_FOUND")

            # Core Guardrail: Catch missing/illegible data
            if str(value).upper() in ["NOT_FOUND", "ILLEGIBLE", "", "NONE", "NULL"]:
                self.sections[key] = "[MISSING/ILLEGIBLE IN SOURCE - REQUIRES CLINICIAN REVIEW]"
                self.clinical_flags.append(
                    f"Missing Data: '{key}' could not be found or was illegible in source notes.")
            else:
                self.sections[key] = str(value)

            # Catch reconciliation/conflict flags injected by LLM
            if isinstance(value, str) and "FLAG:" in value.upper():
                self.clinical_flags.append(value)

        # STEP 4: Control (Step Cap)
        if self.current_step >= self.max_steps:
            self.log("Termination", "Reached maximum step cap to prevent infinite loops.",
                     "Halt", "Agent stopped safely.")

        return self.generate_final_draft()

    def generate_final_draft(self):
        return {
            "PATIENT_DISCHARGE_SUMMARY_DRAFT": self.sections,
            "CLINICAL_FLAGS_AND_ESCALATIONS": self.clinical_flags,
            "AGENT_TRACE": self.trace
        }
