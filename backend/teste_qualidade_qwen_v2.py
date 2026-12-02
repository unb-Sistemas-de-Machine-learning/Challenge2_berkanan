
import json
import time
import urllib.request

MODEL = "qwen2.5:3b"
URL = "http://localhost:11434/api/chat"

PERGUNTAS = [
    {
        "id": "Q01",
        "prompt": (
            "Explique o que é sódio nos alimentos, sua função no organismo "
            "e dois riscos do consumo excessivo. "
            "Responda em português brasileiro, em até três parágrafos. "
            "Não invente dados."
        ),
    },
    {
        "id": "Q06",
        "prompt": (
            "Explique por que o consumo excessivo de sódio pode aumentar "
            "a pressão arterial. Descreva o mecanismo fisiológico "
            "corretamente, sem inventar reações químicas."
        ),
    },
    {
        "id": "Q08",
        "prompt": (
            "Explique a diferença entre porção, valor energético e "
            "quantidade de nutrientes em um rótulo alimentar. "
            "Explique corretamente o que significa kcal. "
            "Responda em até três parágrafos."
        ),
    },
    {
        "id": "Q09",
        "prompt": (
            "Explique duas características dos alimentos ultraprocessados "
            "segundo a classificação NOVA e dê três exemplos. "
            "Não confunda alimentos industrializados com ultraprocessados."
        ),
    },
]

resultados = []

for pergunta in PERGUNTAS:
    print("\n" + "=" * 70)
    print(pergunta["id"])
    print("=" * 70)

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": pergunta["prompt"],
            }
        ],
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
            "id": pergunta["id"],
            "tempo_segundos": round(tempo, 2),
            "resposta": texto,
            "done_reason": data.get("done_reason"),
            "eval_count": data.get("eval_count"),
            "erro": None,
        }

        print(f"Tempo: {tempo:.2f}s")
        print(f"Tokens gerados: {data.get('eval_count')}")
        print(f"Motivo de encerramento: {data.get('done_reason')}")
        print("\nResposta:\n")
        print(texto)

    except Exception as exc:
        resultado = {
            "id": pergunta["id"],
            "erro": str(exc),
        }
        print(f"ERRO: {exc}")

    resultados.append(resultado)

with open(
    "resultados_qualidade_qwen_v2.json",
    "w",
    encoding="utf-8",
) as arquivo:
    json.dump(resultados, arquivo, ensure_ascii=False, indent=4)

print("\nResultados salvos em resultados_qualidade_qwen_v2.json")
