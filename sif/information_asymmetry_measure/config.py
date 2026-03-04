# config.py
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    # Paths
    project_root: Path = Path(__file__).resolve().parent
    raw_dir: Path = project_root / "data" / "raw"
    out_dir: Path = project_root / "data" / "out"

    # Input (download from WRDS)
    svb_csv_filename: str = "svb_crsp_dsf.csv"

    # Query metadata (for sanity checks)
    permno_svb: int = 11786

    # Analysis window for plots/tables (can be narrower than file range)
    analysis_start: str = "2022-01-01"
    analysis_end: str = "2023-03-31"

    # Collapse event window for Silicon Valley Bank 3 important dates

    # These dates correspond to the critical public information releases
    # that triggered the rapid repricing and ultimate failure of SVB.
    #
    # 2023-03-08:
    #     SVB announced a $1.8B loss on its securities portfolio and
    #     an emergency capital raise. This was the first major public
    #     signal of balance sheet stress and duration risk realization.
    #
    # 2023-03-09:
    #     Large-scale depositor withdrawal (bank run). Market participants
    #     rapidly updated beliefs about solvency (ability to take a hit
    #     from liabilies) and liquidity risk.
    #
    # 2023-03-10:
    #     FDIC takeover and formal bank failure. Trading halted and
    #     delisting process initiated.
    #
    # These markers are used as vertical reference lines in plots to assess:
    #   - Whether microstructure stress (Amihud illiquidity) rose BEFORE
    #     public panic
    #   - Whether effective spreads widened ahead of collapse
    #   - Whether liquidity dried up prior to formal failure
    #
    # If IAM components spike before 2023-03-08, that provides evidence
    # of increasing information asymmetry prior to full price revelation.
    collapse_dates: tuple[str, ...] = (
        "2023-03-08",
        "2023-03-09",
        "2023-03-10",
    )

    @property
    def svb_csv_path(self) -> Path:
        return self.raw_dir / self.svb_csv_filename
