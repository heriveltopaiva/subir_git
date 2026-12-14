import json
import unicodedata
import re
from pathlib import Path

# Coloque aqui os nomes dos arquivos JSON que estão na sua pasta
arquivos = [
    "lojas_veiculos_av_joao_pinheiro_uberlandia.json",
    "lojas_veiculos_av_brasil_e_mato_grosso_uberlandia.json",
    "lojas_veiculos_uberlandia_novas.json",
    "lojas_uberlandia_osm.json",
]

def normalizar_texto(texto: str) -> str:
    if not texto:
        return ""
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("utf-8")
    texto = texto.lower().strip()
    # Remove termos genéricos para comparar melhor nomes parecidos
    texto = re.sub(r"\b(veiculos|multimarcas|automoveis|motors|seminovos|ltda|me|udi|uberlandia)\b", "", texto)
    texto = re.sub(r"[^a-z0-9]", "", texto)
    return texto

def pontuacao_completude(loja: dict) -> int:
    """Dá nota maior para o registro que tiver mais campos preenchidos."""
    pontos = 0
    if loja.get("endereco"): pontos += 2
    if loja.get("bairro"): pontos += 1
    if loja.get("avaliacao") is not None: pontos += 3
    if loja.get("horariosDeFuncionamento"): pontos += 2
    if loja.get("telefones"): pontos += 2
    if loja.get("site"): pontos += 2
    return pontos

base_unificada = {}

for nome_arquivo in arquivos:
    caminho = Path(nome_arquivo)
    if not caminho.exists():
        print(f"Aviso: {nome_arquivo} não encontrado, pulando...")
        continue

    with open(caminho, "r", encoding="utf-8") as f:
        lista = json.load(f)

    for loja in lista:
        chave = normalizar_texto(loja.get("nome", ""))
        if not chave:
            continue

        # Remove a chave 'avenida' caso exista em algum arquivo para manter o padrão limpo
        loja_limpa = {
            "nome": loja.get("nome"),
            "endereco": loja.get("endereco"),
            "bairro": loja.get("bairro"),
            "cidade": loja.get("cidade", "Uberlândia"),
            "siglaEstado": loja.get("siglaEstado", "MG"),
            "avaliacao": loja.get("avaliacao"),
            "totalAvaliacoes": loja.get("totalAvaliacoes"),
            "horariosDeFuncionamento": loja.get("horariosDeFuncionamento"),
            "telefones": loja.get("telefones", []),
            "site": loja.get("site"),
        }

        if chave not in base_unificada:
            base_unificada[chave] = loja_limpa
        else:
            # Se já existir, mantém o mais completo e mescla telefones/site que faltarem
            atual = base_unificada[chave]
            melhor = loja_limpa if pontuacao_completude(loja_limpa) > pontuacao_completude(atual) else atual
            outro = atual if melhor is loja_limpa else loja_limpa

            if not melhor.get("site") and outro.get("site"):
                melhor["site"] = outro["site"]
            if not melhor.get("endereco") and outro.get("endereco"):
                melhor["endereco"] = outro["endereco"]
            if not melhor.get("bairro") and outro.get("bairro"):
                melhor["bairro"] = outro["bairro"]

            tels = list(dict.fromkeys((melhor.get("telefones") or []) + (outro.get("telefones") or [])))
            melhor["telefones"] = tels
            base_unificada[chave] = melhor

resultado = sorted(base_unificada.values(), key=lambda x: x["nome"].lower())

with open("lojas_uberlandia_consolidado.json", "w", encoding="utf-8") as f:
    json.dump(resultado, f, ensure_ascii=False, indent=2)

print(f"Base consolidada salva com {len(resultado)} lojas únicas em lojas_uberlandia_consolidado.json!")
