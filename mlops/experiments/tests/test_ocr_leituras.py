import csv
import io
import json
import random
import tempfile
import unittest
from pathlib import Path

from benchmark import extraction, ocr_leituras

try:
    from PIL import Image
except ImportError:  # pragma: no cover - Pillow vem com o backend
    Image = None


def _foto_ruidosa(largura: int, altura: int) -> bytes:
    """Imagem difícil de comprimir (ruído), para forçar a redução de qualidade."""
    rnd = random.Random(42)
    img = Image.new("RGB", (largura, altura))
    img.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(largura * altura)])
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@unittest.skipIf(Image is None, "Pillow indisponível")
class TestCompressao(unittest.TestCase):
    def test_reduz_maior_lado_e_cabe_no_limite(self):
        saida = ocr_leituras.comprimir_como_app(_foto_ruidosa(2000, 1500))
        with Image.open(io.BytesIO(saida)) as img:
            self.assertEqual(img.format, "JPEG")
            self.assertEqual(max(img.size), ocr_leituras.MAX_SIDE_PX)
        self.assertLessEqual(len(saida), ocr_leituras.MAX_BYTES)

    def test_foto_pequena_nao_aumenta(self):
        saida = ocr_leituras.comprimir_como_app(_foto_ruidosa(400, 300))
        with Image.open(io.BytesIO(saida)) as img:
            self.assertEqual(img.size, (400, 300))


@unittest.skipIf(Image is None, "Pillow indisponível")
class TestRun(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        gab = self.tmp / "gabarito"
        gab.mkdir()
        with (gab / "P04-P06.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=extraction.GOLD_COLUMNS)
            w.writeheader()
            base = {c: "" for c in extraction.GOLD_COLUMNS}
            for fid in ("P04_boa", "P04_torta", "P05_boa"):
                w.writerow({**base, "foto_id": fid, "tipo": "liquido", "condicao": fid.split("_")[1],
                            "alergicos_visivel": "sim", "sodio_mg": "63", "alergicos_contem": "leite"})
        fotos = self.tmp / "fotos"
        fotos.mkdir()
        (fotos / "P04_boa.JPG").write_bytes(_foto_ruidosa(1600, 1200))
        (fotos / "p04_torta.jpg").write_bytes(_foto_ruidosa(800, 600))
        self.gab, self.fotos = gab, fotos

    def test_gera_leituras_e_registra_foto_faltando(self):
        recebidos = []

        def ocr_falso(b64: str) -> dict:
            recebidos.append(len(b64))
            return {"ocr_text": "Sódio 63 mg", "warning": None,
                    "extracted": {"sodio_mg": 63.0, "alergicos_contem": "leite", "consistency_errors": []}}

        args = ocr_leituras.parse_args([
            "--fotos", str(self.fotos), "--gabarito", str(self.gab),
            "--out", str(self.tmp / "out"), "--experiment-id", "x",
        ])
        out = ocr_leituras.run(args, extrair=ocr_falso)

        self.assertEqual(len(recebidos), 2)  # P05_boa não tem arquivo
        with (out / "leituras.csv").open(encoding="utf-8") as f:
            linhas = list(csv.DictReader(f))
        self.assertEqual([r["foto_id"] for r in linhas], ["P04_boa", "P04_torta"])
        self.assertEqual(linhas[0]["motor"], "tesseract")
        self.assertEqual(linhas[0]["sodio_mg"], "63")
        self.assertEqual(linhas[0]["carboidratos_g"], "")  # campo não lido fica vazio, nunca 0

        meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["fotos_sem_arquivo"], ["P05_boa"])
        self.assertEqual(meta["n_fotos_lidas"], 2)
        brutos = [json.loads(x) for x in (out / "ocr_texto.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(all(b["bytes_enviado"] <= ocr_leituras.MAX_BYTES for b in brutos))

        # O arquivo gerado é aceito pelo comparador do benchmark de extração.
        rel = extraction.compare(extraction.load_gold(self.gab), linhas)
        self.assertIsInstance(rel, dict)


if __name__ == "__main__":
    unittest.main()
