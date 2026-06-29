import pytest
from app.decomposer.query_decomposer import QueryDecomposer
from app.intent.schemas import ClassificationResult, Entities, IntentType

@pytest.fixture
def decomposer():
    return QueryDecomposer()

def test_decompose_equity_analysis(decomposer):
    result = ClassificationResult(
        intent=IntentType.equity_analysis,
        entities=Entities(symbols=["INFY.NS"], sectors=[]),
        confidence=0.8,
        raw_query="Analyze INFY.NS"
    )
    tasks = decomposer.decompose(result, {})
    assert len(tasks) == 4
    agent_types = {t.agent_type for t in tasks}
    assert agent_types == {"news", "technical", "fundamental", "risk"}
    
    # Check payload parameters
    for t in tasks:
        assert t.payload["symbol"] == "INFY.NS"
        assert t.correlation_id is not None
        assert t.task_id is not None

def test_decompose_comparison(decomposer):
    result = ClassificationResult(
        intent=IntentType.comparison,
        entities=Entities(symbols=["AAPL", "MSFT"], sectors=[]),
        confidence=0.8,
        raw_query="Compare AAPL and MSFT"
    )
    tasks = decomposer.decompose(result, {})
    # 2 symbols * 3 tasks (fundamental, technical, news) = 6 tasks
    assert len(tasks) == 6
    agent_types = {t.agent_type for t in tasks}
    assert agent_types == {"fundamental", "technical", "news"}
    
    symbols_in_payloads = {t.payload.get("symbol") for t in tasks}
    assert symbols_in_payloads == {"AAPL", "MSFT"}

def test_decompose_portfolio_review(decomposer):
    result = ClassificationResult(
        intent=IntentType.portfolio_review,
        entities=Entities(symbols=[], sectors=[]),
        confidence=0.8,
        raw_query="Check my portfolio"
    )
    tasks = decomposer.decompose(result, {"portfolio_id": "test-port-id"})
    assert len(tasks) == 2
    agent_types = {t.agent_type for t in tasks}
    assert agent_types == {"portfolio", "risk"}
    
    for t in tasks:
        assert t.payload["portfolio_id"] == "test-port-id"

def test_decompose_trade_setup(decomposer):
    result = ClassificationResult(
        intent=IntentType.trade_setup,
        entities=Entities(symbols=["RELIANCE.NS"], sectors=[]),
        confidence=0.8,
        raw_query="trade setup for RELIANCE.NS"
    )
    tasks = decomposer.decompose(result, {})
    assert len(tasks) == 1
    t = tasks[0]
    assert t.agent_type == "technical"
    assert t.payload["symbol"] == "RELIANCE.NS"
    assert t.payload["trade_setup"] is True

def test_decompose_sector_analysis(decomposer):
    result = ClassificationResult(
        intent=IntentType.sector_analysis,
        entities=Entities(symbols=[], sectors=["Tech"]),
        confidence=0.8,
        raw_query="sector analysis for tech"
    )
    tasks = decomposer.decompose(result, {})
    # 4 technical tasks for top tech stocks + 1 news task = 5 tasks
    assert len(tasks) == 5
    agent_types = [t.agent_type for t in tasks]
    assert agent_types.count("technical") == 4
    assert agent_types.count("news") == 1
    
    news_task = next(t for t in tasks if t.agent_type == "news")
    assert news_task.payload["entity"] == "Tech"

def test_decompose_market_overview(decomposer):
    result = ClassificationResult(
        intent=IntentType.market_overview,
        entities=Entities(symbols=[], sectors=[]),
        confidence=0.8,
        raw_query="market overview"
    )
    tasks = decomposer.decompose(result, {})
    # 1 news (macro) + 2 technical indices = 3 tasks
    assert len(tasks) == 3
    agent_types = [t.agent_type for t in tasks]
    assert agent_types.count("news") == 1
    assert agent_types.count("technical") == 2
    
    tech_symbols = {t.payload["symbol"] for t in tasks if t.agent_type == "technical"}
    assert tech_symbols == {"^NSEI", "^BSENI"}

def test_decompose_risk_query(decomposer):
    result = ClassificationResult(
        intent=IntentType.risk_query,
        entities=Entities(symbols=["RELIANCE.NS"], sectors=[]),
        confidence=0.8,
        raw_query="risk of RELIANCE.NS"
    )
    tasks = decomposer.decompose(result, {})
    assert len(tasks) == 1
    t = tasks[0]
    assert t.agent_type == "risk"
    assert t.payload["symbol"] == "RELIANCE.NS"
    assert t.payload["type"] == "equity"
