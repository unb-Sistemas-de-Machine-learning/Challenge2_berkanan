import csv
import json
import tempfile
import unittest
from pathlib import Path

from benchmark import dividir_correcao as dc
from benchmark.run import GRADING_COLUMNS


def _rodada(base: Path, nome: str, configs: list[str], perguntas: list[str]) -> Path:
    pasta = base / nome
    pasta.mkdir()
    with (pasta / "correcao.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=GRADING_COLUMNS)
        w.writeheader()
        for c in configs:
            for q in perguntas:
                w.writerow({k: "" for k in GRADING_COLUMNS} | {
                    "config": c, "modo": "llm_puro" if "LLM" in c else "rag", "rep": "1",
                    "question_id": q, "category": q[0], "pergunta": f"P {q}", "resposta": f"{c}-{q}",
                })
    return pasta


class TestDividirJuntar(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        perguntas = ["A01", "A02", "B01", "G01", "D01"]
        self.r1 = _rodada(self.tmp, "verificador_x", ["A", "B", "C"], perguntas)
        self.r2 = _rodada(self.tmp, "rag_vs_llm_puro_x", ["A-LLM_PURO"], perguntas)
        self.out = self.tmp / "correcao_x"

    def test_divide_as_cegas_e_junta_de_volta(self):
        contagem = dc.dividir([self.r1, self.r2], ["Ana", "Bia"], self.out)
        self.assertEqual(sum(contagem.values()), 20)

        planilhas = sorted(self.out.glob("correcao_*.csv"))
        self.assertEqual(len(planilhas), 2)
        perguntas_por = []
        for p in planilhas:
            linhas = dc._ler(p)
            self.assertNotIn("config", linhas[0])  # às cegas
            self.assertNotIn("modo", linhas[0])
            qs = {r["question_id"] for r in linhas}
            perguntas_por.append(qs)
            # cada corretor recebe as 4 versões de cada pergunta sua
            self.assertEqual(len(linhas), 4 * len(qs))
        self.assertFalse(perguntas_por[0] & perguntas_por[1])

        # corrige: acerto 1 só nas respostas da config. C (identificada pelo texto da resposta)
        for p in planilhas:
            linhas = dc._ler(p)
            for r in linhas:
                r["correct"] = "1" if r["resposta"].startswith("C-") else "0"
            dc._gravar(p, linhas, dc.COLUNAS_CORRETOR, delim=";")

        resumo = dc.juntar(self.out, [self.r1, self.r2])
        self.assertEqual(resumo, {"verificador_x": 15, "rag_vs_llm_puro_x": 5})
        corrigido = dc._ler(self.r1 / "correcao_corrigida.csv")
        for r in corrigido:
            self.assertEqual(r["correct"], "1" if r["config"] == "C" else "0")
        self.assertTrue(json.loads((self.out / dc.CHAVE).read_text(encoding="utf-8")))

    def test_exclui_configs(self):
        contagem = dc.dividir([self.r1, self.r2], ["Ana"], self.out, excluir_configs=("C",))
        self.assertEqual(contagem["Ana"], 15)  # A, B e A-LLM_PURO de 5 perguntas
        respostas = {r["resposta"].split("-")[0] for r in dc._ler(self.out / "correcao_Ana.csv")}
        self.assertNotIn("C", respostas)


if __name__ == "__main__":
    unittest.main()
