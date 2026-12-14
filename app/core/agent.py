"""Agente ReAct (LangChain) que consulta os dados de uma partida por meio de ferramentas."""
from langchain.agents import create_agent
from langchain_core.tools import tool

from . import analysis
from .llm import get_llm

SYSTEM_PROMPT = (
    "Você é um analista de futebol e responde em português. Use as ferramentas para buscar os dados da "
    "partida e nunca invente números. Para o primeiro tempo use period=1 e para o segundo tempo period=2; "
    "se a pergunta for sobre o jogo todo, não informe period."
)


def build_tools(match_id: int) -> list:
    """Ferramentas do agente, todas ligadas à partida escolhida."""

    @tool
    def top_players(stat: str, period: int | None = None, limit: int = 5) -> str:
        """Ranking dos jogadores em uma estatística. stat pode ser: passes, passes_certos, precisao_passes,
        finalizacoes, no_alvo, gols, assistencias, desarmes, interceptacoes, faltas, xg ou minutos.
        period: 1 (1º tempo), 2 (2º tempo) ou vazio (jogo todo)."""
        if stat not in analysis.ESTATISTICAS:
            return f"Estatística inválida. Use uma destas: {', '.join(analysis.ESTATISTICAS)}"
        tabela = analysis.players_table(match_id, period)
        return tabela.nlargest(limit, stat)[["jogador", "time", stat]].to_string(index=False)

    @tool
    def get_events(event_type: str, player: str | None = None, team: str | None = None,
                   period: int | None = None, limit: int = 20) -> str:
        """Conta e lista eventos da partida. event_type usa os nomes da StatsBomb: Pass, Shot, Foul Committed,
        Interception, Duel, Pressure, Substitution... Filtros opcionais: player, team e period."""
        try:
            eventos = analysis.query_events(match_id, event_type, player, team, period)
        except analysis.PlayerNotFound as erro:
            return str(erro)
        return f"Total: {len(eventos)} eventos. Primeiros {limit}:\n{eventos.head(limit).to_string(index=False)}"

    @tool
    def match_key_events() -> str:
        """Lista os gols (com assistências), cartões e substituições da partida."""
        return analysis.key_events(match_id).drop(columns=["second"]).to_string(index=False)

    @tool
    def player_profile(player: str) -> str:
        """Estatísticas completas de um jogador (pode ser só parte do nome)."""
        try:
            return str(analysis.player_profile(match_id, player))
        except analysis.PlayerNotFound as erro:
            return str(erro)

    @tool
    def compare_players(player_a: str, player_b: str) -> str:
        """Compara as estatísticas de dois jogadores."""
        try:
            return analysis.compare_players(match_id, player_a, player_b).to_string()
        except analysis.PlayerNotFound as erro:
            return str(erro)

    return [top_players, get_events, match_key_events, player_profile, compare_players]


def build_agent(match_id: int):
    return create_agent(get_llm(temperature=0), build_tools(match_id), system_prompt=SYSTEM_PROMPT)


def ask(agent, question: str, history: list[tuple[str, str]] | None = None) -> tuple[str, list[str]]:
    """Pergunta ao agente. Retorna a resposta e a lista de ferramentas que ele chamou."""
    mensagens = (history or []) + [("user", question)]
    resultado = agent.invoke({"messages": mensagens})["messages"]

    ferramentas = [f"{c['name']}({c['args']})" for m in resultado for c in getattr(m, "tool_calls", [])]
    return resultado[-1].text, ferramentas
