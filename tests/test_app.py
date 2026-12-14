"""Testes do projeto. Usam a partida 3869685 (final da Copa de 2022), baixada na primeira execução."""
import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from app.api.main import app
from app.core import analysis, text
from app.core.agent import build_tools

PARTIDA = 3869685
client = TestClient(app)


@pytest.fixture
def llm_falso(monkeypatch):
    """Troca a chamada ao LLM por um texto fixo, para os testes não gastarem a API."""
    monkeypatch.setattr(text, "generate", lambda system, prompt, temperature=0.4: "texto de teste")


@pytest.fixture
def sem_chave(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def test_placar_e_penaltis():
    placar = analysis.score(PARTIDA)
    assert placar["home"] == "Argentina"
    assert placar["goals"] == {"Argentina": 3, "France": 3}
    assert placar["shootout"] == {"Argentina": 4, "France": 2}


def test_eventos_principais():
    eventos = analysis.key_events(PARTIDA)
    assert {"Gol", "Cartão", "Substituição"} == set(eventos["tipo"])
    assert "Alexis Mac Allister" in set(eventos["assist"].dropna())


def test_perfil_aceita_nome_parcial_e_sem_acento():
    assert analysis.player_profile(PARTIDA, "messi")["gols"] == 2
    assert analysis.player_profile(PARTIDA, "mbappe")["gols"] == 3
    assert analysis.player_profile(PARTIDA, "Lionel Messi")["jogador"] == "Lionel Andrés Messi Cuccittini"
    with pytest.raises(analysis.PlayerNotFound):
        analysis.player_profile(PARTIDA, "inexistente")


def test_filtro_por_periodo_soma_o_jogo_todo():
    total = analysis.player_profile(PARTIDA, "messi")["passes"]
    por_periodo = sum(analysis.player_profile(PARTIDA, "messi", p)["passes"] for p in (1, 2, 3, 4))
    assert por_periodo == total


def test_comparacao():
    comparacao = analysis.compare_players(PARTIDA, "Messi", "Mbappe")
    assert comparacao.shape == (len(analysis.ESTATISTICAS), 2)


def test_ferramentas_do_agente():
    ferramentas = {f.name: f for f in build_tools(PARTIDA)}
    ranking = ferramentas["top_players"].invoke({"stat": "passes", "limit": 1})
    assert "Enzo Fernandez" in ranking
    assert ferramentas["get_events"].invoke({"event_type": "Pass", "player": "Messi", "limit": 1}).startswith("Total: 60")
    assert "não encontrado" in ferramentas["player_profile"].invoke({"player": "Zzzz"})


def test_api_com_llm_falso(llm_falso):
    resumo = client.get("/match_summary", params={"match_id": PARTIDA}).json()
    assert resumo["home_score"] == 3 and resumo["text"] == "texto de teste"

    perfil = client.get("/player_profile", params={"match_id": PARTIDA, "player": "Messi"})
    assert perfil.status_code == 200 and perfil.json()["gols"] == 2

    narracao = client.get("/match_narration", params={"match_id": PARTIDA, "style": "humoristico"})
    assert narracao.json()["style"] == "humoristico"


def test_api_erros(sem_chave):
    assert client.get("/match_narration", params={"match_id": PARTIDA, "style": "x"}).status_code == 422
    assert client.get("/match_summary", params={"match_id": 1}).status_code == 404
    assert client.get("/player_profile", params={"match_id": PARTIDA, "player": "Zzzz"}).status_code == 404
    # sem chave do LLM, a API avisa em vez de quebrar
    assert client.get("/match_summary", params={"match_id": PARTIDA}).status_code == 503


def test_streamlit_sem_chave(sem_chave):
    at = AppTest.from_file("../app/ui/streamlit_app.py", default_timeout=120).run()
    assert not at.exception
    assert "Argentina" in at.title[0].value
