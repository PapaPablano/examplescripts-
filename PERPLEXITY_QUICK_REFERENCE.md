# Perplexity Integration - Quick Reference Guide

## 🚀 Quick Start

### Launch Dashboard
```bash
streamlit run main_production_system/dashboard/unified_dashboard.py
```

### Test Integration
```bash
python verify_perplexity_integration.py
```

---

## 📋 User Guide

### Using Market Intelligence in Dashboard

#### 1. **Automatic Enrichment**
   - Select a symbol (e.g., CRWD, AAPL)
   - Wait for predictions to generate
   - Scroll to "📰 Market Intelligence (Perplexity)" section
   - View sentiment metrics automatically

#### 2. **Sidebar Quick Check**
   - Look for "📰 Market Intelligence" in sidebar
   - Click "Get Sentiment" button
   - View instant sentiment analysis
   - See cached sentiment indicator

#### 3. **Fetch Detailed News**
   - Click "📄 Fetch Latest News Articles" button
   - Expand news article cards
   - Read summaries and click links

---

## 🔧 Configuration

### Environment Setup
```bash
# In .env file
PERPLEXITY_API_KEY=pplx-your-api-key-here
```

### Adjust Sentiment Weight
```python
# In model_manager.py, enrich_forecast_with_perplexity() function
sentiment_weight = 0.1  # 10% weight (default)
# Recommended range: 0.05 - 0.15
```

---

## 📊 Understanding Sentiment Metrics

### Sentiment Values
- **🟢 Positive**: Bullish market conditions
- **🔴 Negative**: Bearish market conditions  
- **🟡 Neutral**: No strong directional bias

### Sentiment Score
- Range: -1.0 (very negative) to +1.0 (very positive)
- 0.0 = neutral
- Above +0.2 = significantly positive
- Below -0.2 = significantly negative

### Confidence
- Range: 0% to 100%
- Higher = more reliable analysis
- Based on data quality and source agreement

---

## 🛠️ Troubleshooting

### "Perplexity connector not available"
**Solution:** 
```bash
# Install aiohttp
pip install aiohttp>=3.9.1

# Verify installation
python -c "import aiohttp; print('✅ aiohttp installed')"
```

### "Failed to fetch sentiment"
**Possible causes:**
1. Missing API key → Set `PERPLEXITY_API_KEY` in `.env`
2. Network timeout → Check internet connection
3. Rate limit → Wait a few minutes

### "Market intelligence unavailable"
**This is normal when:**
- API key not configured (shows fallback message)
- Network is offline
- Symbol is invalid

---

## 🧪 Testing

### Quick Test
```python
from main_production_system.connectors.perplexity_connector import PerplexityConnector

connector = PerplexityConnector()
result = connector.get_market_sentiment('AAPL')
print(result)
```

### Full Verification
```bash
python verify_perplexity_integration.py
```

### API Test (if FastAPI running)
```bash
curl -s http://127.0.0.1:8000/intelligence/market/CRWD | jq .
```

---

## 📈 Interpreting Results

### Ensemble Display
```
Component         Weight    Value
─────────────────────────────────
XGBoost           45%       +1
ARIMA-GARCH       30%       -1
ES Market         15%       +0.25
Perplexity        10%       +0.50
─────────────────────────────────
Final Signal: BUY (weighted sum > threshold)
```

### Reading the Analysis
```
Market Sentiment: 🟢 Positive
Sentiment Score:  +0.65
Confidence:       82%
Analysis:         "Strong earnings report drives bullish sentiment..."
```

---

## 🔄 Workflow Examples

### Daily Trading Routine
1. Launch dashboard
2. Check sidebar "Get Sentiment" for key symbols
3. Select symbol in trading page
4. Review Market Intelligence section
5. Compare sentiment with technical indicators
6. Make informed trading decision

### News-Driven Trading
1. Select high-volatility symbol
2. Click "Fetch Latest News Articles"
3. Read article summaries
4. Check sentiment alignment with news
5. Verify ensemble signal incorporates sentiment

---

## 📚 API Reference

### `enrich_forecast_with_perplexity(forecast, symbol)`
Enriches a forecast dictionary with Perplexity sentiment data.

**Parameters:**
- `forecast` (dict): Existing forecast to enrich
- `symbol` (str): Stock symbol to analyze

**Returns:**
- `dict`: Enriched forecast with Perplexity fields added

**Example:**
```python
forecast = {'signal': 1, 'confidence': 0.75}
enriched = enrich_forecast_with_perplexity(forecast, 'AAPL')
print(enriched['perplexity_sentiment'])  # 'positive'/'negative'/'neutral'
```

### `predict_signal(..., symbol=None)`
Updated signature includes optional `symbol` parameter for enrichment.

**Parameters:**
- `df_features` (DataFrame): Feature matrix
- `models_dict` (dict): Loaded models
- `df_ohlcv` (DataFrame): OHLCV data
- `return_probas` (bool): Return probabilities
- `symbol` (str, optional): Symbol for Perplexity enrichment

---

## 🎯 Best Practices

### When to Trust Sentiment
✅ **Use sentiment when:**
- Confidence > 70%
- Aligns with technical indicators
- Multiple news sources agree
- Major events/earnings are involved

⚠️ **Be cautious when:**
- Confidence < 50%
- Contradicts strong technical signals
- News is outdated (>24 hours)
- Very low volume symbol

### Combining Signals
```python
# Recommended weighting
if technical_signal == sentiment_signal:
    confidence_boost = +10%  # Agreement increases confidence
else:
    review_manually = True   # Conflict requires review
```

---

## 📞 Support

### Check Logs
```bash
tail -f main_production_system/logs/dashboard.log
```

### Debug Mode
```python
import logging
logging.getLogger('main_production_system.dashboard.core.model_manager').setLevel(logging.DEBUG)
```

### Report Issues
- Check logs first
- Run verification script
- Note exact error message
- Include symbol and timestamp

---

## ✅ Pre-Flight Checklist

Before using Perplexity features:
- [ ] `PERPLEXITY_API_KEY` set in `.env`
- [ ] `aiohttp>=3.9.1` installed
- [ ] Dashboard launches without errors
- [ ] `verify_perplexity_integration.py` passes all tests
- [ ] Can fetch sentiment for test symbol (AAPL)

---

## 📅 Version Info

**Integration Date:** November 6, 2025  
**Dashboard Version:** 2.0.0  
**Phase:** 3 - Market Intelligence Enhancement  
**Status:** ✅ Production Ready  

---

**Happy Trading! 🚀📈**
