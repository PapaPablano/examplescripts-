import json
import logging
from typing import Dict, List

try:
    from botocore.exceptions import ClientError  # type: ignore
except Exception:
    ClientError = Exception  # type: ignore

# Optional local mock (FastAPI)
FastAPI = None
uvicorn = None
try:
    from fastapi import FastAPI as _FastAPI
    import uvicorn as _uvicorn
    FastAPI = _FastAPI
    uvicorn = _uvicorn
    FASTAPI_AVAILABLE = True
except Exception:
    FASTAPI_AVAILABLE = False

logger = logging.getLogger(__name__)

# Default region; override via AWS_REGION env if needed
ENDPOINT_NAME = 'supertrend-predictor-endpoint'  # Set your deployed endpoint name


def predict_multi_symbol(symbols: List[str], timeframes: List[str] | None = None) -> Dict[str, Dict]:
    """Call SageMaker /predict endpoint with list of symbols and timeframes.

    Args:
        symbols: e.g., ["CRWD", "NVDA"]
        timeframes: e.g., ["1d"] (defaults to ["1d"]) if None

    Returns:
        Dict like {"CRWD": {"1d": {"factor": 2.8, "score": 6}}}
    """
    if timeframes is None:
        timeframes = ["1d"]

    payload = json.dumps({
        'symbols': symbols,
        'timeframes': timeframes,
        'days': 730,
    })

    try:
        # Lazy import to avoid hard dep when unused
        import boto3  # type: ignore
        sagemaker = boto3.client('sagemaker-runtime', region_name='us-east-1')
        response = sagemaker.invoke_endpoint(
            EndpointName=ENDPOINT_NAME,
            ContentType='application/json',
            Body=payload,
        )
        result = json.loads(response['Body'].read().decode())
        logger.info(f"[SAGEMAKER] Predicted for {len(symbols)} symbols: {list(result.keys())}")
        return result
    except ClientError as e:
        logger.error(f"[SAGEMAKER] Endpoint error: {e}")
        return {}
    except Exception as e:
        logger.error(f"[SAGEMAKER] Unexpected error: {e}")
        return {}


# Local mock (if no SageMaker: FastAPI proxy for testing)
if FASTAPI_AVAILABLE and FastAPI is not None:
    app = FastAPI()

    @app.post("/predict")
    def mock_predict(body: Dict):
        symbols = body.get('symbols', [])
        tfs = body.get('timeframes', ['1d'])
        preds: Dict[str, Dict] = {}
        for sym in symbols:
            preds[sym] = {}
            for tf in tfs:
                preds[sym][tf] = {
                    'factor': 2.5 + (abs(hash((sym, tf))) % 30) / 10.0 / 10.0 * 10,  # 2.5-5.5
                    'score': 5 + (abs(hash(sym)) % 5)  # 5-9
                }
        return preds

    if __name__ == '__main__' and uvicorn is not None:
        uvicorn.run(app, host='0.0.0.0', port=8000)
