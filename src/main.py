import os
import json
from src.agent import DischargeAgent


def main():
    data_dir = "data"
    output_dir = "output"

    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)

    # Find all PDFs in the data directory
    pdf_files = [f for f in os.listdir(data_dir) if f.lower().endswith('.pdf')]

    if not pdf_files:
        print("⚠️ No PDF files found in the 'data' directory. Please add patient PDFs.")
        print("💡 Tip: Rename your 'patient 2 (1).pdf' to 'patient_2.pdf' and place it in the 'data' folder.")
        return

    print(f"✅ Found {len(pdf_files)
                     } patient files. Starting agent processing...\n")

    for pdf_file in pdf_files:
        pdf_path = os.path.join(data_dir, pdf_file)
        patient_name = os.path.splitext(pdf_file)[0]

        # Initialize and run the agent
        agent = DischargeAgent(pdf_path=pdf_path, max_steps=4)
        final_draft = agent.run()

        # Save output
        output_file = os.path.join(output_dir, f"{patient_name}_draft.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(final_draft, f, indent=2)

        print(f"\n🎉 Successfully saved draft and trace to: {output_file}")
        print(f"🚩 Clinical Flags Generated: {
              len(final_draft['CLINICAL_FLAGS_AND_ESCALATIONS'])}")


if __name__ == "__main__":
    main()
