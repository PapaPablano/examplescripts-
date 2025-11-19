# Alpha Vantage API Setup Guide

## Getting Your Free API Key

1. **Visit Alpha Vantage**: Go to [https://www.alphavantage.co/support/#api-key](https://www.alphavantage.co/support/#api-key)

2. **Sign Up**: Create a free account (no credit card required)

3. **Get API Key**: Your free API key will be provided immediately

4. **Set Environment Variable**: 
   ```bash
   export ALPHA_VANTAGE_API_KEY=your_actual_api_key_here
   ```

## Free Tier Limits

- **500 requests per day**
- **5 requests per minute**
- Perfect for individual use and development

## Configuration

### Option 1: Environment Variable (Recommended)
```bash
export ALPHA_VANTAGE_API_KEY=your_api_key_here
```

### Option 2: .env File
Create a `.env` file in the project root:
```
ALPHA_VANTAGE_API_KEY=your_api_key_here
```

### Option 3: Dashboard Configuration
The dashboard will prompt you to enter your API key if not found in environment variables.

## Benefits of Alpha Vantage

✅ **Reliable**: Professional-grade financial data API  
✅ **Real-time**: Live stock prices and market data  
✅ **Comprehensive**: Historical data, technical indicators, and more  
✅ **Free Tier**: 500 requests/day at no cost  
✅ **No Rate Limiting Issues**: Unlike Yahoo Finance, Alpha Vantage is stable  

## Testing Your Setup

Once you've set your API key, test it by running:
```bash
python -c "from stock_market_trends import StockMarketTrendsAnalyzer; analyzer = StockMarketTrendsAnalyzer('AAPL'); result = analyzer.fetch_data_auto(); print('Success:', result)"
```

You should see "Alpha Vantage used: True" in the output.
