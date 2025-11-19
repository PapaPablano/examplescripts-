# ARIMA-GARCH Optimization Framework - Usage Guide

## 🚀 **Quick Start Guide**

### **Basic Usage (5 minutes)**

```python
from stock_market_trends import StockMarketTrendsAnalyzer
import warnings
warnings.filterwarnings('ignore')

# 1. Initialize analyzer
analyzer = StockMarketTrendsAnalyzer('AAPL')

# 2. Fetch data
analyzer.fetch_data_with_period('730d', interval='1d')

# 3. Create features
features = analyzer.create_features(lags=10, technical_indicators=True)

# 4. Run optimization
results = analyzer.optimize_arima_garch(
    priority='high',
    validate=True,
    export_results=True
)

# 5. Get results
if results['status'] == 'success':
    best = results['best_model']
    print(f"Best Model: {best['Configuration']}")
    print(f"MAPE: {best['MAPE']:.2f}%")
    print(f"Directional Accuracy: {best['Directional_Accuracy']:.1f}%")
```

---

## 📊 **Data Fetching Options**

### **Supported Time Periods**

```python
# Different time periods
analyzer.fetch_data_with_period('1y')   # 1 year
analyzer.fetch_data_with_period('2y')   # 2 years  
analyzer.fetch_data_with_period('3y')   # 3 years (recommended)
analyzer.fetch_data_with_period('5y')   # 5 years
```

### **Supported Frequencies**

```python
# Different intervals
analyzer.fetch_data_with_period('730d', interval='1d')   # Daily (default)
analyzer.fetch_data_with_period('730d', interval='1h')   # Hourly
analyzer.fetch_data_with_period('730d', interval='4h')   # 4-hour
analyzer.fetch_data_with_period('730d', interval='1m')   # Minute (if available)
```

### **Supported Tickers**

```python
# Different stocks
analyzer = StockMarketTrendsAnalyzer('AAPL')  # Apple
analyzer = StockMarketTrendsAnalyzer('MSFT')  # Microsoft
analyzer = StockMarketTrendsAnalyzer('GOOGL') # Google
analyzer = StockMarketTrendsAnalyzer('TSLA')  # Tesla
analyzer = StockMarketTrendsAnalyzer('SPY')   # S&P 500 ETF
```

---

## ⚙️ **Optimization Configuration**

### **Priority Levels**

```python
# High priority (5 configurations) - Fast
results = analyzer.optimize_arima_garch(priority='high')

# Medium priority (10 configurations) - Balanced
results = analyzer.optimize_arima_garch(priority='medium')

# All configurations (18 configurations) - Comprehensive
results = analyzer.optimize_arima_garch(priority='all')
```

### **Validation Options**

```python
# With walk-forward validation (recommended)
results = analyzer.optimize_arima_garch(validate=True)

# Without validation (faster testing)
results = analyzer.optimize_arima_garch(validate=False)

# Different validation types
results = analyzer.optimize_arima_garch(
    validate=True,
    window_type='expanding'  # Uses all historical data
)

results = analyzer.optimize_arima_garch(
    validate=True,
    window_type='rolling'    # Fixed-size sliding window
)
```

### **Export Options**

```python
# Export results and plots
results = analyzer.optimize_arima_garch(export_results=True)

# Skip export for faster execution
results = analyzer.optimize_arima_garch(export_results=False)
```

---

## 📈 **Complete Examples**

### **Example 1: Quick Analysis**

```python
from stock_market_trends import StockMarketTrendsAnalyzer
import warnings
warnings.filterwarnings('ignore')

def quick_analysis(ticker='AAPL'):
    """Quick analysis with high-priority configurations"""
    
    # Initialize
    analyzer = StockMarketTrendsAnalyzer(ticker)
    
    # Fetch 2 years of daily data
    success = analyzer.fetch_data_with_period('2y', interval='1d')
    if not success:
        print(f"Failed to fetch data for {ticker}")
        return None
    
    # Create features
    features = analyzer.create_features(lags=10, technical_indicators=True)
    print(f"Created {features.shape[1]} features from {features.shape[0]} observations")
    
    # Run optimization
    results = analyzer.optimize_arima_garch(
        priority='high',        # 5 configurations
        validate=False,         # Skip validation for speed
        export_results=True     # Export results
    )
    
    # Display results
    if results['status'] == 'success':
        best = results['best_model']
        print(f"\n🎯 Results for {ticker}:")
        print(f"Best Model: {best['Configuration']}")
        print(f"MAPE: {best['MAPE']:.2f}%")
        print(f"Directional Accuracy: {best['Directional_Accuracy']:.1f}%")
        print(f"R²: {best['R2']:.4f}")
        print(f"AIC: {best['AIC']:.2f}")
        
        return results
    else:
        print(f"Optimization failed: {results.get('error', 'Unknown')}")
        return None

# Run quick analysis
results = quick_analysis('AAPL')
```

