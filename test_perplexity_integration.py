#!/usr/bin/env python3
"""
Quick test script to verify Perplexity integration with the trading system.
Tests:
1. API key configuration
2. Perplexity service initialization
3. Market intelligence retrieval for CRWD
4. News search functionality
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

async def test_perplexity_integration():
    """Test Perplexity integration end-to-end."""
    
    print("="*60)
    print("🧪 Testing Perplexity Integration")
    print("="*60)
    
    # Test 1: Check API key
    print("\n1️⃣ Checking API key configuration...")
    try:
        from main_production_system.core.secure_secrets import get_api_key
        api_key = get_api_key('PERPLEXITY_API_KEY')
        if api_key and api_key.startswith('pplx-'):
            print(f"✅ API key found: {api_key[:10]}...{api_key[-4:]}")
        else:
            print(f"❌ Invalid API key format: {api_key}")
            return False
    except Exception as e:
        print(f"❌ API key error: {e}")
        return False
    
    # Test 2: Initialize service
    print("\n2️⃣ Initializing Perplexity service...")
    try:
        from main_production_system.data_sources.perplexity_service import PerplexityService
        async with PerplexityService() as service:
            print("✅ PerplexityService initialized successfully")
    
            # Test 3: Get market intelligence for CRWD
            print("\n3️⃣ Fetching market intelligence for CRWD...")
            intelligence = await service.get_market_intelligence(['CRWD'])
        
        if 'CRWD' in intelligence:
            intel = intelligence['CRWD']
            print(f"✅ Intelligence retrieved:")
            print(f"   Sentiment: {intel.get('sentiment', 'N/A')}")
            print(f"   Confidence: {intel.get('confidence', 0.0):.2f}")
            print(f"   Analysis: {intel.get('analysis', 'N/A')[:100]}...")
            
            # Calculate sentiment score (matching model_manager.py logic)
            sentiment = intel.get('sentiment', 'neutral')
            confidence = intel.get('confidence', 0.5)
            
            if sentiment == 'bullish':
                sentiment_score = confidence
            elif sentiment == 'bearish':
                sentiment_score = -confidence
            else:
                sentiment_score = 0.0
            
            print(f"   Sentiment Score: {sentiment_score:+.2f}")
        else:
            print(f"❌ No intelligence found for CRWD")
            return False
    except Exception as e:
        print(f"❌ Intelligence fetch failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 4: Search news
    print("\n4️⃣ Searching recent news for CRWD...")
    try:
        # Initialize a fresh short-lived client for news as well
        async with PerplexityService() as service2:
            news_df = await service2.search_news('CRWD', max_results=3)
        
        if news_df is not None and not news_df.empty:
            print(f"✅ Found {len(news_df)} news articles:")
            for idx, row in news_df.iterrows():
                print(f"\n   📄 {row.get('title', 'N/A')}")
                print(f"      Source: {row.get('source', 'N/A')}")
                print(f"      Published: {row.get('published_date', 'N/A')}")
                if 'url' in row and row['url']:
                    print(f"      URL: {row['url']}")
        else:
            print(f"⚠️ No news articles found")
    except Exception as e:
        print(f"❌ News search failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 5: Test ensemble weighting calculation
    print("\n5️⃣ Testing ensemble weighting...")
    try:
        xgb_signal = 1  # BUY signal
        garch_signal = 0  # NEUTRAL
        market_adjust = 0.2  # Slight bullish
        
        # Enhanced ensemble weights
        ensemble_signal_raw = (
            0.45 * xgb_signal + 
            0.30 * garch_signal + 
            0.15 * market_adjust + 
            0.10 * sentiment_score
        )
        
        if ensemble_signal_raw > 0.3:
            final_signal = 1
        elif ensemble_signal_raw < -0.3:
            final_signal = -1
        else:
            final_signal = 0
        
        print(f"✅ Ensemble calculation:")
        print(f"   XGBoost (45%): {xgb_signal:+d}")
        print(f"   GARCH (30%): {garch_signal:+d}")
        print(f"   ES Market (15%): {market_adjust:+.2f}")
        print(f"   Sentiment (10%): {sentiment_score:+.2f}")
        print(f"   Raw Ensemble: {ensemble_signal_raw:+.2f}")
        print(f"   Final Signal: {final_signal} ({'BUY' if final_signal == 1 else 'SELL' if final_signal == -1 else 'HOLD'})")
    except Exception as e:
        print(f"❌ Ensemble calculation failed: {e}")
        return False
    
    print("\n" + "="*60)
    print("✅ All tests passed! Perplexity integration is working.")
    print("="*60)
    print(f"\n🎯 Next Steps:")
    print(f"   1. Open dashboard: http://localhost:8506")
    print(f"   2. Select CRWD symbol")
    print(f"   3. Check 'Market Intelligence (Perplexity)' section")
    print(f"   4. Verify sentiment score and news articles")
    print("="*60)
    
    return True

if __name__ == '__main__':
    success = asyncio.run(test_perplexity_integration())
    sys.exit(0 if success else 1)
