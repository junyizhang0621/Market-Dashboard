from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from .config import DATA_DIR


class LocalStore:
    def __init__(self, root: Path = DATA_DIR) -> None:
        self.root = root
        self.inputs = root / "inputs"
        self.raw = root / "raw"
        self.processed = root / "processed"
        self.analytics = root / "analytics"
        self.logs = root / "logs"
        for path in [self.inputs, self.raw, self.processed, self.analytics, self.logs]:
            path.mkdir(parents=True, exist_ok=True)

    def holdings_path(self) -> Path:
        return self.processed / "holdings.parquet"

    def prices_path(self) -> Path:
        return self.processed / "prices.parquet"

    def analytics_path(self) -> Path:
        return self.analytics / "latest.parquet"

    def metadata_path(self) -> Path:
        return self.analytics / "metadata.json"

    def macro_prices_path(self) -> Path:
        return self.processed / "macro_prices.parquet"

    def macro_rates_path(self) -> Path:
        return self.processed / "macro_rates.parquet"

    def macro_analytics_path(self) -> Path:
        return self.analytics / "macro_latest.parquet"

    def macro_metadata_path(self) -> Path:
        return self.analytics / "macro_metadata.json"

    def write_frame(self, path: Path, frame: pd.DataFrame) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(path, index=False)

    def read_frame(self, path: Path) -> pd.DataFrame:
        if not path.exists():
            return pd.DataFrame()
        return pd.read_parquet(path)

    def log(self, message: str) -> None:
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with (self.logs / "runs.log").open("a", encoding="utf-8") as handle:
            handle.write(f"{stamp} {message}\n")
