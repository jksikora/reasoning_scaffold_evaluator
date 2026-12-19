"""Lokalny demonstrator. Uruchom: python -m src.web."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from src import experiment, guided, model, revision
from src.change_task import load_data, object_schema, compact, edge_tuple, machine_with_edges
from src.change_score import parse_answer
from src.change_pilot import read_trials

ROOT = experiment.ROOT
STATIC = ROOT / "web"
INTERPRET_SCHEMA = object_schema({
    "status": {"type": "string", "enum": ["recognized", "ambiguous", "unsupported"]},
    "intent": {"type": ["integer", "null"]},
    "message": {"type": "string"},
})


class Demo:
    def __init__(self, directory, results):
        self.data = load_data(directory)
        self.results = Path(results)
        self.scaffolds = {s["id"]: s for s in self.data["scaffolds"]}
        self.cases = {c["id"]: c for c in self.data["cases"]}

    def intents(self):
        return [{"scaffold": c["scaffold"], "node": c["change"]["statement"]["node"],
                 "value": c["change"]["statement"]["value"],
                 "description": self.data["requests"][c["scaffold"]]["tickets"][c["kind"]]}
                for c in self.cases.values()]

    def interpret(self, ticket, backend):
        if not isinstance(ticket, str) or not ticket.strip() or len(ticket) > 4000:
            raise ValueError("Wpisz zgłoszenie (maks. 4000 znaków)")
        intents = self.intents()
        catalog = "\n".join(f"{i}. {item['description']}" for i, item in enumerate(intents, 1))
        prompt = ("Dopasuj znaczenie zgłoszenia do jednej z 30 intencji. Rozpoznawaj parafrazy i synonimy. "
                  "Różnice sformułowań są dopuszczalne, jeśli skutek biznesowy jest ten sam. "
                  "Gdy jedna pozycja odpowiada intencji, zwróć status recognized i jej numer. "
                  "Jeśli brakuje informacji do wyboru, status ambiguous i intent=null. "
                  "Dla zmiany spoza katalogu status unsupported i intent=null. "
                  "W message podaj krótkie uzasadnienie.\n" + catalog +
                  "\nZgłoszenie: " + compact(ticket))
        call = backend.chat(prompt, INTERPRET_SCHEMA, seed=17)
        try:
            result = json.loads(call["text"])
            if not isinstance(result, dict) or set(result) != set(INTERPRET_SCHEMA["required"]):
                raise ValueError("Błędna struktura")
            if result["status"] not in ("recognized", "ambiguous", "unsupported") or not isinstance(result["message"], str):
                raise ValueError("Błędny status")
            if result["status"] == "recognized":
                number = result["intent"]
                if type(number) is not int or not 1 <= number <= len(intents):
                    raise ValueError("Nieznany numer intencji")
                result.update(intents[number - 1])
            else:
                result.update(scaffold=None, node=None, value=None)
        except (ValueError, TypeError, KeyError):
            result = {"status": "ambiguous", "scaffold": None, "node": None, "value": None,
                      "message": "Model nie zwrócił poprawnej interpretacji. Doprecyzuj zgłoszenie."}
        return {**result, "call": call}

    def case_for(self, intent):
        if type(intent.get("value")) is not bool:
            raise ValueError("Oczekiwano wartości logicznej")
        for c in self.cases.values():
            statement = c["change"]["statement"]
            if (c["scaffold"], statement["node"], statement["value"]) == (
                    intent.get("scaffold"), intent.get("node"), intent.get("value")):
                return c
        raise ValueError("Nieobsługiwana kombinacja pojęcia i wartości")

    def preview(self, case, policy, ticket=None, backend=None):
        data = self.data
        scaffold = self.scaffolds[case["scaffold"]]
        prepared = guided.prepare(data["system"], scaffold, case["change"]["statement"], policy,
                                  data["procedures"][scaffold["id"]])
        result = {**prepared, "scaffold": scaffold, "case": case,
                  "base_machine": data["system"]["model"], "base_graph": revision.scaffold_state(scaffold["assumptions"]),
                  "ticket": ticket, "attempts": [],
                  "approved_machine": data["system"]["model"]}
        if backend is not None and prepared["directive"]["decision"] == "apply":
            attempts = guided.generate(data["system"], prepared, ticket, backend)
            result["attempts"] = attempts
            if not attempts[-1]["errors"]:
                proposal = parse_answer(attempts[-1]["call"]["text"])
                edges = model.transitions(data["system"]["model"])
                result["approved_machine"] = machine_with_edges(
                    data["system"], (edges - {edge_tuple(e) for e in proposal["remove"]}) |
                    {edge_tuple(e) for e in proposal["add"]})
        return result

    def runs(self):
        runs = {}
        for path in sorted(self.results.glob("*/config.json")):
            config = json.loads(path.read_text())
            if config.get("experiment_type") == "orders_llm_revision":
                runs[path.parent.name] = config
        return runs

    def run_records(self, name):
        config = self.runs().get(name)
        if config is None:
            raise ValueError("Nieznany eksperyment")
        out = self.results / name
        snapshot = experiment.frozen_data(out, config)
        return {"config": config, "data": snapshot,
                "records": list(read_trials(out, config, snapshot).values())}


def handler_for(demo):
    class Handler(BaseHTTPRequestHandler):
        def send(self, value, status=200, mime="application/json; charset=utf-8"):
            body = json.dumps(value, ensure_ascii=False).encode() if mime.startswith("application/json") else value
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            try:
                if url.path == "/api/data":
                    self.send(demo.data)
                elif url.path == "/api/runs":
                    self.send(demo.runs())
                elif url.path == "/api/run":
                    self.send(demo.run_records(parse_qs(url.query).get("name", [""])[0]))
                elif url.path in ("/", "/app.js", "/style.css"):
                    name, mime = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                                  "/style.css": ("style.css", "text/css")}[url.path]
                    self.send((STATIC / name).read_bytes(), mime=mime + "; charset=utf-8")
                else:
                    self.send({"error": "Nieznana ścieżka"}, 404)
            except (ValueError, OSError, KeyError) as error:
                self.send({"error": str(error)}, 400)

        def do_POST(self):
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 100_000:
                    raise ValueError("Błędny rozmiar żądania")
                body = json.loads(self.rfile.read(size))
                if self.path == "/api/revision":
                    result = demo.preview(demo.cases[body["case"]], body["policy"])
                elif self.path == "/api/interpret":
                    from src import llm
                    result = demo.interpret(body["ticket"], llm)
                elif self.path == "/api/apply":
                    from src import llm
                    case = demo.case_for(body["intent"])
                    result = demo.preview(case, body["policy"], body["ticket"], llm)
                else:
                    self.send({"error": "Nieznana ścieżka"}, 404)
                    return
                self.send(result)
            except (ValueError, KeyError, TypeError) as error:
                self.send({"error": str(error)}, 400)
            except Exception as error:
                self.send({"error": f"Nie udało się wykonać próby: {error}"}, 503)

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default=ROOT / "data/orders_revision", type=Path)
    parser.add_argument("--results", default=ROOT / "results", type=Path)
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()
    demo = Demo(args.data, args.results)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(demo)) as server:
        print(f"Demonstrator: http://127.0.0.1:{args.port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
