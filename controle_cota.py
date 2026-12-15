"""
Controle de cota mensal para a Google Places API.

Guarda num arquivo JSON quantas chamadas foram feitas em cada mês, separadas
por SKU (tipo de cobrança). Antes de cada requisição, chame `cota.pode_chamar()`;
se o limite do mês já foi atingido, ela retorna False e o script deve parar.

A cota grátis do Google zera no dia 1º à meia-noite no horário do Pacífico (EUA).
Aqui usamos UTC-8 fixo: no horário de verão americano isso vira o mês 1 hora
DEPOIS do Google, ou seja, sempre do lado seguro.
"""

import json
import os
from datetime import datetime, timedelta, timezone

FUSO_GOOGLE = timezone(timedelta(hours=-8))


class ControleCota:
    def __init__(self, sku: str, limite_mensal: int, arquivo: str = "uso_places_api.json"):
        self.sku = sku
        self.limite = limite_mensal
        self.arquivo = arquivo
        self.dados = self._carregar()

    def _mes_atual(self) -> str:
        return datetime.now(FUSO_GOOGLE).strftime("%Y-%m")

    def _carregar(self) -> dict:
        if os.path.exists(self.arquivo):
            with open(self.arquivo, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _salvar(self) -> None:
        with open(self.arquivo, "w", encoding="utf-8") as f:
            json.dump(self.dados, f, ensure_ascii=False, indent=2)

    def usadas(self) -> int:
        return self.dados.get(self._mes_atual(), {}).get(self.sku, 0)

    def restantes(self) -> int:
        return max(self.limite - self.usadas(), 0)

    def pode_chamar(self) -> bool:
        return self.usadas() < self.limite

    def registrar(self) -> None:
        """Chame logo DEPOIS de cada requisição (mesmo se ela der erro)."""
        mes = self._mes_atual()
        self.dados.setdefault(mes, {})
        self.dados[mes][self.sku] = self.dados[mes].get(self.sku, 0) + 1
        self._salvar()  # salva a cada chamada: se o script cair, a contagem não se perde

    def resumo(self) -> str:
        return f"{self.sku}: {self.usadas()}/{self.limite} chamadas usadas em {self._mes_atual()}"
