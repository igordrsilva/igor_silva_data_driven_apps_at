"""Interface Streamlit. Para rodar: streamlit run app/ui/streamlit_app.py"""
import sys
from pathlib import Path

# permite importar o pacote "app" quando o streamlit é executado a partir da raiz
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import plotly.express as px
import streamlit as st

from app.core import analysis, text
from app.core.agent import ask, build_agent
from app.core.data import MatchNotFound, extract_competitions_info, extract_matches_info
from app.core.llm import llm_available

st.set_page_config(page_title="Análise de Partidas", page_icon="⚽", layout="wide")

ESTILOS = {"formal": "Formal", "humoristico": "Humorístico", "tecnico": "Técnico"}
PERIODOS_JOGADOR = {"Jogo todo": None, "1º tempo": 1, "2º tempo": 2}
PARTIDA_PADRAO = 3869685  # final da Copa de 2022


@st.cache_data
def load_matches():
    return extract_matches_info(extract_competitions_info())


@st.cache_data
def load_match(match_id):
    return analysis.score(match_id), analysis.key_events(match_id), analysis.players_table(match_id)


@st.cache_data(show_spinner="Gerando texto...")
def load_summary(match_id):
    return text.summarize_match(match_id)


@st.cache_data(show_spinner="Gerando texto...")
def load_narration(match_id, style):
    return text.narrate_match(match_id, style)


def show_text(func, *args):
    """Mostra o texto gerado pelo LLM ou o motivo de não ter sido possível gerar."""
    try:
        st.write(func(*args))
    except Exception as erro:
        st.error(f"Não foi possível gerar o texto: {erro}")


# seleção da partida
matches = load_matches()
st.sidebar.title("⚽ Partida")
modo = st.sidebar.radio("Selecionar por", ["Lista", "ID"], horizontal=True)

if modo == "Lista":
    temporada = st.sidebar.selectbox("Temporada", sorted(matches["season"].unique(), reverse=True))
    da_temporada = matches[matches["season"] == temporada]
    nomes = {
        r.match_id: f"{r.home_team} {r.home_score} x {r.away_score} {r.away_team} ({r.match_date})"
        for r in da_temporada.itertuples()
    }
    ids = list(nomes)
    inicial = ids.index(PARTIDA_PADRAO) if PARTIDA_PADRAO in ids else 0
    match_id = st.sidebar.selectbox("Partida", ids, index=inicial, format_func=nomes.get)
else:
    match_id = st.sidebar.number_input("ID da partida", min_value=1, value=PARTIDA_PADRAO, step=1)
match_id = int(match_id)

st.sidebar.caption("LLM configurado ✅" if llm_available() else "LLM não configurado ⚠️ (veja o .env)")

try:
    placar, eventos, jogadores = load_match(match_id)
except MatchNotFound as erro:
    st.error(str(erro))
    st.stop()

casa, fora = placar["home"], placar["away"]
st.title(f"{casa} {placar['goals'][casa]} x {placar['goals'][fora]} {fora}")
if placar["shootout"]:
    st.caption(f"Pênaltis: {casa} {placar['shootout'][casa]} x {placar['shootout'][fora]} {fora}")

tab_texto, tab_eventos, tab_jogador, tab_comparar, tab_agente = st.tabs(
    ["Resumo e narração", "Eventos", "Jogador", "Comparar jogadores", "Agente"]
)

with tab_texto:
    st.subheader("Resumo")
    show_text(load_summary, match_id)

    st.subheader("Narração")
    estilo = st.radio("Estilo", list(ESTILOS), format_func=ESTILOS.get, horizontal=True)
    show_text(load_narration, match_id, estilo)

with tab_eventos:
    col1, col2, col3 = st.columns(3)
    tipos = col1.multiselect("Tipo de evento", analysis.TIPOS_EVENTO, default=["Gol", "Cartão"])
    times = col2.multiselect("Time", [casa, fora], default=[casa, fora])
    periodos = col3.multiselect("Período", list(analysis.PERIODOS), default=list(analysis.PERIODOS),
                                format_func=analysis.PERIODOS.get)

    filtrados = eventos[eventos["tipo"].isin(tipos) & eventos["team"].isin(times) & eventos["period"].isin(periodos)]
    filtrados = filtrados.assign(periodo=filtrados["period"].map(analysis.PERIODOS))
    st.dataframe(
        filtrados[["minute", "periodo", "tipo", "team", "player", "detalhe", "assist", "xg"]],
        width="stretch", hide_index=True,
    )

