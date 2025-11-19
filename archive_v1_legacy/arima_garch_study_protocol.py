"""
ARIMA-GARCH protocol following the methodology from the stock prediction study.
Implements the exact workflow: ADF test -> differencing -> ARIMA selection -> 
ARCH test -> GARCH fitting -> forecast evaluation.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd
from arch import arch_model
from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch
from statsmodels.tsa.stattools import adfuller
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
import matplotlib.pyplot as plt

warnings.filterwarnings('ignore')


class ARIMAGARCHStudyProtocol:
    """
    Implements the exact ARIMA-GARCH workflow from the study paper.
    
    Study Steps:
    1. ADF stationarity test
    2. First-order differencing if non-stationary
    3. ARIMA order selection via AIC
    4. Residual independence & normality tests
    5. ARCH-LM test for heteroscedasticity
    6. GARCH parameter identification
    7. ARIMA-GARCH combined model fitting
    8. Final residual diagnostics
    9. Forecast and error evaluation (ME, RMSE, MAE, MPE)
    """
    
    def __init__(self, significance_level: float = 0.05):
        self.significance = significance_level
        self.series = None
        self.stationary_series = None
        self.difference_order = 0
        self.arima_result = None
        self.garch_result = None
        self.fitted_model = None
        
    def step1_adf_test(self, series: pd.Series) -> dict:
        """
        Step 1: Augmented Dickey-Fuller test for stationarity.
        Returns test statistics and whether series is stationary.
        """
        self.series = series.copy()
        
        adf_result = adfuller(series, autolag='AIC')
        
        test_stat = adf_result[0]
        p_value = adf_result[1]
        critical_values = adf_result[4]
        
        is_stationary = p_value < self.significance
        
        result = {
            'test_statistic': test_stat,
            'p_value': p_value,
            'critical_values': critical_values,
            'is_stationary': is_stationary,
            'conclusion': 'Stationary' if is_stationary else 'Non-stationary'
        }
        
        print(f"\n=== Step 1: ADF Stationarity Test ===")
        print(f"ADF Test Statistic: {test_stat:.6f}")
        print(f"P-value: {p_value:.6f}")
        print(f"Critical Values: {critical_values}")
        print(f"Conclusion: {result['conclusion']} (p {'<' if is_stationary else '>='} {self.significance})")
        
        return result
    
    def step2_differencing(self, max_diff: int = 2) -> pd.Series:
        """
        Step 2: Apply first-order (or higher) differencing to achieve stationarity.
        Tests after each difference until stationary.
        """
        print(f"\n=== Step 2: Differencing for Stationarity ===")
        
        current_series = self.series.copy()
        d = 0
        
        while d <= max_diff:
            adf_stat, adf_pval, *_ = adfuller(current_series.dropna(), autolag='AIC')
            
            if adf_pval < self.significance:
                print(f"Achieved stationarity after {d} difference(s)")
                print(f"ADF p-value: {adf_pval:.6f}")
                self.stationary_series = current_series
                self.difference_order = d
                return current_series
            
            print(f"d={d}: Non-stationary (p={adf_pval:.6f}), applying difference...")
            current_series = current_series.diff().dropna()
            d += 1
        
        print(f"Warning: Could not achieve stationarity after {max_diff} differences")
        self.stationary_series = current_series
        self.difference_order = max_diff
        return current_series
    
    def step3_arima_order_selection(
        self, 
        p_range: range = range(0, 4),
        q_range: range = range(0, 4)
    ) -> Tuple[int, int, int]:
        """
        Step 3: ARIMA order determination via AIC criterion.
        Uses R-like auto.arima logic: test combinations and select lowest AIC.
        """
        from statsmodels.tsa.arima.model import ARIMA
        
        print(f"\n=== Step 3: ARIMA Order Selection (AIC Criterion) ===")
        
        best_aic = np.inf
        best_order = (0, self.difference_order, 0)
        aic_results = []
        
        for p in p_range:
            for q in q_range:
                if p == 0 and q == 0:
                    continue
                    
                try:
                    model = ARIMA(self.series, order=(p, self.difference_order, q))
                    fitted = model.fit()
                    current_aic = fitted.aic
                    aic_results.append({'p': p, 'd': self.difference_order, 'q': q, 'AIC': current_aic})
                    
                    if current_aic < best_aic:
                        best_aic = current_aic
                        best_order = (p, self.difference_order, q)
                        
                except Exception as e:
                    continue
        
        print(f"\nBest ARIMA order: {best_order}")
        print(f"AIC: {best_aic:.4f}")
        
        # Display top 5 models
        if aic_results:
            aic_df = pd.DataFrame(aic_results).sort_values('AIC').head(5)
            print("\nTop 5 models by AIC:")
            print(aic_df.to_string(index=False))
        
        return best_order
    
    def step4_fit_arima_and_test_residuals(self, order: Tuple[int, int, int]) -> dict:
        """
        Step 4: Fit ARIMA model and conduct residual diagnostics.
        - Independence test (Ljung-Box)
        - Normality test (Jarque-Bera via QQ plot inspection)
        - ACF/PACF plots
        """
        from statsmodels.tsa.arima.model import ARIMA
        from scipy import stats
        
        print(f"\n=== Step 4: ARIMA Model Fitting & Residual Tests ===")
        
        model = ARIMA(self.series, order=order)
        self.arima_result = model.fit()
        self.fitted_model = self.arima_result  # Store for step9 use (STABLE path)
        
        print(self.arima_result.summary())
        
        residuals = self.arima_result.resid
        standardized_resid = (residuals - residuals.mean()) / residuals.std()
        
        # Ljung-Box test for autocorrelation
        lb_result = acorr_ljungbox(residuals, lags=10, return_df=True)
        lb_pass = (lb_result['lb_pvalue'] > self.significance).all()
        
        # Jarque-Bera normality test
        jb_stat, jb_pval = stats.jarque_bera(residuals.dropna())
        jb_pass = jb_pval > self.significance
        
        print(f"\nLjung-Box Test (autocorrelation):")
        print(f"  All lags pass: {lb_pass}")
        print(f"\nJarque-Bera Test (normality):")
        print(f"  Statistic: {jb_stat:.4f}, p-value: {jb_pval:.6f}")
        print(f"  Pass: {jb_pass}")
        
        # Plot diagnostics
        fig, axes = plt.subplots(2, 2, figsize=(12, 8))
        
        # QQ plot
        stats.probplot(standardized_resid.dropna(), dist="norm", plot=axes[0, 0])
        axes[0, 0].set_title('QQ Plot of Standardized Residuals')
        
        # ACF
        plot_acf(residuals.dropna(), lags=20, ax=axes[0, 1])
        axes[0, 1].set_title('ACF of Residuals')
        
        # PACF
        plot_pacf(residuals.dropna(), lags=20, ax=axes[1, 0])
        axes[1, 0].set_title('PACF of Residuals')
        
        # Residuals over time
        axes[1, 1].plot(residuals)
        axes[1, 1].set_title('Residuals Over Time')
        axes[1, 1].set_xlabel('Time')
        
        plt.tight_layout()
        plt.savefig('arima_residual_diagnostics.png', dpi=150)
        print("\nSaved residual diagnostic plots to 'arima_residual_diagnostics.png'")
        plt.close(fig)
        
        return {
            'ljung_box_pass': lb_pass,
            'jarque_bera_pass': jb_pass,
            'residuals': residuals
        }
    
    def step5_arch_test(self, residuals: pd.Series) -> dict:
        """
        Step 5: ARCH-LM test on ARIMA residuals.
        Determines if GARCH modeling is warranted.
        """
        print(f"\n=== Step 5: ARCH Effect Test (ARCH-LM) ===")
        
        # ARCH-LM test
        arch_test = het_arch(residuals.dropna(), nlags=10)
        lm_stat = arch_test[0]
        lm_pval = arch_test[1]
        
        arch_effects_present = lm_pval < self.significance
        
        print(f"ARCH-LM Test Statistic: {lm_stat:.4f}")
        print(f"P-value: {lm_pval:.6f}")
        print(f"ARCH effects detected: {arch_effects_present}")
        
        if arch_effects_present:
            print("✓ Conditional heteroscedasticity present; GARCH model warranted")
        else:
            print("✗ No significant ARCH effects; GARCH may not improve fit")
        
        return {
            'lm_statistic': lm_stat,
            'p_value': lm_pval,
            'arch_effects': arch_effects_present
        }
    
    def step6_garch_order_selection(
        self,
        p_range: range = range(1, 3),
        q_range: range = range(1, 3)
    ) -> Tuple[int, int]:
        """
        Step 6: GARCH order determination via AIC.
        Study prefers simpler models (e.g., GARCH(1,1)) for stability.
        """
        print(f"\n=== Step 6: GARCH Order Selection ===")
        
        best_aic = np.inf
        best_garch_order = (1, 1)
        garch_results = []
        
        for p in p_range:
            for q in q_range:
                try:
                    # Fit GARCH on returns (not residuals)
                    returns = self.series.pct_change().dropna() * 100
                    
                    model = arch_model(
                        returns,
                        vol='Garch',
                        p=p,
                        q=q,
                        dist='normal'
                    )
                    fitted = model.fit(disp='off', show_warning=False)
                    current_aic = fitted.aic
                    
                    garch_results.append({'p': p, 'q': q, 'AIC': current_aic})
                    
                    if current_aic < best_aic:
                        best_aic = current_aic
                        best_garch_order = (p, q)
                        
                except Exception as e:
                    continue
        
        print(f"\nBest GARCH order: {best_garch_order}")
        print(f"AIC: {best_aic:.4f}")
        
        # Show comparison
        if garch_results:
            garch_df = pd.DataFrame(garch_results).sort_values('AIC')
            print("\nGARCH models by AIC:")
            print(garch_df.to_string(index=False))
            
            # Study note: prefer (1,1) if AIC difference < 2
            if len(garch_df) > 1:
                garch_11 = garch_df[(garch_df['p'] == 1) & (garch_df['q'] == 1)]
                if not garch_11.empty:
                    aic_diff = garch_df.iloc[0]['AIC'] - garch_11.iloc[0]['AIC']
                    if abs(aic_diff) < 2:
                        print("\nNote: GARCH(1,1) selected for stability (AIC difference < 2)")
                        best_garch_order = (1, 1)
        
        return best_garch_order
    
    def step7_fit_arima_garch(
        self,
        arima_order: Tuple[int, int, int],
        garch_order: Tuple[int, int]
    ) -> None:
        """
        Step 7: Fit combined ARIMA-GARCH model.
        Study uses mean model + variance model approach.
        """
        print(f"\n=== Step 7: ARIMA-GARCH Combined Model ===")
        print(f"ARIMA order: {arima_order}")
        print(f"GARCH order: {garch_order}")
        
        # Convert to returns
        returns = self.series.pct_change().dropna() * 100
        
        # Fit ARIMA-GARCH using arch package
        model = arch_model(
            returns,
            mean='ARX',
            lags=arima_order[0],
            vol='Garch',
            p=garch_order[0],
            q=garch_order[1],
            dist='normal'
        )
        
        self.fitted_model = model.fit(disp='off', show_warning=False)
        print(self.fitted_model.summary())
        
        print(f"\nModel AIC: {self.fitted_model.aic:.4f}")
        print(f"Model BIC: {self.fitted_model.bic:.4f}")
    
    def step8_final_residual_diagnostics(self) -> dict:
        """
        Step 8: Test ARIMA-GARCH residuals for white noise.
        Should pass independence and normality after GARCH.
        """
        print(f"\n=== Step 8: Final Residual Diagnostics ===")
        
        standardized_resid = self.fitted_model.std_resid
        
        # Ljung-Box
        lb_result = acorr_ljungbox(standardized_resid.dropna(), lags=10, return_df=True)
        lb_pass = (lb_result['lb_pvalue'] > self.significance).all()
        
        # ARCH-LM (should be eliminated)
        arch_test = het_arch(standardized_resid.dropna(), nlags=5)
        arch_pass = arch_test[1] > self.significance
        
        print(f"Ljung-Box (autocorrelation): {'PASS' if lb_pass else 'FAIL'}")
        print(f"ARCH-LM (heteroscedasticity): {'PASS' if arch_pass else 'FAIL'}")
        
        return {
            'ljung_box_pass': lb_pass,
            'arch_lm_pass': arch_pass,
            'standardized_residuals': standardized_resid
        }
    
    def step9_forecast_and_evaluate(
        self,
        test_data: pd.Series,
        horizon: int = 15
    ) -> dict:
        """
        Step 9: Generate forecasts and compute error metrics.
        Study metrics: ME, RMSE, MAE, MPE (Mean Percentage Error).
        """
        print(f"\n=== Step 9: Forecast and Error Evaluation ===")
        
        # Generate forecast
        forecast = self.fitted_model.forecast(horizon=horizon, reindex=False)
        
        # Extract mean from forecast object
        # GARCH returns ARCHModelForecast, ARIMA returns Series
        try:
            if hasattr(forecast, 'mean'):
                # GARCH ARCHModelForecast object
                forecast_mean = forecast.mean.values
            elif isinstance(forecast, pd.DataFrame):
                # Fallback: DataFrame with mean column
                forecast_mean = forecast['mean'].values if 'mean' in forecast.columns else forecast.iloc[:, 0].values
            elif isinstance(forecast, pd.Series):
                # ARIMA returns Series directly
                forecast_mean = forecast.values
            else:
                # Try to convert to array
                forecast_mean = np.array(forecast)
        except Exception as e:
            print(f"Error extracting forecast: {e}")
            forecast_mean = np.array(forecast)
        
        # Ensure numpy array and correct shape
        forecast_mean = np.atleast_1d(forecast_mean).flatten()
        forecast_mean = forecast_mean[:horizon] if len(forecast_mean) >= horizon else np.pad(forecast_mean, (0, horizon - len(forecast_mean)), 'edge')
        
        # Treat forecast_mean as price levels directly
        forecasted_prices = forecast_mean.copy()
        
        # Compute errors
        actual = np.array(test_data.values[:horizon], dtype=float)
        predicted = forecasted_prices[:len(actual)]
        
        errors = actual - predicted
        me = np.mean(errors)
        rmse = np.sqrt(np.mean(errors ** 2))
        mae = np.mean(np.abs(errors))
        mpe = np.mean((errors / actual) * 100)
        
        print(f"\nForecast Accuracy Metrics:")
        print(f"  ME (Mean Error):              {me:.6f}")
        print(f"  RMSE (Root Mean Squared Error): {rmse:.6f}")
        print(f"  MAE (Mean Absolute Error):    {mae:.6f}")
        print(f"  MPE (Mean Percentage Error):  {mpe:.4f}%")
        
        # Create results table
        results_df = pd.DataFrame({
            'Actual': actual,
            'Predicted': predicted,
            'Error': errors,
            'Abs_Error': np.abs(errors),
            'Pct_Error': (errors / actual) * 100
        })
        
        print(f"\nForecast vs Actual (first 10 rows):")
        print(results_df.head(10).to_string())
        
        return {
            'me': me,
            'rmse': rmse,
            'mae': mae,
            'mpe': mpe,
            'forecasted_prices': forecasted_prices,
            'actual_prices': actual,
            'forecast_df': results_df
        }


def run_study_protocol_example():
    """
    Example usage following the exact study workflow.
    """
    # Load data (replace with your actual data)
    from pathlib import Path
    
    data_path = Path("CRWD_daily.csv")
    
    if not data_path.exists():
        print(f"Data file not found: {data_path}")
        print("Please update the path to your stock price CSV")
        return
    
    # Load closing prices
    df = pd.read_csv(data_path)
    
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)
    elif 'time' in df.columns:
        df['timestamp'] = pd.to_datetime(df['time'], unit='s', utc=True)
    
    df = df.sort_values('timestamp')
    prices = df['close'].astype(float)
    
    # Train/test split (study uses last 15 days for test)
    train_size = len(prices) - 15
    train = prices.iloc[:train_size]
    test = prices.iloc[train_size:]
    
    print(f"Total observations: {len(prices)}")
    print(f"Training set: {len(train)} observations")
    print(f"Test set: {len(test)} observations")
    
    # Run protocol
    protocol = ARIMAGARCHStudyProtocol(significance_level=0.05)
    
    # Step 1: Stationarity test
    adf_result = protocol.step1_adf_test(train)
    
    # Step 2: Differencing if needed
    if not adf_result['is_stationary']:
        stationary = protocol.step2_differencing(max_diff=2)
    
    # Step 3: ARIMA order selection
    arima_order = protocol.step3_arima_order_selection(
        p_range=range(0, 4),
        q_range=range(0, 4)
    )
    
    # Step 4: Fit ARIMA and test residuals
    residual_tests = protocol.step4_fit_arima_and_test_residuals(arima_order)
    
    # Step 5: ARCH test
    arch_result = protocol.step5_arch_test(residual_tests['residuals'])
    
    if arch_result['arch_effects']:
        # Step 6: GARCH order selection
        garch_order = protocol.step6_garch_order_selection(
            p_range=range(1, 3),
            q_range=range(1, 3)
        )
        
        # Step 7: Fit ARIMA-GARCH
        protocol.step7_fit_arima_garch(arima_order, garch_order)
        
        # Step 8: Final diagnostics
        final_diag = protocol.step8_final_residual_diagnostics()
        
        # Step 9: Forecast and evaluate
        forecast_results = protocol.step9_forecast_and_evaluate(
            test_data=test,
            horizon=len(test)
        )
        
        # Save results
        output_path = Path("arima_garch_study_results.csv")
        forecast_results['forecast_df'].to_csv(output_path, index=False)
        print(f"\n✓ Results saved to {output_path}")
    
    else:
        print("\nNo ARCH effects detected; GARCH modeling not warranted.")
        print("Proceeding with ARIMA-only forecast...")


if __name__ == "__main__":
    run_study_protocol_example()
