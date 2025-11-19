import sys
sys.path.insert(0, '.')

from main_production_system.dashboard.core.data_pipeline import get_data_and_features
from main_production_system.dashboard.core.model_manager import (
    load_ml_models,
    get_model_status,
    prepare_features_for_inference,
    predict_signal,
    signal_to_action,
    format_prediction_result,
)

print("\n" + "="*70)
print("PHASE 3 VALIDATION TEST SUITE - Model Loading & Inference")
print("="*70)

# TEST 1: Model loading
print("\n[TEST 1] Model loading...")
try:
    models = load_ml_models()
    status = get_model_status(models)
    assert status['models_loaded'] > 0, "No models loaded"
    print(f"✅ TEST 1 PASSED: {status['models_loaded']} models loaded - {status['message']}")
except Exception as e:
    print(f"❌ TEST 1 FAILED: {e}")

# TEST 2: Model status
print("\n[TEST 2] Model status reporting...")
try:
    assert status['inference_available'], "Inference not available"
    assert 'xgboost_ready' in status
    assert 'ensemble_ready' in status
    print(f"✅ TEST 2 PASSED: Status ready - {status}")
except Exception as e:
    print(f"❌ TEST 2 FAILED: {e}")

# TEST 3: Feature preparation
print("\n[TEST 3] Feature preparation for inference...")
try:
    df_raw, df_features = get_data_and_features('AAPL', '1d', 30)
    df_prep = prepare_features_for_inference(df_features, drop_ohlcv=True)
    assert len(df_prep) > 0, "Prepared features empty"
    assert 'Date' not in df_prep.columns, "Date not dropped"
    assert df_prep.isna().sum().sum() == 0, "NaN still present"
    print(f"✅ TEST 3 PASSED: Features prepared {df_features.shape} → {df_prep.shape}")
except Exception as e:
    print(f"❌ TEST 3 FAILED: {e}")

# TEST 4: Signal prediction
print("\n[TEST 4] Signal prediction...")
try:
    pred = predict_signal(df_features, models)
    assert 'signal' in pred, "Missing signal"
    assert pred['signal'] in [-1, 0, 1], f"Invalid signal: {pred['signal']}"
    assert 0 <= pred['confidence'] <= 1, f"Invalid confidence: {pred['confidence']}"
    assert pred['model_used'] is not None, "Model used not identified"
    print(f"✅ TEST 4 PASSED: Signal={pred['signal']}, Confidence={pred['confidence']:.2f}, Model={pred['model_used']}")
except Exception as e:
    print(f"❌ TEST 4 FAILED: {e}")

# TEST 5: Signal interpretation
print("\n[TEST 5] Signal interpretation...")
try:
    actions = [signal_to_action(-1), signal_to_action(0), signal_to_action(1)]
    assert actions == ['SELL', 'HOLD', 'BUY'], f"Invalid actions: {actions}"
    print(f"✅ TEST 5 PASSED: Signal→Action mapping correct: {actions}")
except Exception as e:
    print(f"❌ TEST 5 FAILED: {e}")

# TEST 6: Formatted prediction
print("\n[TEST 6] Formatted prediction result...")
try:
    formatted = format_prediction_result(pred)
    assert 'action' in formatted
    assert 'confidence' in formatted
    assert 'timestamp' in formatted
    assert formatted['action'] in ['BUY', 'SELL', 'HOLD']
    assert '%' in formatted['confidence']
    print(f"✅ TEST 6 PASSED: {formatted['action']} at {formatted['confidence']} confidence")
except Exception as e:
    print(f"❌ TEST 6 FAILED: {e}")

print("\n" + "="*70)
print("PHASE 3 VALIDATION COMPLETE")
print("="*70 + "\n")

