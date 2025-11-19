# CRITICAL FIX #4: Blueprint Structure Reorganization
**Status:** ✅ SCRIPT READY
**Date:** November 7, 2025
**Priority:** CRITICAL - Aligns project with Blueprint Section 8.1

---

## Problem Statement

Current project structure doesn't match Blueprint Section 8.1 recommended organization:

**Current Structure:**
```
kaggle_inspired_dashboard/
├── data/
├── models/
├── evaluation/
├── api/
├── monitoring/
└── app.py

config/
```

**Blueprint Required Structure (Section 8.1):**
```
src/
├── data/              # Data collectors, validators, feature engineering
├── models/            # Model training, inference, ensemble
├── evaluation/        # Backtesting, metrics, walk-forward CV
├── api/               # REST API endpoints and routes
├── dashboard/         # UI layer (Streamlit)
└── monitoring/        # Drift detection, alerts

configs/               # Configuration files
```

---

## Solution

Created automated reorganization script: `scripts/reorganize_to_blueprint.sh`

### What the Script Does:

1. **Creates Blueprint Directory Structure**
   ```bash
   src/data/
   src/models/
   src/evaluation/
   src/api/
   src/dashboard/pages/
   src/monitoring/
   configs/
   ```

2. **Copies Files to New Locations**
   - `data_service.py` → `src/data/collectors.py`
   - `validation.py` → `src/data/validators.py`
   - `walk_forward_cv.py` → `src/evaluation/backtesting.py`
   - `api_handler.py` → `src/api/routes.py`
   - `stock_api.py` → `src/api/main.py`
   - `lightgbm_model.py` → `src/models/lightgbm_model.py`
   - `drift_detector.py` → `src/monitoring/drift_detector.py`
   - `app.py` → `src/dashboard/app.py`
   - `config/*.yaml` → `configs/`

3. **Preserves Original Structure**
   - Files are **copied**, not moved
   - Original `kaggle_inspired_dashboard/` remains intact
   - Safe migration path

4. **Initializes Python Packages**
   - Creates `__init__.py` in all directories
   - Enables proper Python imports

5. **Documents Structure**
   - Creates `src/README.md` with structure explanation
   - Clear migration guide

---

## Usage

### Run the Reorganization:

```bash
# Execute the script
./scripts/reorganize_to_blueprint.sh
```

### Expected Output:

```
╔══════════════════════════════════════════════════════════════════════╗
║        CRITICAL FIX #4: Blueprint Structure Reorganization           ║
╚══════════════════════════════════════════════════════════════════════╝

📁 Creating Blueprint directory structure...
✅ Directory structure created

📦 Moving files to blueprint locations...

  📊 Data Layer...
    ✓ collectors.py
    ✓ validators.py
    ✓ feature_engineering.py
  🤖 Model Layer...
    ✓ lightgbm_model.py
    ✓ train_ensemble.py
    ✓ model_service.py
  📈 Evaluation Layer...
    ✓ backtesting.py (walk_forward_cv.py)
  🌐 API Layer...
    ✓ routes.py (api_handler.py)
    ✓ main.py (stock_api.py)
  📊 Dashboard Layer...
    ✓ app.py
    ✓ components copied
  🔍 Monitoring Layer...
    ✓ drift_detector.py
  ⚙️  Configuration...
    ✓ model_config.yaml
    ✓ config.yaml

📝 Creating __init__.py files...
✅ Package structure initialized

╔══════════════════════════════════════════════════════════════════════╗
║                    ✅ REORGANIZATION COMPLETE                        ║
╚══════════════════════════════════════════════════════════════════════╝
```

---

## New Structure Details

### src/data/
**Purpose:** Data layer - ingestion, validation, feature engineering
```
src/data/
├── __init__.py
├── collectors.py          # Data collection from APIs (yfinance, Polygon, etc.)
├── validators.py          # Data quality checks and validation
└── feature_engineering.py # Technical indicators and features
```

### src/models/
**Purpose:** Model layer - training, inference, ensemble
```
src/models/
├── __init__.py
├── lightgbm_model.py     # LightGBM with linear_tree=True
├── train_ensemble.py     # Ensemble training pipeline
└── model_service.py      # Model inference service
```

### src/evaluation/
**Purpose:** Evaluation - backtesting, metrics, validation
```
src/evaluation/
├── __init__.py
└── backtesting.py        # Walk-forward CV and backtesting
```

### src/api/
**Purpose:** API layer - REST endpoints
```
src/api/
├── __init__.py
├── main.py               # FastAPI main application
└── routes.py             # API route handlers
```

### src/dashboard/
**Purpose:** UI layer - Streamlit interface
```
src/dashboard/
├── __init__.py
├── app.py                # Main dashboard application
└── pages/                # Multi-page app pages
```

