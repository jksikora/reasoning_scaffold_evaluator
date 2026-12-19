"""Ocena rozumienia zgłoszeń na niezależnych parafrazach, z możliwością wznowienia."""
import argparse
import json
from pathlib import Path

from src import experiment, llm
from src.web import Demo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    directory = experiment.ROOT / "data/orders_revision"
    demo = Demo(directory, experiment.ROOT / "results")
    examples = json.loads((directory / "paraphrases.json").read_text())
    config = {"model": llm.model_info(), "dataset": experiment.digest(demo.data),
              "examples": experiment.digest(examples), "source": experiment.source_hashes()}
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = args.out / "config.json"
    if manifest.exists() and json.loads(manifest.read_text()) != config:
        raise ValueError("Zmieniono konfigurację. Użyj nowego katalogu.")
    manifest.write_text(json.dumps(config, ensure_ascii=False, indent=2))
    def summarize():
        records = [json.loads(p.read_text()) for p in sorted(args.out.glob("[0-9][0-9][0-9].json"))]
        summary = {"planned": len(examples), "completed": len(records),
                   "status": {status: {"correct": sum(r["success"] for r in rows), "total": len(rows)}
                              for status in ("recognized", "ambiguous", "unsupported")
                              for rows in [[r for r in records if r["expected_status"] == status]]}}
        temporary = args.out / "summary.tmp"
        temporary.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
        temporary.replace(args.out / "summary.json")
        return summary

    order = sorted(range(len(examples)), key=lambda i: (examples[i]["expected_status"] == "recognized", i))
    for index in order[:args.limit]:
        example = examples[index]
        path = args.out / f"{index:03d}.json"
        if path.exists():
            continue
        answer = demo.interpret(example["ticket"], llm)
        ident = demo.case_for(answer)["id"] if answer["status"] == "recognized" else None
        record = {**example, "answer": answer, "case": ident,
                  "success": answer["status"] == example["expected_status"] and ident == example["expected_case"]}
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2))
        tmp.replace(path)
        summarize()
        print(index, record["success"], flush=True)
    print(json.dumps(summarize(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
