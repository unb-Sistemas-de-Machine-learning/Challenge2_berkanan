"""Gera as leituras do OCR para o benchmark de extração (#18, #24).

Para cada foto que tem gabarito, faz o mesmo caminho da API:
1. comprime como o app (maior lado ~1280 px, JPEG, até ~300 KB; ADR-002);
2. passa pela mesma função do backend (`ocr_extraction.extract_from_image_base64`, Tesseract);
3. grava a linha no formato de `testset/leituras_modelo.csv`.

O resultado é comparado com o gabarito por `benchmark.extraction`. Roda onde o Tesseract
estiver instalado (a imagem do backend já tem `tesseract-ocr-por`).

Uso (de dentro de mlops/experiments):
    python -m benchmark.ocr_leituras --fotos <pasta com P04_boa.jpg...> \
        --gabarito testset/gabarito_fotos/
    python -m benchmark.extraction testset/gabarito_fotos/ results/ocr_<data>/leituras.csv

Saída em results/ocr_<data>/:
    leituras.csv   uma linha por foto (motor, foto_id, tempo_ms, campos, alergênicos)
    ocr_texto.jsonl  texto bruto do OCR e aviso de cada foto, para análise dos erros
    run.json       commit, motor, idioma, parâmetros de compressão e fotos sem arquivo
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from benchmark import extraction
from benchmark.run import git_commit

ROOT = Path(__file__).resolve().parents[3]
EXPERIMENTOS = Path(__file__).resolve().parents[1]

# Mesmos parâmetros do app (ADR-002, frontend/README.md, issue #93)
MAX_SIDE_PX = 1280
MAX_BYTES = 300 * 1024
QUALIDADES = (90, 85, 80, 75, 70, 65, 60, 55, 50, 45, 40)
EXTENSOES = (".jpg", ".jpeg", ".png", ".webp")

Extractor = Callable[[str], dict[str, Any]]


def comprimir_como_app(dados: bytes, max_side: int = MAX_SIDE_PX, max_bytes: int = MAX_BYTES) -> bytes:
    """Redimensiona para o maior lado <= max_side e salva em JPEG, baixando a qualidade até caber."""
    from PIL import Image, ImageOps

    with Image.open(io.BytesIO(dados)) as aberta:
        img = ImageOps.exif_transpose(aberta).convert("RGB")
    img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    saida = b""
    for qualidade in QUALIDADES:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=qualidade, optimize=True)
        saida = buf.getvalue()
        if len(saida) <= max_bytes:
            break
    return saida


def localizar_fotos(pasta: Path, foto_ids: list[str]) -> tuple[dict[str, Path], list[str]]:
    """Casa cada foto_id do gabarito com um arquivo da pasta (nome sem extensão, sem diferenciar maiúsculas)."""
    por_nome = {
        p.stem.lower(): p for p in pasta.rglob("*") if p.is_file() and p.suffix.lower() in EXTENSOES
    }
    achadas, faltando = {}, []
    for fid in foto_ids:
        caminho = por_nome.get(fid.lower())
        if caminho is None:
            faltando.append(fid)
        else:
            achadas[fid] = caminho
    return achadas, faltando


def _extractor_backend() -> Extractor:
    sys.path.insert(0, str(ROOT / "backend"))
    from ocr_extraction import extract_from_image_base64  # noqa: E402

    return extract_from_image_base64


def gerar_leituras(
    fotos: dict[str, Path], extrair: Extractor, motor: str = "tesseract", comprimir: bool = True,
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    sys.path.insert(0, str(ROOT / "backend"))
    from ocr_extraction import build_leitura_csv_row  # noqa: E402

    linhas, brutos = [], []
    for fid, caminho in sorted(fotos.items()):
        dados = caminho.read_bytes()
        enviado = comprimir_como_app(dados) if comprimir else dados
        b64 = base64.b64encode(enviado).decode("ascii")
        inicio = time.perf_counter()
        resultado = extrair(b64)
        tempo_ms = (time.perf_counter() - inicio) * 1000
        extraido = resultado.get("extracted") or {}
        linhas.append(build_leitura_csv_row(motor, fid, tempo_ms, extraido))
        brutos.append({
            "foto_id": fid, "arquivo": caminho.name, "bytes_original": len(dados),
            "bytes_enviado": len(enviado), "tempo_ms": round(tempo_ms),
            "aviso": resultado.get("warning"), "ocr_texto": resultado.get("ocr_text", ""),
            "inconsistencias": extraido.get("consistency_errors", []),
        })
        print(f"[OK] {fid}: {round(tempo_ms)} ms, {len(enviado) // 1024} KB enviados")
    return linhas, brutos


def run(args: argparse.Namespace, extrair: Extractor | None = None) -> Path:
    gold = extraction.load_gold(args.gabarito)
    problemas = extraction.validate_gold(gold)
    if problemas:
        raise SystemExit("Gabarito inválido:\n" + "\n".join(problemas))
    foto_ids = [r["foto_id"] for r in gold]
    fotos, faltando = localizar_fotos(Path(args.fotos), foto_ids)
    if not fotos:
        raise SystemExit(f"Nenhuma foto do gabarito encontrada em {args.fotos}.")

    out = Path(args.out) / (args.experiment_id or f"ocr_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}")
    out.mkdir(parents=True, exist_ok=False)

    linhas, brutos = gerar_leituras(fotos, extrair or _extractor_backend(), args.motor, not args.sem_compressao)

    sys.path.insert(0, str(ROOT / "backend"))
    from ocr_extraction import write_leituras_csv  # noqa: E402

    write_leituras_csv(linhas, out / "leituras.csv")
    with (out / "ocr_texto.jsonl").open("w", encoding="utf-8") as f:
        for b in brutos:
            f.write(json.dumps(b, ensure_ascii=False) + "\n")
    meta = {
        "experimento": out.name,
        "data_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": git_commit(),
        "motor": args.motor,
        "tesseract_lang": os.environ.get("TESSERACT_LANG", "por+eng"),
        "compressao": None if args.sem_compressao else {"max_lado_px": MAX_SIDE_PX, "max_bytes": MAX_BYTES},
        "gabarito": str(args.gabarito),
        "n_fotos_gabarito": len(foto_ids),
        "n_fotos_lidas": len(fotos),
        "fotos_sem_arquivo": faltando,
    }
    (out / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if faltando:
        print(f"[AVISO] {len(faltando)} foto(s) do gabarito sem arquivo: {', '.join(faltando)}")
    print(f"[OK] Leituras em {out / 'leituras.csv'}")
    print(f"Compare com: python -m benchmark.extraction {args.gabarito} {out / 'leituras.csv'}")
    return out


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fotos", required=True, help="Pasta com as fotos (nome do arquivo = foto_id)")
    p.add_argument("--gabarito", default=str(EXPERIMENTOS / "testset" / "gabarito_fotos"))
    p.add_argument("--motor", default="tesseract")
    p.add_argument("--sem-compressao", action="store_true", help="Envia a foto original (só para comparação)")
    p.add_argument("--out", default=str(EXPERIMENTOS / "results"))
    p.add_argument("--experiment-id")
    return p.parse_args(argv)


if __name__ == "__main__":
    run(parse_args(sys.argv[1:]))
