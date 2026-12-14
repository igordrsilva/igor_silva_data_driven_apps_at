# Análise de partidas de futebol (FastAPI + Streamlit/LangChain)

Projeto que analisa partidas com os dados abertos da [StatsBomb](https://github.com/statsbomb/open-data)
(biblioteca `statsbombpy`) e usa um LLM para resumir e narrar os jogos. Foi feito de duas formas, independentes
entre si, que cobrem as mesmas funcionalidades:

1. **FastAPI**: API com resumo da partida, perfil de jogador e narração.
2. **Streamlit + LangChain**: interface com filtros, gráficos, comparação de jogadores e um agente ReAct.

As duas usam o mesmo código de dados e análise, que fica em `app/core`.

## Funcionalidades
- **Resumo**: transforma gols, assistências e cartões em um texto.
- **Perfil do jogador**: minutos, passes, finalizações, desarmes, gols, assistências, xG etc.
- **Narração** em três estilos: `formal`, `humoristico` e `tecnico`.
- **Agente ReAct**: responde perguntas como "Quem deu mais passes na partida?" usando ferramentas sobre os dados.

## Estrutura
```
app/
  core/   data.py (StatsBomb + cache) | analysis.py (estatísticas) | text.py (resumo e narração) | llm.py | agent.py
  api/    main.py (rotas) | schemas.py (Pydantic)
  ui/     streamlit_app.py
docs/     exemplos de respostas da API
tests/    testes com pytest
data/     cache local dos dados baixados
```

## Como configurar
Precisa de Python 3.10 ou mais novo.
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```
No `.env`, escolha o provedor do LLM e coloque a chave correspondente:
```
LLM_PROVIDER=groq        # anthropic, openai ou groq
GROQ_API_KEY=sua_chave
# LLM_MODEL=...          # opcional: troca o modelo padrão do provedor
```
Sem a chave, os dados e as estatísticas funcionam normalmente, mas resumo, narração e agente avisam que o
LLM não está configurado (a API responde 503).

## Como executar
```bash
uvicorn app.api.main:app --reload
```
Documentação interativa em http://localhost:8000/docs

```bash
streamlit run app/ui/streamlit_app.py
```
Abre em http://localhost:8501

```bash
python -m pytest -q
```

Para pegar os dados brutos de uma partida em Python:
```python
from app.core.data import get_raw_match

raw = get_raw_match(3869685)
raw["events"]    # DataFrame com todos os eventos
raw["lineups"]   # {time: DataFrame com os jogadores}
```

## Endpoints
| Rota | Parâmetros |
|---|---|
| `GET /match_summary` | `match_id` |
| `GET /player_profile` | `match_id`, `player` (nome completo ou parte dele) |
| `GET /match_narration` | `match_id`, `style` (`formal`, `humoristico` ou `tecnico`) |
| `GET /health` | |

Parâmetros inválidos retornam 422; partida ou jogador inexistente retorna 404.

### Exemplos (final da Copa de 2022, `match_id=3869685`)
```bash
curl "http://localhost:8000/player_profile?match_id=3869685&player=Messi"
```
```json
{
  "match_id": 3869685,
  "jogador": "Lionel Andrés Messi Cuccittini",
  "time": "Argentina",
  "camisa": 10,
  "posicoes": ["Right Center Forward", "Right Wing"],
  "minutos": 124.0,
  "passes": 60,
  "passes_certos": 49,
  "precisao_passes": 81.7,
  "finalizacoes": 5,
  "no_alvo": 4,
  "gols": 2,
  "assistencias": 0,
  "desarmes": 2,
  "interceptacoes": 0,
  "faltas": 2,
  "xg": 1.46
}
```
```bash
curl "http://localhost:8000/match_summary?match_id=3869685"
curl "http://localhost:8000/match_narration?match_id=3869685&style=humoristico"
```
Exemplos completos de resumo e das três narrações em [docs/exemplos_api.json](docs/exemplos_api.json).

## Interface
Abas: **Resumo e narração**, **Eventos** (filtros por tipo, time e período), **Jogador** (métricas, ranking em
gráfico de barras e tabela), **Comparar jogadores** e **Agente** (chat que mostra as ferramentas usadas).

## Observações
- Os pênaltis (período 5) não entram no placar do jogo nem nas estatísticas de "jogo todo".
- Os minutos jogados vêm das escalações.
- A UI lista as partidas da Copa do Mundo (competição 43). Para outra competição, mude `COPA_DO_MUNDO` em `app/core/data.py`.