with tab_jogador:
    col1, col2 = st.columns([2, 1])
    nome = col1.selectbox("Jogador", sorted(jogadores["jogador"]))
    periodo = PERIODOS_JOGADOR[col2.selectbox("Período", list(PERIODOS_JOGADOR))]

    perfil = analysis.player_profile(match_id, nome, periodo)
    st.subheader(f"{perfil['jogador']} - {perfil['time']} (camisa {perfil['camisa']})")
    st.caption("Posições: " + ", ".join(perfil["posicoes"]))

    metricas = {
        "Minutos": perfil["minutos"],
        "Passes": f"{perfil['passes_certos']}/{perfil['passes']}",
        "Finalizações": f"{perfil['no_alvo']}/{perfil['finalizacoes']}",
        "Desarmes": perfil["desarmes"],
        "Gols": perfil["gols"],
        "Assistências": perfil["assistencias"],
    }
    for coluna, (rotulo, valor) in zip(st.columns(len(metricas)), metricas.items()):
        coluna.metric(rotulo, valor)

    st.subheader("Ranking da partida")
    tabela = analysis.players_table(match_id, periodo)
    stat = st.selectbox("Estatística", list(analysis.ESTATISTICAS), format_func=analysis.ESTATISTICAS.get)
    top10 = tabela.nlargest(10, stat)
    grafico = px.bar(top10, x=stat, y="jogador", color="time", orientation="h",
                     labels={stat: analysis.ESTATISTICAS[stat]})
    grafico.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(grafico, width="stretch")

    with st.expander("Tabela completa"):
        st.dataframe(tabela, width="stretch", hide_index=True)

with tab_comparar:
    nomes_jogadores = sorted(jogadores["jogador"])
    col1, col2 = st.columns(2)
    jogador_a = col1.selectbox("Jogador A", nomes_jogadores, index=0)
    jogador_b = col2.selectbox("Jogador B", nomes_jogadores, index=1)

    if jogador_a == jogador_b:
        st.warning("Escolha dois jogadores diferentes.")
    else:
        comparacao = analysis.compare_players(match_id, jogador_a, jogador_b)
        st.dataframe(comparacao, width="stretch")

        # minutos, precisão e xG têm outra escala, então ficam fora do gráfico
        contagens = comparacao.drop(["minutos", "precisao_passes", "xg"])
        st.plotly_chart(px.bar(contagens, barmode="group"), width="stretch")

with tab_agente:
    st.caption("Exemplos: 'Quem deu mais passes na partida?' ou 'Qual jogador teve mais finalizações no primeiro tempo?'")

    if not llm_available():
        st.warning("Configure o provedor e a chave do LLM no arquivo .env para usar o agente.")
    else:
        # um agente (e um chat) por partida
        if st.session_state.get("agent_match") != match_id:
            st.session_state.update(agent=build_agent(match_id), agent_match=match_id, chat=[])
        chat = st.session_state["chat"]

        if pergunta := st.chat_input("Pergunte sobre a partida"):
            historico = [(m["role"], m["content"]) for m in chat]
            chat.append({"role": "user", "content": pergunta, "tools": []})
            with st.spinner("Pensando..."):
                try:
                    resposta, ferramentas = ask(st.session_state["agent"], pergunta, historico)
                except Exception as erro:
                    resposta, ferramentas = f"Erro ao consultar o agente: {erro}", []
            chat.append({"role": "assistant", "content": resposta, "tools": ferramentas})

        for mensagem in chat:
            with st.chat_message(mensagem["role"]):
                st.write(mensagem["content"])
                if mensagem["tools"]:
                    with st.expander("Ferramentas usadas"):
                        st.code("\n".join(mensagem["tools"]))