### **Example 2: Comprehensive Analysis**

```python
def comprehensive_analysis(ticker='AAPL'):
    """Comprehensive analysis with all configurations and validation"""
    
    # Initialize
    analyzer = StockMarketTrendsAnalyzer(ticker)
    
    # Fetch 3 years of daily data (recommended for validation)
    success = analyzer.fetch_data_with_period('3y', interval='1d')
    if not success:
        print(f"Failed to fetch data for {ticker}")
        return None
    
    # Create features
    features = analyzer.create_features(lags=10, technical_indicators=True)
    print(f"Created {features.shape[1]} features from {features.shape[0]} observations")
    
    # Run comprehensive optimization
    results = analyzer.optimize_arima_garch(
        priority='all',         # All 18 configurations
        validate=True,          # Walk-forward validation
        export_results=True,    # Export results and plots
        window_type='expanding' # Expanding window validation
    )
    
    # Display comprehensive results
    if results['status'] == 'success':
        best = results['best_model']
        print(f"\n🎯 Comprehensive Results for {ticker}:")
        print(f"Best Model: {best['Configuration']}")
        print(f"MAPE: {best['MAPE']:.2f}%")
        print(f"Directional Accuracy: {best['Directional_Accuracy']:.1f}%")
        print(f"R²: {best['R2']:.4f}")
        print(f"AIC: {best['AIC']:.2f}")
        print(f"Pass Diagnostics: {best['Pass_Diagnostics']}")
        
        # Check validation results
        if 'validation_results' in results and results['validation_results'] is not None:
            val_results = results['validation_results']
            print(f"\n📊 Validation Results:")
            print(f"Validation MAPE: {val_results['mape']:.2f}%")
            print(f"Validation Directional Accuracy: {val_results['directional_accuracy']:.1f}%")
            print(f"Validation R²: {val_results['r2']:.4f}")
            print(f"Steps Completed: {val_results['steps_completed']}/{val_results['total_steps']}")
        else:
            print(f"\n⚠️ Walk-forward validation was skipped")
        
        # Check exported files
        if 'exported_files' in results:
            print(f"\n📁 Exported Files:")
            for file_type, filename in results['exported_files'].items():
                print(f"   {file_type}: {filename}")
        
        return results
    else:
        print(f"Optimization failed: {results.get('error', 'Unknown')}")
        return None

# Run comprehensive analysis
results = comprehensive_analysis('AAPL')
```

### **Example 3: Multi-Frequency Analysis**

```python
def multi_frequency_analysis(ticker='AAPL'):
    """Compare different data frequencies"""
    
    frequencies = ['1d', '4h', '1h']
    results_comparison = {}
    
    for freq in frequencies:
        print(f"\n📊 Analyzing {ticker} with {freq} frequency...")
        
        # Initialize for each frequency
        analyzer = StockMarketTrendsAnalyzer(ticker)
        
        # Fetch data with specific frequency
        success = analyzer.fetch_data_with_period('730d', interval=freq)
        if not success:
            print(f"Failed to fetch {freq} data for {ticker}")
            continue
        
        # Create features
        features = analyzer.create_features(lags=10, technical_indicators=True)
        print(f"   Data points: {len(analyzer.data)}")
        print(f"   Features: {features.shape[1]} from {features.shape[0]} observations")
        
        # Run optimization
        results = analyzer.optimize_arima_garch(
            priority='high',
            validate=False,  # Skip validation for speed
            export_results=False
        )
        
        if results['status'] == 'success':
            best = results['best_model']
            results_comparison[freq] = {
                'model': best['Configuration'],
                'mape': best['MAPE'],
                'dir_acc': best['Directional_Accuracy'],
                'r2': best['R2'],
                'aic': best['AIC']
            }
            print(f"   Best Model: {best['Configuration']}")
            print(f"   MAPE: {best['MAPE']:.2f}%")
            print(f"   Directional Accuracy: {best['Directional_Accuracy']:.1f}%")
        else:
            print(f"   Optimization failed: {results.get('error', 'Unknown')}")
    
    # Display comparison
    if results_comparison:
        print(f"\n📊 Frequency Comparison for {ticker}:")
        print(f"{'Frequency':<8} {'Model':<25} {'MAPE':<8} {'Dir Acc':<8} {'R²':<8}")
        print("-" * 65)
        for freq, results in results_comparison.items():
            print(f"{freq:<8} {results['model']:<25} {results['mape']:<8.2f}% {results['dir_acc']:<8.1f}% {results['r2']:<8.4f}")
    
    return results_comparison

# Run multi-frequency analysis
comparison = multi_frequency_analysis('AAPL')
```

