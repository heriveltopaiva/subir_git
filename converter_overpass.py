import json
import re

with open("export.geojson", "r", encoding="utf-8") as f:
    dados_geojson = json.load(f)

lojas_formatadas = []

for item in dados_geojson.get("features", []):
    tags = item.get("properties", {})
    
    nome = tags.get("name")
    if not nome:
        continue

    rua = tags.get("addr:street", "").strip()
    numero = tags.get("addr:housenumber", "").strip()
    if rua and numero:
        endereco = f"{rua}, {numero}"
    elif rua:
        endereco = rua
    else:
        endereco = None

    bairro = tags.get("addr:suburb") or tags.get("addr:neighbourhood")
    horarios = tags.get("opening_hours")

    tel_bruto = (
        tags.get("phone")
        or tags.get("contact:phone")
        or tags.get("contact:whatsapp")
        or ""
    )
    telefones = [t.strip() for t in re.split(r"[;/]", tel_bruto) if t.strip()]

    site = (
        tags.get("website")
        or tags.get("contact:website")
        or tags.get("url")
        or tags.get("contact:instagram")
    )

    lojas_formatadas.append({
        "nome": nome,
        "endereco": endereco,
        "bairro": bairro,
        "cidade": tags.get("addr:city", "Uberlândia"),
        "siglaEstado": tags.get("addr:state", "MG"),
        "avaliacao": None,
        "totalAvaliacoes": None,
        "horariosDeFuncionamento": horarios,
        "telefones": telefones,
        "site": site
    })

with open("lojas_uberlandia_osm.json", "w", encoding="utf-8") as f:
    json.dump(lojas_formatadas, f, ensure_ascii=False, indent=2)

print(f"Concluído! {len(lojas_formatadas)} lojas convertidas para lojas_uberlandia_osm.json")
