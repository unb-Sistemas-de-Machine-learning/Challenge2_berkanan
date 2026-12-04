import csv
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from benchmark import run, testset


class FakeAPI(BaseHTTPRequestHandler):
    received: list[dict] = []
    llm_calls: int | None = None
    sources: bool = True

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeAPI.received.append(body)
        text = "Não há evidência suficiente." if body["text"].startswith("Fora") else "Resposta."
        sources = [{"source": "guia.pdf"}] if FakeAPI.sources else []
        resp = {"llm_explanation": text, "matched_sources": sources}
        if FakeAPI.llm_calls is not None:
            resp["llm_calls"] = FakeAPI.llm_calls
        data = json.dumps(resp).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class TestRun(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), FakeAPI)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.tmp = Path(tempfile.mkdtemp())
        header = ",".join(f'"{c}"' for c in testset.COLUMNS)
        (self.tmp / "t.csv").write_text(
            header + "\nA1,Guia,Pergunta?,R,Guia,,Acerto,Não\n"
            "D1,Comparação,Compare?,R,IN 75,,Acerto,Não\n"
            "G1,Fora,Fora do escopo?,,,Recusar,Recusa,Não\n",
            encoding="utf-8",
        )
        FakeAPI.received = []

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_run_writes_outputs(self):
        args = run.parse_args([
            "--testset", str(self.tmp / "t.csv"), "--configs", "A", "B", "--reps", "2",
            "--api", f"http://127.0.0.1:{self.server.server_port}", "--out", str(self.tmp / "out"),
            "--experiment-id", "x",
        ])
        out = run.run(args)

        self.assertEqual(len(FakeAPI.received), 2 * 2 * 3)
        self.assertEqual(FakeAPI.received[0]["enable_verifier"], False)
        self.assertEqual({r["request_type"] for r in FakeAPI.received}, {"qa", "comparison"})

        with (out / "correcao.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 12)
        g = [r for r in rows if r["question_id"] == "G1"]
        self.assertTrue(all(r["refused"] == "1" for r in g))
        self.assertTrue(all(r["correct"] == "" for r in rows))

        meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["n_errors"], 0)
        self.assertIn("official", meta)
        self.assertEqual(len((out / "respostas.jsonl").read_text(encoding="utf-8").splitlines()), 12)

    def test_unreachable_api_is_recorded_as_error(self):
        args = run.parse_args([
            "--testset", str(self.tmp / "t.csv"), "--configs", "A", "--reps", "1",
            "--api", "http://127.0.0.1:1", "--out", str(self.tmp / "out"), "--experiment-id", "y",
            "--timeout", "2",
        ])
        out = run.run(args)
        meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["n_errors"], 3)

    def test_missing_llm_calls_make_run_unofficial(self):
        FakeAPI.llm_calls = 0
        try:
            args = run.parse_args([
                "--testset", str(self.tmp / "t.csv"), "--configs", "C", "--reps", "1",
                "--api", f"http://127.0.0.1:{self.server.server_port}", "--out", str(self.tmp / "out"),
                "--experiment-id", "z", "--llm-model", "gemini-teste",
            ])
            meta = json.loads((run.run(args) / "run.json").read_text(encoding="utf-8"))
        finally:
            FakeAPI.llm_calls = None
        # A1 e G1 esperam 2 chamadas e D1 (comparação) espera 1: as três vieram com 0.
        self.assertEqual(meta["n_sem_llm"], 3)
        self.assertFalse(meta["official"])
        self.assertTrue(any("LLM" in m for m in meta["motivos_nao_oficial"]))
        self.assertEqual(meta["llm_model"], "gemini-teste")

    def test_expected_min_llm_calls(self):
        self.assertEqual(run.expected_min_llm_calls("qa", "A"), 1)
        self.assertEqual(run.expected_min_llm_calls("qa", "C"), 2)
        self.assertEqual(run.expected_min_llm_calls("comparison", "B"), 0)
        self.assertEqual(run.expected_min_llm_calls("comparison", "C"), 1)

    def test_prompt_versions_reads_yaml(self):
        d = self.tmp / "prompts"
        d.mkdir()
        (d / "agente_v1.0.yaml").write_text(
            'prompt_id: "agente"\nversion: "v1.0"\nstatus: "EM_BENCHMARK"\nprompt: |\n  texto: x\n',
            encoding="utf-8",
        )
        versions = run.prompt_versions(d)
        self.assertEqual(versions["agente"][0]["version"], "v1.0")
        self.assertEqual(versions["agente"][0]["status"], "EM_BENCHMARK")
        self.assertEqual(run.prompt_versions(self.tmp / "nao_existe"), {})

    def test_prompt_versions_keeps_every_version_in_numeric_order(self):
        d = self.tmp / "prompts"
        d.mkdir()
        for version, status in (("v1.10", "PROPOSTO"), ("v1.0", "APROVADO"), ("v1.9", "OBSOLETO")):
            (d / f"agente_{version}.yaml").write_text(
                f'prompt_id: "agente"\nversion: "{version}"\nstatus: "{status}"\n', encoding="utf-8",
            )
        versions = run.prompt_versions(d)["agente"]
        self.assertEqual([v["version"] for v in versions], ["v1.0", "v1.9", "v1.10"])
        self.assertEqual(versions[0]["status"], "APROVADO")

    def test_refusal_without_sources_is_not_missing_llm(self):
        FakeAPI.llm_calls = 0
        FakeAPI.sources = False
        try:
            args = run.parse_args([
                "--testset", str(self.tmp / "t.csv"), "--configs", "C", "--reps", "1",
                "--api", f"http://127.0.0.1:{self.server.server_port}", "--out", str(self.tmp / "out"),
                "--experiment-id", "w", "--llm-model", "gemini-teste",
            ])
            meta = json.loads((run.run(args) / "run.json").read_text(encoding="utf-8"))
        finally:
            FakeAPI.llm_calls = None
            FakeAPI.sources = True
        # A1 e G1 (qa) foram recusadas sem fontes, por código: não contam.
        # D1 (comparação na config. C) devia ter a chamada do verificador: conta.
        self.assertEqual(meta["n_sem_llm"], 1)

    def test_http_errors_make_run_unofficial(self):
        args = run.parse_args([
            "--testset", str(self.tmp / "t.csv"), "--configs", "A", "--reps", "1",
            "--api", "http://127.0.0.1:1", "--out", str(self.tmp / "out"), "--experiment-id", "v",
            "--timeout", "2", "--llm-model", "gemini-teste",
        ])
        meta = json.loads((run.run(args) / "run.json").read_text(encoding="utf-8"))
        self.assertFalse(meta["official"])
        self.assertTrue(any("erro HTTP" in m for m in meta["motivos_nao_oficial"]))


if __name__ == "__main__":
    unittest.main()
