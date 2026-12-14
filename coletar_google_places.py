import json
import os
import time
import requests

# Recomendado: defina no terminal antes de rodar:
# PowerShell: $env:GOOGLE_PLACES_API_KEY="SUA_CHAVE_AQUI"
# Linux/Bash: export GOOGLE_PLACES_API_KEY="SUA_CHAVE_AQUI"
API_KEY = os.getenv("GOOGLE_PLACES_API_KEY", "COLE_SUA_API_KEY_AQUI")

URL = "https://places.googleapis.com/v1/places:searchNearby"

# FieldMask otimizado: traz exatamente o necessário para montar o esquema
HEADERS = {
    "Content-Type": "application/json",
    "X-Goog-Api-Key": API_KEY,
    "X-Goog-FieldMask": (
        "places.id,"
        "places.displayName,"
        "places.addressComponents,"
        "places.formattedAddress,"
        "places.rating,"
        "places.userRatingCount,"
        "places.regularOpeningHours.weekdayDescriptions,"
        "places.nationalPhoneNumber,"
        "places.websiteUri"
    ),
}


def gerar_pontos_busca():
    pontos = []

    # 1. Grade ampla cobrindo toda a malha urbana de Uberlândia (~8x9 = 72 pontos)
    lats_geral = [round(-18.985 + i * 0.022, 4) for i in range(8)]
    lngs_geral = [round(-48.355 + j * 0.022, 4) for j in range(9)]
    for lat in lats_geral:
        for lng in lngs_geral:
            pontos.append((lat, lng, 1800.0))

    # 2. Grade densa nos principais corredores automotivos (raio de 450m)
    # Cobre Bairro Brasil, N. Sra. Aparecida, Centro, Santa Mônica, Martins, Tibery e Rondon
    lats_denso = [round(-18.935 + i * 0.0055, 4) for i in range(11)]
    lngs_denso = [round(-48.305 + j * 0.0055, 4) for j in range(13)]
    for lat in lats_denso:
        for lng in lngs_denso:
            pontos.append((lat, lng, 450.0))

    return pontos


def extrair_componentes_endereco(place: dict) -> tuple[str | None, str | None, str, str]:
    rua = None
    numero = None
    bairro = None
    cidade = "Uberlândia"
    estado = "MG"

    for comp in place.get("addressComponents", []):
        tipos = comp.get("types", [])
        texto_longo = comp.get("longText")
        texto_curto = comp.get("shortText")

        if "route" in tipos:
            rua = texto_longo
        elif "street_number" in tipos:
            numero = texto_longo
        elif "sublocality_level_1" in tipos or "sublocality" in tipos:
            bairro = texto_longo
        elif "administrative_area_level_2" in tipos:
            cidade = texto_longo or cidade
        elif "administrative_area_level_1" in tipos:
            estado = texto_curto or estado

    if rua and numero:
        endereco = f"{rua}, {numero}"
    elif rua:
        endereco = rua
    else:
        # Fallback usando o endereço formatado antes do bairro
        formatado = place.get("formattedAddress", "")
        endereco = formatado.split(" - ")[0].strip() if formatado else None

    return endereco, bairro, cidade, estado


def formatar_horarios(place: dict) -> str | None:
    descricoes = place.get("regularOpeningHours", {}).get("weekdayDescriptions", [])
    if not descricoes:
        return None

    abreviacoes = {
        "segunda-feira": "Seg",
        "terça-feira": "Ter",
        "quarta-feira": "Qua",
        "quinta-feira": "Qui",
        "sexta-feira": "Sex",
        "sábado": "Sáb",
        "domingo": "Dom",
    }

    partes = []
    for linha in descricoes:
        for dia_completo, dia_curto in abreviacoes.items():
            if linha.lower().startswith(dia_completo):
                horario = linha.split(":", 1)[1].strip()
                if horario.lower() != "fechado":
                    partes.append(f"{dia_curto}: {horario}")
                break

    return " | ".join(partes) if partes else None


def normalizar_loja(place: dict) -> dict:
    nome = place.get("displayName", {}).get("text")
    endereco, bairro, cidade, estado = extrair_componentes_endereco(place)
    telefone = place.get("nationalPhoneNumber")

    return {
        "nome": nome,
        "endereco": endereco,
        "bairro": bairro,
        "cidade": cidade,
        "siglaEstado": estado,
        "avaliacao": place.get("rating"),
        "totalAvaliacoes": place.get("userRatingCount"),
        "horariosDeFuncionamento": formatar_horarios(place),
        "telefones": [telefone] if telefone else [],
        "site": place.get("websiteUri"),
    }


def main():
    if API_KEY == "COLE_SUA_API_KEY_AQUI":
        print("ERRO: Configure a variável GOOGLE_PLACES_API_KEY ou cole sua chave no script.")
        return

    pontos = gerar_pontos_busca()
    total_pontos = len(pontos)
    lojas_por_id = {}

    print(f"Iniciando varredura em {total_pontos} pontos de Uberlândia...")

    for idx, (lat, lng, raio) in enumerate(pontos, start=1):
        payload = {
            "includedTypes": ["car_dealer"],
            "languageCode": "pt-BR",
            "regionCode": "BR",
            "maxResultCount": 20,
            "locationRestriction": {
                "circle": {
                    "center": {"latitude": lat, "longitude": lng},
                    "radius": raio,
                }
            },
        }

        try:
            resp = requests.post(URL, headers=HEADERS, json=payload, timeout=15)

            if resp.status_code != 200:
                print(f"[{idx}/{total_pontos}] Erro HTTP {resp.status_code}: {resp.text[:500]}")
                if resp.status_code in (400, 401, 403, 404):
                    print("Erro de configuração — interrompendo para não desperdiçar requisições.")
                    break
                continue

            dados = resp.json()
            for place in dados.get("places", []):
                place_id = place.get("id")
                # Filtra para garantir que o endereço pertence a Uberlândia
                if place_id and "Uberlândia" in place.get("formattedAddress", ""):
                    lojas_por_id[place_id] = normalizar_loja(place)

        except requests.RequestException as e:
            print(f"[{idx}/{total_pontos}] Falha na requisição: {e}")

        if idx % 20 == 0 or idx == total_pontos:
            print(f"Progresso: {idx}/{total_pontos} pontos | Lojas únicas encontradas: {len(lojas_por_id)}")

        time.sleep(0.15)

    lista_final = sorted(
        [loja for loja in lojas_por_id.values() if loja.get("nome")],
        key=lambda x: x["nome"].lower(),
    )

    arquivo_saida = "lojas_uberlandia_google_places.json"
    with open(arquivo_saida, "w", encoding="utf-8") as f:
        json.dump(lista_final, f, ensure_ascii=False, indent=2)

    print(f"\nConcluído! {len(lista_final)} lojas únicas salvas em '{arquivo_saida}'.")


if __name__ == "__main__":
    main()
