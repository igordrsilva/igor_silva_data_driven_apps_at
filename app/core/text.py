"""Sumarização e narração de partidas com LLM."""
import pandas as pd

from . import analysis
from .llm import generate

ESTILOS = {
    "formal": "formal, técnico e objetivo, como um boletim oficial",
    "humoristico": "humorístico, descontraído e criativo, com piadas leves",
    "tecnico": "técnico, com análise detalhada dos lances (cite xG quando houver)",
}


def match_facts(match_id: int) -> str:
    """Eventos principais da partida em texto simples. É a base dos prompts do LLM."""
    placar = analysis.score(match_id)
    casa, fora = placar["home"], placar["away"]

    linhas = [f"Placar: {casa} {placar['goals'][casa]} x {placar['goals'][fora]} {fora}"]
    if placar["shootout"]:
        linhas.append(f"Pênaltis: {casa} {placar['shootout'][casa]} x {placar['shootout'][fora]} {fora}")

    for e in analysis.key_events(match_id).itertuples():
        quando = "Pênaltis" if e.period == 5 else f"{e.minute}'"
        if e.tipo == "Gol":
            linha = f"{quando} - Gol de {e.player} ({e.team}), {e.detalhe}"
            if pd.notna(e.assist):
                linha += f", assistência de {e.assist}"
            if pd.notna(e.xg):
                linha += f", xG {e.xg:.2f}"
        elif e.tipo == "Cartão":
            linha = f"{quando} - {e.detalhe} para {e.player} ({e.team})"
        else:
            linha = f"{quando} - Substituição no {e.team}: sai {e.player}, {e.detalhe}"
        linhas.append(linha)

    return "\n".join(linhas)


def summarize_match(match_id: int) -> str:
    system = (
        "Você é um jornalista esportivo brasileiro. Escreva um resumo da partida em português, "
        "com 3 a 5 frases, citando o placar, os autores dos gols, as assistências e os cartões importantes. "
        "Use apenas os fatos fornecidos."
    )
    return generate(system, match_facts(match_id), temperature=0.3)


def narrate_match(match_id: int, style: str = "formal") -> str:
    if style not in ESTILOS:
        raise ValueError(f"Estilo inválido: '{style}'. Use: {', '.join(ESTILOS)}.")

    system = (
        f"Você é um narrador esportivo brasileiro. Narre a partida em ordem cronológica, em tom {ESTILOS[style]}. "
        "Use apenas os fatos fornecidos, sem inventar lances, jogadores ou números. Máximo de 250 palavras."
    )
    return generate(system, match_facts(match_id), temperature=0.8 if style == "humoristico" else 0.4)
