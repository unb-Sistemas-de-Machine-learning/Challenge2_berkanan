"""Divide a correção dos benchmarks entre corretores, às cegas, e junta de volta.

`dividir`: junta as planilhas `correcao.csv` de uma ou mais rodadas (ex.: verificador e LLM puro),
distribui as perguntas entre os corretores (cada um recebe todas as versões das mesmas perguntas,
para manter o critério) e grava uma planilha por corretor **sem a configuração e o modo**, em ordem
embaralhada. Assim ninguém sabe se a resposta veio de A, B, C ou do LLM puro.

`juntar`: lê as planilhas corrigidas e devolve as notas às linhas originais, gravando
`correcao_corrigida.csv` em cada rodada, pronta para `benchmark.metrics`.

Uso (de dentro de mlops/experiments):
    python -m benchmark.dividir_correcao dividir results/verificador_X results/rag_vs_llm_puro_X \
        --corretores Gustavo Joao Davi Carlos Caio --out results/correcao_X
    python -m benchmark.dividir_correcao juntar results/correcao_X \
        results/verificador_X results/rag_vs_llm_puro_X
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from pathlib import Path

NOTAS = ["correct", "claims_total", "claims_supported", "refused"]
COLUNAS_CORRETOR = [
    "id_correcao", "question_id", "pergunta", "gabarito", "comportamento_esperado",
    "resposta", "fontes", "trechos", *NOTAS, "observacao",
]
CHAVE = "chave.json"
MAX_TRECHO = 700


def _trechos(rodada: Path) -> list[str]:
    """Texto dos trechos citados em cada resposta (mesma ordem de correcao.csv), para julgar a fidelidade."""
    bruto = rodada / "respostas.jsonl"
    if not bruto.exists():
        return []
    saida = []
    for linha in bruto.read_text(encoding="utf-8").splitlines():
        resp = (json.loads(linha).get("response") or {})
        partes = [
            f"[{s.get('source_title') or s.get('source', '')}] {(s.get('text') or '')[:MAX_TRECHO]}"
            for s in resp.get("matched_sources", [])
        ]
        saida.append("\n---\n".join(partes))
    return saida


def _ler(path: Path) -> list[dict]:
    texto = path.read_text(encoding="utf-8-sig")
    delim = ";" if ";" in texto.splitlines()[0] else ","
    return list(csv.DictReader(texto.splitlines(), delimiter=delim))


def _gravar(path: Path, linhas: list[dict], colunas: list[str], delim: str = ",") -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colunas, delimiter=delim, extrasaction="ignore")
        w.writeheader()
        w.writerows(linhas)


def dividir(
    rodadas: list[Path], corretores: list[str], out: Path, semente: int = 7,
    excluir_configs: tuple[str, ...] = (),
) -> dict[str, int]:
    out.mkdir(parents=True, exist_ok=False)
    linhas, chave = [], {}
    for rodada in rodadas:
        trechos = _trechos(rodada)
        for i, r in enumerate(_ler(rodada / "correcao.csv")):
            if r.get("config", "").strip().upper() in {c.upper() for c in excluir_configs}:
                continue  # fora da correção (ex.: C, decidido pela latência)
            cid = f"R{len(chave) + 1:04d}"
            chave[cid] = {"rodada": rodada.name, "linha": i}
            linhas.append({**r, "id_correcao": cid, "trechos": trechos[i] if i < len(trechos) else ""})

    perguntas = sorted({r["question_id"] for r in linhas})
    rnd = random.Random(semente)
    rnd.shuffle(perguntas)
    dono = {q: corretores[i % len(corretores)] for i, q in enumerate(perguntas)}

    contagem = {}
    for nome in corretores:
        minhas = [r for r in linhas if dono[r["question_id"]] == nome]
        rnd.shuffle(minhas)
        for r in minhas:
            r["observacao"] = r.get("observacao", "")
        _gravar(out / f"correcao_{nome}.csv", minhas, COLUNAS_CORRETOR, delim=";")
        contagem[nome] = len(minhas)
    (out / CHAVE).write_text(json.dumps(chave, ensure_ascii=False, indent=1), encoding="utf-8")
    return contagem


def juntar(pasta: Path, rodadas: list[Path]) -> dict[str, int]:
    chave = json.loads((pasta / CHAVE).read_text(encoding="utf-8"))
    notas = {}
    for planilha in sorted(pasta.glob("correcao_*.csv")):
        for r in _ler(planilha):
            notas[r["id_correcao"]] = {k: (r.get(k) or "").strip() for k in [*NOTAS, "observacao"]}

    resumo = {}
    for rodada in rodadas:
        originais = _ler(rodada / "correcao.csv")
        colunas = list(originais[0].keys())
        for cid, onde in chave.items():
            if onde["rodada"] == rodada.name and cid in notas:
                alvo = originais[onde["linha"]]
                for k in NOTAS:
                    alvo[k] = notas[cid][k]
                if notas[cid]["observacao"]:
                    alvo["observacao"] = notas[cid]["observacao"]
        _gravar(rodada / "correcao_corrigida.csv", originais, colunas)
        resumo[rodada.name] = sum(1 for r in originais if r.get("correct", "").strip() != "")
    return resumo


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dividir")
    d.add_argument("rodadas", nargs="+", type=Path)
    d.add_argument("--corretores", nargs="+", required=True)
    d.add_argument("--out", type=Path, required=True)
    d.add_argument("--semente", type=int, default=7)
    d.add_argument("--excluir-configs", nargs="*", default=[], help="Configs que não serão corrigidas (ex.: C)")
    j = sub.add_parser("juntar")
    j.add_argument("pasta", type=Path)
    j.add_argument("rodadas", nargs="+", type=Path)
    a = p.parse_args(argv)
    if a.cmd == "dividir":
        print(json.dumps(dividir(a.rodadas, a.corretores, a.out, a.semente, tuple(a.excluir_configs)), ensure_ascii=False))
    else:
        print(json.dumps(juntar(a.pasta, a.rodadas), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