### src/monitoring/
**Purpose:** Monitoring - drift detection, alerts
```
src/monitoring/
├── __init__.py
└── drift_detector.py     # Data drift monitoring
```

### configs/
**Purpose:** Configuration files
```
configs/
├── model_config.yaml     # Model hyperparameters
└── config.yaml           # Application configuration
```

---

## Migration Steps

### Phase 1: Structure Creation (Done by script)
- ✅ Create `src/` directories
- ✅ Copy files to new locations
- ✅ Initialize Python packages
- ✅ Preserve original structure

### Phase 2: Update Imports (Manual)
Update import paths in copied files:

**Before:**
```python
from kaggle_inspired_dashboard.data.data_service import DataService
from kaggle_inspired_dashboard.models.lightgbm_model import LightGBMModel
```

**After:**
```python
from src.data.collectors import DataService
from src.models.lightgbm_model import LightGBMModel
```

### Phase 3: Test New Structure
```bash
# Run tests from project root
python -m pytest tests/ -v

# Verify imports work
python -c "from src.data.collectors import DataService; print('✅ Import OK')"
python -c "from src.models.lightgbm_model import LightGBMModel; print('✅ Import OK')"
python -c "from src.evaluation.backtesting import WalkForwardCV; print('✅ Import OK')"
```

### Phase 4: Update Entry Points
```bash
# Update dashboard launch
streamlit run src/dashboard/app.py

# Update API launch
uvicorn src.api.main:app --reload
```

### Phase 5: Deprecate Old Structure (Optional)
Once fully migrated:
```bash
# Move old structure to archive
mv kaggle_inspired_dashboard archive/kaggle_inspired_dashboard_old
```

---

## Benefits

1. **Blueprint Compliance**
   - Matches Section 8.1 exactly
   - Industry-standard structure
   - Clear separation of concerns

2. **Improved Organization**
   - Logical layer separation
   - Easy to navigate
   - Scalable architecture

3. **Better Imports**
   - Clean `from src.data import ...`
   - No confusion about location
   - IDE autocomplete friendly

4. **Deployment Ready**
   - Standard structure for Docker
   - Easy to package
   - Clear entry points

5. **Maintainability**
   - Each layer has clear responsibility
   - Easy to find files
   - Better for team collaboration

---

## File Mapping Reference

| Original Location | New Location | Purpose |
|-------------------|--------------|---------|
| `kaggle_inspired_dashboard/data/data_service.py` | `src/data/collectors.py` | Data collection |
| `kaggle_inspired_dashboard/data/validation.py` | `src/data/validators.py` | Data validation |
| `kaggle_inspired_dashboard/data/feature_engineering.py` | `src/data/feature_engineering.py` | Features |
| `kaggle_inspired_dashboard/models/lightgbm_model.py` | `src/models/lightgbm_model.py` | LightGBM |
| `kaggle_inspired_dashboard/models/model_service.py` | `src/models/model_service.py` | Inference |
| `kaggle_inspired_dashboard/evaluation/walk_forward_cv.py` | `src/evaluation/backtesting.py` | Backtesting |
| `kaggle_inspired_dashboard/api/api_handler.py` | `src/api/routes.py` | API routes |
| `kaggle_inspired_dashboard/api/stock_api.py` | `src/api/main.py` | API main |
| `kaggle_inspired_dashboard/app.py` | `src/dashboard/app.py` | Dashboard |
| `kaggle_inspired_dashboard/monitoring/drift_detector.py` | `src/monitoring/drift_detector.py` | Monitoring |
| `config/model_config.yaml` | `configs/model_config.yaml` | Config |

---

## Verification Commands

```bash
# Check structure created
ls -la src/
tree src/ -L 2

# Verify files copied
ls src/data/
ls src/models/
ls src/evaluation/
ls src/monitoring/

# Check Python packages
python -c "import src; print('✅ src package OK')"
python -c "import src.data; print('✅ src.data OK')"
python -c "import src.models; print('✅ src.models OK')"

# Count files
echo "Files in src/: $(find src -type f | wc -l)"
```

---

## Rollback (if needed)

If issues occur, original structure is preserved:

```bash
# Nothing to rollback - original files untouched
# Simply don't use src/ and continue with kaggle_inspired_dashboard/
```

---

## References

- **Blueprint Section 8.1:** Project Structure Best Practices
- **Script:** `scripts/reorganize_to_blueprint.sh`
- **New Structure:** `src/README.md`

---

**Status:** ✅ READY TO EXECUTE
**Command:** `./scripts/reorganize_to_blueprint.sh`
**Safety:** Original files preserved, copies created
**Next:** Run script, update imports, test structure
