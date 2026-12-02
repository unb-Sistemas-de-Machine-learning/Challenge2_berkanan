import json
import urllib.request

perguntas = [
    "Explique o que é sódio nos alimentos, sem mencionar potássio.",
    "Qual é a diferença entre sódio e açúcar?",
    "Por que o consumo excessivo de sódio pode ser prejudicial à saúde?"
]

for pergunta in perguntas:
    dados = {
        "model": "qwen2.5:3b",
        "messages": [
            {
                "role": "user",
                "content": (
                    "Responda em português brasileiro, com clareza "
                    "e em até 3 frases: " + pergunta
                )
            }
        ],
        "stream": False,
        "options": {"temperature": 0}
    }

    requisicao = urllib.request.Request(
        "http://host.docker.internal:11434/api/chat",
        data=json.dumps(dados).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(requisicao, timeout=180) as resposta:
        resultado = json.loads(resposta.read().decode("utf-8"))

    print("\nPERGUNTA:", pergunta)
    print("RESPOSTA:", resultado["message"]["content"])
    print("-" * 70)
