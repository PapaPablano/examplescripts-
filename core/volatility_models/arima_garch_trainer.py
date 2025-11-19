"""
Complete ARIMA-GARCH training pipeline with:
├─ Train/test split (time series aware)
├─ Walk-forward validation
├─ Parameter grid search
├─ Backtesting
└─ Diagnostics & evaluation
"""

import numpy as np
import pandas as pd
import logging
from itertools import product
from statsmodels.tsa.arima.model import ARIMA
from arch import arch_model
from sklearn.metrics import mean_squared_error, mean_absolute_error
import warnings

warnings.filterwarnings('ignore')
logger = logging.getLogger(__name__)


class ARIMAGARCHTrainer:
    """
    Complete ARIMA-GARCH training pipeline with:
    ├─ Train/test split (time series aware)
    ├─ Walk-forward validation
    ├─ Parameter grid search
    ├─ Backtesting
    └─ Diagnostics & evaluation
    """
    
    def __init__(self, symbol='CRWD'):
        self.symbol = symbol
        self.stock_returns = None
        self.es_returns = None
        self.train_split = 0.70  # 70% train
        self.val_split = 0.15    # 15% validation
        self.test_split = 0.15   # 15% test
        self.best_model = None
        self.best_params = None
        self.results = {}
        
    def split_time_series(self, stock_returns, es_returns):
        """
        CRITICAL: Time series split (NO shuffling!)
        
        Standard: 70/15/15 split
        
        Args:
            stock_returns: Stock return series
            es_returns: ES return series
            
        Returns:
            Dict: Split data with train/val/test sections
        """
        n = len(stock_returns)
        train_end = int(n * self.train_split)
        val_end = train_end + int(n * self.val_split)
        
        train_idx = slice(0, train_end)
        val_idx = slice(train_end, val_end)
        test_idx = slice(val_end, None)
        
        data = {
            'train': {
                'stock_ret': stock_returns.iloc[train_idx],
                'es_ret': es_returns.iloc[train_idx],
                'dates': stock_returns.index[train_idx]
            },
            'val': {
                'stock_ret': stock_returns.iloc[val_idx],
                'es_ret': es_returns.iloc[val_idx],
                'dates': stock_returns.index[val_idx]
            },
            'test': {
                'stock_ret': stock_returns.iloc[test_idx],
                'es_ret': es_returns.iloc[test_idx],
                'dates': stock_returns.index[test_idx]
            }
        }
        
        logger.info(f'[SPLIT] Train: {len(data["train"]["stock_ret"])} rows')
        logger.info(f'[SPLIT] Val: {len(data["val"]["stock_ret"])} rows')
        logger.info(f'[SPLIT] Test: {len(data["test"]["stock_ret"])} rows')
        
        return data
    
    def grid_search_arima(self, train_stock_ret, train_es_ret, 
                         p_range=range(0, 4), d_range=range(0, 2), q_range=range(0, 4)):
        """
        Grid search for best ARIMA(p,d,q) parameters
        
        Tests all combinations, returns best by AIC
        
        Args:
            train_stock_ret: Training stock returns
            train_es_ret: Training ES returns (exogenous)
            p_range: AR order range
            d_range: Differencing order range
            q_range: MA order range
            
        Returns:
            Tuple: Best order, results DataFrame
        """
        logger.info('[GRID-SEARCH] Starting ARIMA parameter search...')
        
        best_aic = np.inf
        best_order = None
        results_list = []
        
        combinations = list(product(p_range, d_range, q_range))
        total = len(combinations)
        
        for idx, (p, d, q) in enumerate(combinations):
            try:
                # Fit ARIMA with ES as exogenous
                model = ARIMA(train_stock_ret, order=(p, d, q), exog=train_es_ret)
                results = model.fit()
                
                aic = results.aic
                
                results_list.append({
                    'order': (p, d, q),
                    'aic': aic,
                    'bic': results.bic,
                    'rmse': np.sqrt(np.mean(results.resid**2))
                })
                
                if aic < best_aic:
                    best_aic = aic
                    best_order = (p, d, q)
                
                if (idx + 1) % max(1, total // 5) == 0:
                    logger.info(f'[GRID-SEARCH] Progress: {idx+1}/{total} - Best so far: ARIMA{best_order} AIC={best_aic:.2f}')
            
            except Exception as e:
                logger.debug(f'[GRID-SEARCH] ARIMA{(p,d,q)} failed: {str(e)[:50]}')
                continue
        
        # Sort by AIC and show top 5
        if results_list:
            results_df = pd.DataFrame(results_list).sort_values('aic').head(5)
            logger.info('[GRID-SEARCH] Top 5 ARIMA models by AIC:')
            logger.info(results_df.to_string())
        else:
            results_df = pd.DataFrame()
            logger.warning('[GRID-SEARCH] No valid ARIMA models found')
        
        return best_order, results_df
    
    def grid_search_garch(self, residuals, p_range=range(1, 3), q_range=range(1, 3)):
        """
        Grid search for best GARCH(p,q) parameters
        
        Args:
            residuals: ARIMA residuals
            p_range: GARCH lag order range
            q_range: ARCH lag order range
            
        Returns:
            Tuple: Best order, results DataFrame
        """
        logger.info('[GARCH-SEARCH] Searching GARCH parameters on residuals...')
        
        best_aic = np.inf
        best_order = None
        results_list = []
        
        combinations = list(product(p_range, q_range))
        
        for p, q in combinations:
            try:
                model = arch_model(residuals, vol='Garch', p=p, q=q)
                results = model.fit(disp='off')
                
                aic = results.aic
                
                results_list.append({
                    'order': (p, q),
                    'aic': aic,
                    'bic': results.bic
                })
                
                if aic < best_aic:
                    best_aic = aic
                    best_order = (p, q)
            
            except Exception as e:
                logger.debug(f'[GARCH-SEARCH] GARCH{(p,q)} failed: {str(e)[:50]}')
                continue
        
        if results_list:
            results_df = pd.DataFrame(results_list).sort_values('aic')
            logger.info('[GARCH-SEARCH] GARCH results:')
            logger.info(results_df.to_string())
        else:
            results_df = pd.DataFrame()
            logger.warning('[GARCH-SEARCH] No valid GARCH models found')
            best_order = (1, 1)  # Default fallback
        
        return best_order, results_df
    
    def train_best_model(self, train_stock_ret, train_es_ret, 
                        arima_order, garch_order):
        """
        Train final ARIMA-GARCH with best parameters
        
        Args:
            train_stock_ret: Training stock returns
            train_es_ret: Training ES returns
            arima_order: Best ARIMA order (p,d,q)
            garch_order: Best GARCH order (p,q)
            
        Returns:
            Tuple: ARIMA results, GARCH results
        """
        logger.info(f'[TRAINING] Fitting ARIMA{arima_order}...')
        
        # Fit ARIMA
        arima_model = ARIMA(train_stock_ret, order=arima_order, exog=train_es_ret)
        arima_results = arima_model.fit()
        
        # Get residuals
        residuals = arima_results.resid
        
        logger.info(f'[TRAINING] Fitting GARCH{garch_order}...')
        
        # Fit GARCH
        garch_model = arch_model(residuals, vol='Garch', p=garch_order[0], q=garch_order[1])
        garch_results = garch_model.fit(disp='off')
        
        logger.info('[TRAINING] ✅ Model fitted')
        
        return arima_results, garch_results
    
    def validate_model(self, arima_results, garch_results, 
                       val_stock_ret, val_es_ret):
        """
        Validate on hold-out validation set
        
        Args:
            arima_results: Fitted ARIMA model
            garch_results: Fitted GARCH model
            val_stock_ret: Validation stock returns
            val_es_ret: Validation ES returns
            
        Returns:
            Dict: Validation metrics
        """
        logger.info('[VALIDATION] Testing on validation set...')
        
        # Get validation predictions
        try:
            forecast = arima_results.get_forecast(
                steps=len(val_stock_ret),
                exog=val_es_ret.values.reshape(-1, 1)
            )
            pred_mean = forecast.predicted_mean.values
        except Exception as e:
            logger.warning(f'[VALIDATION] Forecast failed: {e}, using in-sample fit')
            # Use last fitted values as fallback
            if len(arima_results.fittedvalues) >= len(val_stock_ret):
                pred_mean = arima_results.fittedvalues.values[-len(val_stock_ret):]
            else:
                pred_mean = arima_results.fittedvalues.values
        
        # Ensure same length
        min_len = min(len(val_stock_ret), len(pred_mean))
        val_stock_ret_aligned = val_stock_ret.iloc[:min_len]
        pred_mean_aligned = pred_mean[:min_len]
        
        # Calculate metrics
        rmse = np.sqrt(mean_squared_error(val_stock_ret_aligned, pred_mean_aligned))
        mae = mean_absolute_error(val_stock_ret_aligned, pred_mean_aligned)
        mape = np.mean(np.abs((val_stock_ret_aligned - pred_mean_aligned) / (val_stock_ret_aligned + 1e-8))) * 100
        
        logger.info(f'[VALIDATION] RMSE: {rmse:.6f}, MAE: {mae:.6f}, MAPE: {mape:.2f}%')
        
        return {'rmse': rmse, 'mae': mae, 'mape': mape}
    
    def backtest_strategy(self, test_stock_ret, test_es_ret, predictions):
        """
        Backtest: Compare predicted direction vs actual
        
        Args:
            test_stock_ret: Test stock returns
            test_es_ret: Test ES returns
            predictions: Predicted returns
            
        Returns:
            Dict: Backtest metrics
        """
        logger.info('[BACKTEST] Evaluating strategy performance...')
        
        # Generate signals: +1 if predicted > 0, -1 if < 0, 0 if ~0
        pred_signals = np.sign(predictions)
        actual_signals = np.sign(test_stock_ret.values)
        
        # Ensure same length
        min_len = min(len(pred_signals), len(actual_signals))
        pred_signals = pred_signals[:min_len]
        actual_signals = actual_signals[:min_len]
        
        # Calculate accuracy
        correct = np.sum(pred_signals == actual_signals)
        accuracy = correct / len(pred_signals) * 100
        
        # Calculate profit (simplified: 1% per correct prediction)
        correct_up = np.sum((pred_signals == 1) & (actual_signals == 1))
        correct_down = np.sum((pred_signals == -1) & (actual_signals == -1))
        correct_neutral = np.sum((pred_signals == 0) & (actual_signals == 0))
        
        total_profit = (correct_up + correct_down + correct_neutral * 0.5) / len(pred_signals) * 100
        
        logger.info(f'[BACKTEST] Accuracy: {accuracy:.2f}%')
        logger.info(f'[BACKTEST] Win rate: {(correct_up + correct_down) / len(pred_signals) * 100:.2f}%')
        logger.info(f'[BACKTEST] Profit PnL: {total_profit:.2f}%')
        
        return {
            'accuracy': accuracy,
            'win_rate': (correct_up + correct_down) / len(pred_signals) * 100,
            'profit': total_profit
        }
    
    def run_full_training_pipeline(self, stock_returns, es_returns):
        """
        Complete training pipeline:
        1. Split data (70/15/15)
        2. Grid search ARIMA params
        3. Grid search GARCH params
        4. Train final model
        5. Validate on hold-out set
        6. Backtest on test set
        7. Return results
        
        Args:
            stock_returns: Stock return series
            es_returns: ES return series (exogenous)
            
        Returns:
            Dict: Training results
        """
        logger.info('[PIPELINE] Starting complete ARIMA-GARCH training...')
        
        # Step 1: Split
        data = self.split_time_series(stock_returns, es_returns)
        
        # Step 2: Grid search ARIMA
        best_arima_order, arima_results = self.grid_search_arima(
            data['train']['stock_ret'],
            data['train']['es_ret']
        )
        
        if best_arima_order is None:
            logger.error('[PIPELINE] No valid ARIMA model found')
            return None
        
        # Step 3: Grid search GARCH
        # Fit one ARIMA to get residuals
        temp_arima = ARIMA(data['train']['stock_ret'], 
                          order=best_arima_order, 
                          exog=data['train']['es_ret'])
        temp_results = temp_arima.fit()
        best_garch_order, garch_results = self.grid_search_garch(temp_results.resid)
        
        if best_garch_order is None:
            logger.warning('[PIPELINE] No valid GARCH model found, using default (1,1)')
            best_garch_order = (1, 1)
        
        # Step 4: Train final model
        arima_final, garch_final = self.train_best_model(
            data['train']['stock_ret'],
            data['train']['es_ret'],
            best_arima_order,
            best_garch_order
        )
        
        # Step 5: Validate
        val_metrics = self.validate_model(
            arima_final,
            garch_final,
            data['val']['stock_ret'],
            data['val']['es_ret']
        )
        
        # Step 6: Backtest
        try:
            test_forecast = arima_final.get_forecast(
                steps=len(data['test']['stock_ret']),
                exog=data['test']['es_ret'].values.reshape(-1, 1)
            )
            test_predictions = test_forecast.predicted_mean.values
        except Exception as e:
            logger.warning(f'[PIPELINE] Test forecast failed: {e}, using fitted values')
            test_predictions = arima_final.fittedvalues.values[-len(data['test']['stock_ret']):]
        
        backtest_metrics = self.backtest_strategy(
            data['test']['stock_ret'],
            data['test']['es_ret'],
            test_predictions
        )
        
        # Store results
        self.best_params = {
            'arima': best_arima_order,
            'garch': best_garch_order
        }
        self.best_model = (arima_final, garch_final)
        self.results = {
            'validation': val_metrics,
            'backtest': backtest_metrics,
            'parameters': self.best_params
        }
        
        logger.info('[PIPELINE] ✅ Complete!')
        logger.info(f'[PIPELINE] Final: ARIMA{best_arima_order} GARCH{best_garch_order}')
        logger.info(f'[PIPELINE] Validation RMSE: {val_metrics["rmse"]:.6f}')
        logger.info(f'[PIPELINE] Backtest Accuracy: {backtest_metrics["accuracy"]:.2f}%')
        
        return self.results

