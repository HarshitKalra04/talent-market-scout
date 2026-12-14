import argparse
import json
import uuid
from pathlib import Path
from langgraph.types import Command
from graph import build_graph


def save_outputs(result, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    report = result.get("report", {})
    (folder / "brief.json").write_text(
        json.dumps({"report": report, "analysis": result.get("analysis", {})}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (folder / "brief.md").write_text(result.get("markdown_report", ""), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Talent Market Scout Agent")
    parser.add_argument("--role", default="", help="Job role to research")
    parser.add_argument("--location", default="", help="City, region or country")
    parser.add_argument("--seniority", default="")
    parser.add_argument("--work-mode", default="")
    parser.add_argument("--currency", default="")
    parser.add_argument("--sample", choices=["clear", "ambiguous"], default=None)
    args = parser.parse_args()

    role = args.role
    location = args.location
    if args.sample == "clear":
        role, location = "Data Analyst", "Bengaluru"
    elif args.sample == "ambiguous":
        role, location = "Engineer", "Bengaluru"

    if not role:
        role = input("Role (e.g. Data Analyst): ").strip()
    if not location:
        location = input("Location (e.g. Bengaluru): ").strip()

    graph = build_graph()
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    initial_state = {
        "role": role,
        "location": location,
        "seniority": args.seniority,
        "work_mode": args.work_mode,
        "currency": args.currency or "INR",
        "target_postings": 30,
        "postings": [],
        "retries": 0,
        "search_notes": [],
        "searched_titles": [],
    }

    result = graph.invoke(initial_state, config=config)
    while result.get("__interrupt__"):
        interrupt_payload = result["__interrupt__"][0].value
        print("\nCLARIFICATION REQUIRED")
        print(json.dumps(interrupt_payload, indent=2, ensure_ascii=False))
        answers = {}
        for question in interrupt_payload.get("questions", []):
            print(f"\n{question}")
            answer = input("> ").strip()
            if answer:
                # Infer the answer field based on the question.
                if "type of" in question.lower() or "specialisation" in question.lower():
                    answers["role"] = answer
                elif "city" in question.lower() or "location" in question.lower():
                    answers["location"] = answer
                else:
                    answers["details"] = answer
        if not answers:
            answers["details"] = input("Please add the missing detail: ").strip()
        result = graph.invoke(Command(resume=answers), config=config)

    output_folder = Path("outputs") / (args.sample or "latest_run")
    save_outputs(result, output_folder)
    print("\n" + result.get("markdown_report", ""))
    print(f"\nSaved: {output_folder / 'brief.json'} and {output_folder / 'brief.md'}")


if __name__ == "__main__":
    main()
