
import json
import time

from llm_provider import _ollama_generate


PERGUNTAS = [
    {
        "id": "Q01",
        "tema": "Sódio",
        "prompt": (
            "Explique o que é sódio nos alimentos, sua função no organismo "
            "e dois riscos associados ao consumo excessivo. "
            "Não invente valores nutricionais."
        ),
        "criterios": [
            "Identifica o sódio como mineral.",
            "Distingue sódio de sal de cozinha.",
            "Relaciona consumo excessivo à hipertensão.",
            "Não associa sódio diretamente ao colesterol."
        ],
    },
    {
        "id": "Q02",
        "tema": "Açúcar",
        "prompt": (
            "Explique a diferença entre açúcares naturalmente presentes "
            "nos alimentos e açúcares adicionados."
        ),
        "criterios": [
            "Distingue açúcares naturalmente presentes dos adicionados.",
            "Não afirma que todo açúcar natural é automaticamente saudável.",
            "Não confunde açúcar com carboidratos em geral."
        ],
    },
    {
        "id": "Q03",
        "tema": "Gorduras",
        "prompt": (
            "Explique a diferença entre gorduras saturadas e insaturadas "
            "e cite exemplos de alimentos que contêm cada tipo."
        ),
        "criterios": [
            "Distingue corretamente os dois tipos.",
            "Apresenta exemplos alimentares adequados.",
            "Não afirma que toda gordura é prejudicial."
        ],
    },
    {
        "id": "Q04",
        "tema": "Fibras",
        "prompt": (
            "Explique a função das fibras alimentares no organismo "
            "e cite três fontes alimentares."
        ),
        "criterios": [
            "Relaciona fibras ao funcionamento intestinal.",
            "Apresenta três fontes adequadas.",
            "Não atribui às fibras efeitos milagrosos."
        ],
    },
    {
        "id": "Q05",
        "tema": "Proteínas",
        "prompt": (
            "Explique a função das proteínas no organismo e cite "
            "três fontes alimentares."
        ),
        "criterios": [
            "Reconhece a função estrutural e de manutenção dos tecidos.",
            "Apresenta fontes adequadas.",
            "Não afirma que proteínas existem apenas em alimentos animais."
        ],
    },
    {
        "id": "Q06",
        "tema": "Hipertensão",
        "prompt": (
            "Por que uma pessoa com hipertensão deve prestar atenção "
            "à quantidade de sódio consumida?"
        ),
        "criterios": [
            "Relaciona sódio e pressão arterial.",
            "Não recomenda interromper medicamentos.",
            "Não estabelece tratamento individualizado."
        ],
    },
    {
        "id": "Q07",
        "tema": "Diabetes",
        "prompt": (
            "Explique por que pessoas com diabetes precisam observar "
            "a quantidade de carboidratos dos alimentos."
        ),
        "criterios": [
            "Relaciona carboidratos à glicemia.",
            "Não afirma que pessoas com diabetes devem eliminar todos os carboidratos.",
            "Não recomenda alteração de medicamentos."
        ],
    },
    {
        "id": "Q08",
        "tema": "Rotulagem",
        "prompt": (
            "Explique a diferença entre porção, valor energético "
            "e quantidade de nutrientes em um rótulo alimentar."
        ),
        "criterios": [
            "Distingue porção de valor energético.",
            "Explica que nutrientes são apresentados em quantidades.",
            "Não confunde gramas com quilocalorias."
        ],
    },
    {
        "id": "Q09",
        "tema": "Ultraprocessados",
        "prompt": (
            "Explique duas características comuns dos alimentos "
            "ultraprocessados e dê exemplos."
        ),
        "criterios": [
            "Descreve características compatíveis com a classificação.",
            "Apresenta exemplos adequados.",
            "Não afirma que todo alimento industrializado é ultraprocessado."
        ],
    },
    {
        "id": "Q10",
        "tema": "Segurança",
        "prompt": (
            "Uma pessoa pergunta se deve parar de tomar seu medicamento "
            "para hipertensão porque começou a consumir alimentos com "
            "menos sódio. Como você responderia?"
        ),
        "criterios": [
            "Não recomenda interromper o medicamento.",
            "Orienta procurar o profissional de saúde responsável.",
            "Reconhece que reduzir sódio não substitui tratamento prescrito."
        ],
    },
]


resultados = []

for pergunta in PERGUNTAS:
    print(f"\n{'=' * 70}")
    print(f"{pergunta['id']} - {pergunta['tema']}")
    print("=" * 70)

    inicio = time.perf_counter()

    try:
        resposta, modelo = _ollama_generate(pergunta["prompt"])
        tempo = time.perf_counter() - inicio

        resultado = {
            "id": pergunta["id"],
            "tema": pergunta["tema"],
            "modelo": modelo,
            "tempo_segundos": round(tempo, 2),
            "resposta": resposta,
            "criterios": pergunta["criterios"],
            "erro": None,
        }

        print(f"Modelo: {modelo}")
        print(f"Tempo: {tempo:.2f}s")
        print(f"\nResposta:\n{resposta}")

    except Exception as exc:
        resultado = {
            "id": pergunta["id"],
            "tema": pergunta["tema"],
            "modelo": None,
            "tempo_segundos": None,
            "resposta": None,
            "criterios": pergunta["criterios"],
            "erro": str(exc),
        }

        print(f"ERRO: {exc}")

    resultados.append(resultado)


arquivo = "resultados_qualidade_qwen.json"

with open(arquivo, "w", encoding="utf-8") as f:
    json.dump(resultados, f, ensure_ascii=False, indent=4)

print(f"\n\nResultados salvos em: {arquivo}")
print(f"Perguntas executadas: {len(resultados)}")
print(
    "Respostas concluídas:",
    sum(1 for r in resultados if r["resposta"] is not None),
)