### **Example 4: Multi-Stock Analysis**

```python
def multi_stock_analysis(tickers=['AAPL', 'MSFT', 'GOOGL', 'TSLA']):
    """Analyze multiple stocks"""
    
    results_summary = {}
    
    for ticker in tickers:
        print(f"\n📊 Analyzing {ticker}...")
        
        try:
            # Initialize
            analyzer = StockMarketTrendsAnalyzer(ticker)
            
            # Fetch data
            success = analyzer.fetch_data_with_period('2y', interval='1d')
            if not success:
                print(f"   Failed to fetch data for {ticker}")
                continue
            
            # Create features
            features = analyzer.create_features(lags=10, technical_indicators=True)
            
            # Run optimization
            results = analyzer.optimize_arima_garch(
                priority='high',
                validate=False,
                export_results=False
            )
            
            if results['status'] == 'success':
                best = results['best_model']
                results_summary[ticker] = {
                    'model': best['Configuration'],
                    'mape': best['MAPE'],
                    'dir_acc': best['Directional_Accuracy'],
                    'r2': best['R2'],
                    'aic': best['AIC']
                }
                print(f"   ✅ {ticker}: {best['Configuration']} (MAPE: {best['MAPE']:.2f}%)")
            else:
                print(f"   ❌ {ticker}: Optimization failed")
                
        except Exception as e:
            print(f"   ❌ {ticker}: Error - {e}")
    
    # Display summary
    if results_summary:
        print(f"\n📊 Multi-Stock Analysis Summary:")
        print(f"{'Ticker':<8} {'Model':<25} {'MAPE':<8} {'Dir Acc':<8} {'R²':<8}")
        print("-" * 65)
        for ticker, results in results_summary.items():
            print(f"{ticker:<8} {results['model']:<25} {results['mape']:<8.2f}% {results['dir_acc']:<8.1f}% {results['r2']:<8.4f}")
    
    return results_summary

# Run multi-stock analysis
summary = multi_stock_analysis(['AAPL', 'MSFT', 'GOOGL'])
```

---

## 🔧 **Advanced Configuration**

### **Custom Configuration Files**

You can create custom configuration files for specific model combinations:

```python
# Create custom configuration
import pandas as pd

custom_configs = pd.DataFrame([
    {'Test_ID': 1, 'Configuration': 'ARIMA(1,0,1)-GARCH(1,1) [Custom]', 
     'ARIMA_p': 1, 'ARIMA_d': 0, 'ARIMA_q': 1, 'GARCH_p': 1, 'GARCH_q': 1, 
     'Priority': 'High', 'Rationale': 'Custom configuration'},
    {'Test_ID': 2, 'Configuration': 'ARIMA(2,0,2)-GARCH(1,1) [Custom]', 
     'ARIMA_p': 2, 'ARIMA_d': 0, 'ARIMA_q': 2, 'GARCH_p': 1, 'GARCH_q': 1, 
     'Priority': 'High', 'Rationale': 'Higher order ARIMA'}
])

# Save custom configuration
custom_configs.to_csv('custom_configurations.csv', index=False)
```

### **Feature Engineering Options**

```python
# Different feature engineering options
features = analyzer.create_features(
    lags=20,                    # More lag features
    technical_indicators=True,  # Technical indicators
    rolling_windows=[5, 10, 20] # Custom rolling windows
)

# Check feature information
print(f"Features created: {features.shape[1]}")
print(f"Feature names: {list(features.columns)}")
```

---

## 📊 **Understanding Results**

### **Performance Metrics**

| Metric | Description | Good Range | Interpretation |
|--------|-------------|------------|----------------|
| **MAPE** | Mean Absolute Percentage Error | 1-5% | Lower is better |
| **Directional Accuracy** | Correct direction predictions | 50-80% | Higher is better |
| **R²** | Coefficient of determination | 0.05-0.30 | Moderate values preferred |
| **AIC** | Akaike Information Criterion | Lower is better | Model selection |

### **Diagnostic Tests**

