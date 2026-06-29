import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.intent.classifier import IntentClassifier, regex_classify
from app.intent.schemas import IntentType

def test_regex_classify_equity():
    res = regex_classify("Analyze RELIANCE.NS stock performance")
    assert res.intent == IntentType.equity_analysis
    assert "RELIANCE.NS" in res.entities.symbols
    assert res.confidence == 0.8

def test_regex_classify_comparison():
    res = regex_classify("Compare AAPL vs MSFT")
    assert res.intent == IntentType.comparison
    assert "AAPL" in res.entities.symbols
    assert "MSFT" in res.entities.symbols

def test_regex_classify_portfolio():
    res = regex_classify("Review my portfolio holdings")
    assert res.intent == IntentType.portfolio_review

def test_regex_classify_risk():
    res = regex_classify("What is the risk and volatility of TSLA?")
    assert res.intent == IntentType.risk_query
    assert "TSLA" in res.entities.symbols

def test_regex_classify_sector():
    res = regex_classify("Provide sector analysis for tech industry")
    assert res.intent == IntentType.sector_analysis
    assert "Tech" in res.entities.sectors

def test_regex_classify_trade_setup():
    res = regex_classify("Give me a trade setup with target for INFY.NS")
    assert res.intent == IntentType.trade_setup
    assert "INFY.NS" in res.entities.symbols

def test_regex_classify_document_qa():
    res = regex_classify("Extract information from uploaded audit document")
    assert res.intent == IntentType.document_qa

def test_regex_classify_market_overview():
    res = regex_classify("Provide macro market overview for nifty index")
    assert res.intent == IntentType.market_overview

@pytest.mark.asyncio
async def test_intent_classifier_fallback():
    # Test classifier fallback to regex when no API keys are configured
    with patch("app.intent.classifier.settings") as mock_settings:
        mock_settings.ANTHROPIC_API_KEY = None
        mock_settings.OPENAI_API_KEY = None
        
        classifier = IntentClassifier()
        res = await classifier.classify("Analyze TCS.NS")
        assert res.intent == IntentType.equity_analysis
        assert "TCS.NS" in res.entities.symbols

@pytest.mark.asyncio
async def test_intent_classifier_anthropic():
    # Test classifier using Anthropic when API key is configured
    with patch("app.intent.classifier.settings") as mock_settings:
        mock_settings.ANTHROPIC_API_KEY = "dummy-anthropic-key"
        mock_settings.OPENAI_API_KEY = None
        
        mock_client = MagicMock()
        mock_messages = AsyncMock()
        mock_messages.create.return_value = MagicMock(
            content=[
                MagicMock(text='{"intent": "equity_analysis", "entities": {"symbols": ["RELIANCE.NS"], "sectors": [], "document_ref": null}, "confidence": 0.95}')
            ]
        )
        mock_client.messages = mock_messages
        
        with patch("anthropic.AsyncAnthropic", return_value=mock_client):
            classifier = IntentClassifier()
            res = await classifier.classify("Analyze RELIANCE.NS")
            assert res.intent == IntentType.equity_analysis
            assert "RELIANCE.NS" in res.entities.symbols
            assert res.confidence == 0.95

@pytest.mark.asyncio
async def test_intent_classifier_openai():
    # Test classifier using OpenAI when API key is configured and Anthropic fails or is absent
    with patch("app.intent.classifier.settings") as mock_settings:
        mock_settings.ANTHROPIC_API_KEY = None
        mock_settings.OPENAI_API_KEY = "dummy-openai-key"
        
        mock_client = MagicMock()
        mock_chat = MagicMock()
        mock_completions = AsyncMock()
        mock_completions.create.return_value = MagicMock(
            choices=[
                MagicMock(
                    message=MagicMock(content='{"intent": "comparison", "entities": {"symbols": ["AAPL", "MSFT"], "sectors": []}, "confidence": 0.9}')
                )
            ]
        )
        mock_chat.completions = mock_completions
        mock_client.chat = mock_chat
        
        with patch("openai.AsyncOpenAI", return_value=mock_client):
            classifier = IntentClassifier()
            res = await classifier.classify("Compare AAPL vs MSFT")
            assert res.intent == IntentType.comparison
            assert "AAPL" in res.entities.symbols
            assert "MSFT" in res.entities.symbols
            assert res.confidence == 0.9
