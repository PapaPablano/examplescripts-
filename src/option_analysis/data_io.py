"""
Centralized Data I/O Layer for Efficient Data Handling

Provides standardized read/write operations with automatic CSV→Parquet caching,
memory optimization, and incremental data loading capabilities.

Author: ML Analysis Platform Team
Date: October 28, 2025
"""

from __future__ import annotations
from pathlib import Path
from typing import Optional, Sequence, Union
import pandas as pd
import numpy as np
import logging
from datetime import datetime
import hashlib

logger = logging.getLogger(__name__)


class DataIO:
    """
    Centralized data I/O manager with intelligent caching and format conversion.
    
    Features:
    - Automatic CSV→Parquet conversion and caching
    - Memory-efficient data types (downcasting)
    - Incremental data loading by timestamp
    - Consistent path handling
    - Metadata tracking
    """
    
    def __init__(self, base: Union[str, Path] = "."):
        """
        Initialize DataIO manager.
        
        Args:
            base: Base directory path (project root)
        """
        self.base = Path(base).resolve()
        self._cache_dir = self.base / ".cache" / "parquet"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"DataIO initialized with base: {self.base}")
        logger.info(f"Parquet cache directory: {self._cache_dir}")
    
    def _to_parquet_path(self, csv_path: Path) -> Path:
        """
        Convert CSV path to corresponding Parquet cache path.
        
        Args:
            csv_path: Path to CSV file
            
        Returns:
            Path to Parquet cache file
        """
        path = Path(csv_path)
        
        # Create cache path based on original file location
        # Use hash of absolute path to avoid conflicts
        path_hash = hashlib.md5(str(path.absolute()).encode()).hexdigest()[:8]
        cache_name = f"{path.stem}_{path_hash}.parquet"
        
        return self._cache_dir / cache_name
    
    def _should_use_cache(self, csv_path: Path, parquet_path: Path) -> bool:
        """
        Determine if cached Parquet file should be used.
        
        Args:
            csv_path: Original CSV file path
            parquet_path: Cached Parquet file path
            
        Returns:
            True if cache is valid, False otherwise
        """
        if not parquet_path.exists():
            return False
        
        if not csv_path.exists():
            # CSV doesn't exist but cache does - use cache
            return True
        
        # Check if cache is newer than source
        csv_mtime = csv_path.stat().st_mtime
        parquet_mtime = parquet_path.stat().st_mtime
        
        return parquet_mtime >= csv_mtime
    
    def _optimize_dtypes(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Optimize DataFrame memory usage by downcasting numeric types.
        
        Args:
            df: Input DataFrame
            
        Returns:
            Optimized DataFrame
        """
        original_mem = df.memory_usage(deep=True).sum() / 1024**2
        
        # Downcast floats
        float_cols = df.select_dtypes(include=['float']).columns
        for col in float_cols:
            df[col] = pd.to_numeric(df[col], downcast='float')
        
        # Downcast integers
        int_cols = df.select_dtypes(include=['int']).columns
        for col in int_cols:
            df[col] = pd.to_numeric(df[col], downcast='integer')
        
        # Convert object columns to category if cardinality is low
        obj_cols = df.select_dtypes(include=['object']).columns
        for col in obj_cols:
            if df[col].nunique() / len(df) < 0.5:  # Less than 50% unique
                df[col] = df[col].astype('category')
        
        optimized_mem = df.memory_usage(deep=True).sum() / 1024**2
        reduction_pct = (1 - optimized_mem / original_mem) * 100
        
        logger.debug(f"Memory optimization: {original_mem:.2f}MB → {optimized_mem:.2f}MB "
                    f"({reduction_pct:.1f}% reduction)")
        
        return df
    
    def read_auto(self, 
                  path: Union[str, Path], 
                  usecols: Optional[Sequence[str]] = None,
                  optimize_memory: bool = True,
                  force_reload: bool = False) -> pd.DataFrame:
        """
        Intelligently read data with automatic format detection and caching.
        
        Args:
            path: Path to data file (CSV or Parquet)
            usecols: Optional list of columns to read
            optimize_memory: Whether to optimize memory usage
            force_reload: Force reload from source (ignore cache)
            
        Returns:
            DataFrame with data
        """
        path = Path(path)
        
        if not path.is_absolute():
            path = self.base / path
        
        logger.info(f"Reading data from: {path}")
        
        # If already Parquet, read directly
        if path.suffix.lower() == '.parquet':
            df = pd.read_parquet(path, columns=usecols)
            logger.info(f"Loaded {len(df)} rows from Parquet")
            return df
        
        # For CSV, check cache
        if path.suffix.lower() == '.csv':
            parquet_path = self._to_parquet_path(path)
            
            # Use cache if valid and not forcing reload
            if not force_reload and self._should_use_cache(path, parquet_path):
                logger.info(f"Using cached Parquet: {parquet_path}")
                df = pd.read_parquet(parquet_path, columns=usecols)
                logger.info(f"Loaded {len(df)} rows from cache")
                return df
            
            # Read CSV
            logger.info("Reading CSV (no valid cache)...")
            df = pd.read_csv(path, usecols=usecols)
            
            # Optimize memory if requested
            if optimize_memory:
                df = self._optimize_dtypes(df)
            
            # Cache as Parquet
            try:
                df.to_parquet(parquet_path, index=False, compression='snappy')
                logger.info(f"Cached to Parquet: {parquet_path}")
            except Exception as e:
                logger.warning(f"Failed to cache Parquet: {e}")
            
            logger.info(f"Loaded {len(df)} rows from CSV")
            return df
        
        raise ValueError(f"Unsupported file format: {path.suffix}")
    
    def write_parquet(self, 
                     df: pd.DataFrame, 
                     path: Union[str, Path],
                     optimize_memory: bool = True,
                     compression: str = 'snappy') -> Path:
        """
        Write DataFrame to Parquet with optimization.
        
        Args:
            df: DataFrame to write
            path: Output path
            optimize_memory: Whether to optimize before writing
            compression: Compression algorithm ('snappy', 'gzip', 'brotli')
            
        Returns:
            Path to written file
        """
        path = Path(path)
        
        if not path.is_absolute():
            path = self.base / path
        
        # Create directory if needed
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Optimize if requested
        if optimize_memory:
            df = self._optimize_dtypes(df)
        
        # Write Parquet
        df.to_parquet(path, index=False, compression=compression)
        
        file_size_mb = path.stat().st_size / 1024**2
        logger.info(f"Wrote {len(df)} rows to {path} ({file_size_mb:.2f}MB)")
        
        return path
    
    def append_incremental_by_timestamp(self, 
                                       existing_path: Union[str, Path],
                                       new_data_path: Union[str, Path],
                                       timestamp_col: str = 'timestamp',
                                       deduplicate: bool = True) -> Path:
        """
        Append new data incrementally based on timestamp.
        
        Only adds rows with timestamps newer than the latest in existing data.
        
        Args:
            existing_path: Path to existing Parquet file
            new_data_path: Path to new data (CSV or Parquet)
            timestamp_col: Name of timestamp column
            deduplicate: Whether to remove duplicate timestamps
            
        Returns:
            Path to updated file
        """
        existing_path = Path(existing_path)
        new_data_path = Path(new_data_path)
        
        if not existing_path.is_absolute():
            existing_path = self.base / existing_path
        if not new_data_path.is_absolute():
            new_data_path = self.base / new_data_path
        
        logger.info(f"Incremental update: {existing_path}")
        
        # Load new data
        new_df = self.read_auto(new_data_path)
        
        # Ensure timestamp column exists
        if timestamp_col not in new_df.columns:
            raise ValueError(f"Timestamp column '{timestamp_col}' not found in new data")
        
        # Parse timestamps if needed
        if not pd.api.types.is_datetime64_any_dtype(new_df[timestamp_col]):
            new_df[timestamp_col] = pd.to_datetime(new_df[timestamp_col])
        
        # Load existing data if it exists
        if existing_path.exists():
            existing_df = pd.read_parquet(existing_path)
            
            if timestamp_col not in existing_df.columns:
                raise ValueError(f"Timestamp column '{timestamp_col}' not found in existing data")
            
            if not pd.api.types.is_datetime64_any_dtype(existing_df[timestamp_col]):
                existing_df[timestamp_col] = pd.to_datetime(existing_df[timestamp_col])
            
            # Find latest timestamp in existing data
            last_ts = existing_df[timestamp_col].max()
            logger.info(f"Latest existing timestamp: {last_ts}")
            
            # Filter new data to only rows after last timestamp
            incremental_df = new_df[new_df[timestamp_col] > last_ts].copy()
            
            if incremental_df.empty:
                logger.info("No new data to append")
                return existing_path
            
            logger.info(f"Appending {len(incremental_df)} new rows")
            
            # Combine
            combined_df = pd.concat([existing_df, incremental_df], axis=0, ignore_index=True)
        else:
            logger.info("Creating new file with all data")
            combined_df = new_df.copy()
        
        # Deduplicate if requested
        if deduplicate:
            original_len = len(combined_df)
            combined_df = combined_df.drop_duplicates(subset=[timestamp_col], keep='last')
            if len(combined_df) < original_len:
                logger.info(f"Removed {original_len - len(combined_df)} duplicate timestamps")
        
        # Sort by timestamp
        combined_df = combined_df.sort_values(timestamp_col).reset_index(drop=True)
        
        # Write back
        self.write_parquet(combined_df, existing_path)
        
        logger.info(f"Incremental update complete: {len(combined_df)} total rows")
        
        return existing_path
    
    def clear_cache(self, pattern: Optional[str] = None):
        """
        Clear Parquet cache files.
        
        Args:
            pattern: Optional glob pattern to match specific files
        """
        if pattern:
            files = list(self._cache_dir.glob(pattern))
        else:
            files = list(self._cache_dir.glob('*.parquet'))
        
        for file in files:
            file.unlink()
            logger.info(f"Deleted cache file: {file.name}")
        
        logger.info(f"Cleared {len(files)} cache files")
    
    def get_cache_info(self) -> dict:
        """
        Get information about cache directory.
        
        Returns:
            Dictionary with cache statistics
        """
        cache_files = list(self._cache_dir.glob('*.parquet'))
        total_size = sum(f.stat().st_size for f in cache_files)
        
        return {
            'cache_dir': str(self._cache_dir),
            'num_files': len(cache_files),
            'total_size_mb': total_size / 1024**2,
            'files': [f.name for f in cache_files]
        }


# Global instance for convenience
_global_dio = None

def get_data_io(base: Union[str, Path] = ".") -> DataIO:
    """
    Get or create global DataIO instance.
    
    Args:
        base: Base directory path
        
    Returns:
        DataIO instance
    """
    global _global_dio
    if _global_dio is None:
        _global_dio = DataIO(base=base)
    return _global_dio