| Test | Purpose | Pass Criteria |
|------|---------|---------------|
| **Ljung-Box Q-Test** | Residual autocorrelation | p > 0.05 |
| **ARCH-LM Test** | Remaining ARCH effects | p > 0.05 |
| **Jarque-Bera Test** | Residual normality | p > 0.05 (often fails) |
| **Parameter Significance** | Parameter importance | t-stat > 2.0 |

### **Model Types**

| Type | Description | Use Case |
|------|-------------|----------|
| **Returns** | Log returns modeling | Standard approach |
| **Price Differences** | Direct price change modeling | When returns are too small |
| **Volatility Scaled** | Realistic noise addition | For realistic metrics |

---

## 🚨 **Troubleshooting**

### **Common Issues**

#### **1. Data Fetching Failures**

```python
# Check if ticker is valid
try:
    analyzer = StockMarketTrendsAnalyzer('INVALID_TICKER')
    success = analyzer.fetch_data_with_period('1y')
    if not success:
        print("Ticker not found or data unavailable")
except Exception as e:
    print(f"Error: {e}")
```

#### **2. Insufficient Data for Validation**

```python
# Check data size before validation
if len(analyzer.data) < 200:
    print("Insufficient data for validation, skipping...")
    results = analyzer.optimize_arima_garch(validate=False)
else:
    results = analyzer.optimize_arima_garch(validate=True)
```

#### **3. Memory Issues with Large Datasets**

```python
# Use smaller priority for large datasets
results = analyzer.optimize_arima_garch(
    priority='high',  # Instead of 'all'
    validate=False    # Skip validation for speed
)
```

#### **4. Convergence Issues**

```python
# The framework handles convergence issues automatically
# If you see warnings, they're normal for financial data
# The framework will use fallback strategies
```

### **Performance Tips**

1. **Use appropriate data size**: 2-3 years for daily data
2. **Start with high priority**: Test with 5 configurations first
3. **Skip validation for testing**: Use `validate=False` for quick tests
4. **Use daily data**: Hourly data may be too noisy
5. **Check results realism**: MAPE should be 1-5%, not 0.01%

---

## 📁 **Output Files**

### **CSV Results**

```python
# Results are automatically exported to:
# grid_search_results_YYYYMMDD_HHMMSS.csv

# Contains columns:
# - Configuration, ARIMA_p, ARIMA_d, ARIMA_q, GARCH_p, GARCH_q
# - MAPE, Directional_Accuracy, R2, AIC, Pass_Diagnostics
# - Ljung_Box_p, ARCH_LM_p, Jarque_Bera_p
# - ARIMA_Significant, GARCH_Significant
```

### **Visualization Plots**

```python
# Plots are automatically saved to:
# model_comparison_YYYYMMDD_HHMMSS.png

# Contains 4 panels:
# - AIC comparison
# - MAPE comparison  
# - Diagnostic test results
# - Directional accuracy comparison
```

### **Validation Plots**

```python
# If validation is enabled:
# walk_forward_validation_YYYYMMDD_HHMMSS.png

# Shows:
# - Actual vs predicted prices
# - Prediction errors over time
# - Performance metrics
```

---

## 🎯 **Best Practices**

### **1. Data Preparation**

- Use 2-3 years of daily data for best results
- Ensure data quality (no missing values)
- Use appropriate ticker symbols

### **2. Model Selection**

- Start with high priority configurations
- Check diagnostic test results
- Prefer models with realistic metrics

### **3. Validation**

- Always use walk-forward validation for final results
- Check validation vs grid search consistency
- Ensure sufficient data for validation

### **4. Interpretation**

- Focus on realistic performance metrics
- Consider multiple evaluation criteria
- Don't trust perfect metrics (indicates overfitting)

### **5. Production Use**

- Test with multiple stocks and time periods
- Monitor performance over time
- Update models regularly with new data

---

## 📞 **Support and Resources**

### **Documentation Files**

- `IMPLEMENTATION_SUMMARY.md` - Complete implementation details
- `USAGE_GUIDE.md` - This usage guide
- `optimization_example.py` - Code examples
- `test_optimizations.py` - Test suite

### **Configuration Files**

- `test_configurations_volatility_scaled.csv` - Volatility-scaled models
- `test_configurations_price_diff.csv` - Price difference models
- `test_configurations_fixed.csv` - Fixed configurations

### **Getting Help**

1. Check the implementation summary for technical details
2. Review the test suite for usage examples
3. Check output files for detailed results
4. Use debug logging to understand issues

---

**Happy Modeling! 🚀**

The ARIMA-GARCH optimization framework is ready for production use. Start with the quick start guide and gradually explore more advanced features as needed.
