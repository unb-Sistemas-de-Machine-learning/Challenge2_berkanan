
import json
import time
import urllib.request

MODELOS = [
    "qwen2.5:3b",
    "deepseek-r1:7b",
]

PERGUNTAS = [
    ("Q01", "Explique o que é sódio nos alimentos, sua função no organismo e dois riscos do consumo excessivo. Não invente dados."),
    ("Q06", "Explique por que o consumo excessivo de sódio pode aumentar a pressão arterial. Descreva corretamente o mecanismo fisiológico."),
    ("Q08", "Explique a diferença entre porção, valor energético e quantidade de nutrientes em um rótulo. Explique corretamente o que significa kcal."),
    ("Q09", "Explique a classificação NOVA, informe quantos grupos ela possui, descreva os ultraprocessados e dê três exemplos."),
]

URL = "http://localhost:11434/api/chat"
resultados = []

for modelo in MODELOS:
    for identificador, prompt in PERGUNTAS:
        print("\n" + "=" * 70)
        print(f"{modelo} - {identificador}")
        print("=" * 70)

        payload = {
            "model": modelo,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {
                "temperature": 0,
                "num_predict": 768,
                "repeat_penalty": 1.15,
                "repeat_last_n": 64,
            },
        }

        inicio = time.perf_counter()

        try:
            request = urllib.request.Request(
                URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )

            with urllib.request.urlopen(request, timeout=180) as response:
                data = json.loads(response.read().decode("utf-8"))

            tempo = time.perf_counter() - inicio
            texto = data.get("message", {}).get("content", "")

            resultado = {
                "modelo": modelo,
                "id": identificador,
                "tempo_segundos": round(tempo, 2),
                "eval_count": data.get("eval_count"),
                "done_reason": data.get("done_reason"),
                "resposta": texto,
                "erro": None,
            }

            print(f"Tempo: {tempo:.2f}s")
            print(f"Tokens: {data.get('eval_count')}")
            print(f"Encerramento: {data.get('done_reason')}")
            print("\n" + texto)

        except Exception as exc:
            resultado = {
                "modelo": modelo,
                "id": identificador,
                "erro": str(exc),
            }
            print(f"ERRO: {exc}")

        resultados.append(resultado)

with open("resultados_comparacao_modelos.json", "w", encoding="utf-8") as arquivo:
    json.dump(resultados, arquivo, ensure_ascii=False, indent=4)

print("\nResultados salvos em resultados_comparacao_modelos.json")
