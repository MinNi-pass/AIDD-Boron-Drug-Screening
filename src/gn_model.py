"""Graph neural network trainer for boron-focused activity regression.

This script converts molecular SMILES into PyTorch Geometric graphs and trains
an activity regression model. Node features are intentionally compact and
include atom type, total valence, and aromaticity, with boron using a dedicated
atom-type code.

Example:
    python src/gn_model.py --input cleaned_dataset.csv --target activity_value
"""

from __future__ import annotations

import argparse
import json
import logging
import random
from pathlib import Path

import pandas as pd
import torch
from rdkit import Chem
from sklearn.model_selection import train_test_split
from torch import nn

LOGGER = logging.getLogger("gn_model")
BORON_CODE = 100.0
DEFAULT_SMILES_COLUMNS = ("smiles", "SMILES", "canonical_smiles", "mol_smiles")

try:
    from torch_geometric.data import Data
    from torch_geometric.loader import DataLoader
    from torch_geometric.nn import GCNConv, global_mean_pool
except ImportError as exc:  # pragma: no cover
    Data = None
    DataLoader = None
    GCNConv = None
    global_mean_pool = None
    TORCH_GEOMETRIC_IMPORT_ERROR = exc
else:
    TORCH_GEOMETRIC_IMPORT_ERROR = None


def configure_logging(verbose: bool) -> None:
    """Configure root logging."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def choose_smiles_column(frame: pd.DataFrame) -> str:
    """Return a supported SMILES column name."""
    for column in DEFAULT_SMILES_COLUMNS:
        if column in frame.columns:
            return column
    raise ValueError(
        f"Input CSV must include one of these SMILES columns: {', '.join(DEFAULT_SMILES_COLUMNS)}"
    )


def atom_features(atom: Chem.Atom) -> list[float]:
    """Encode an atom with a dedicated boron type code."""
    atom_type = BORON_CODE if atom.GetAtomicNum() == 5 else float(atom.GetAtomicNum())
    return [atom_type, float(atom.GetTotalValence()), float(atom.GetIsAromatic())]


def smiles_to_graph(smiles: str, target_value: float) -> Data:
    """Convert a SMILES string into a PyG graph object."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES: {smiles}")

    node_feature_rows = [atom_features(atom) for atom in mol.GetAtoms()]
    edges: list[list[int]] = []
    for bond in mol.GetBonds():
        begin_idx = bond.GetBeginAtomIdx()
        end_idx = bond.GetEndAtomIdx()
        edges.append([begin_idx, end_idx])
        edges.append([end_idx, begin_idx])

    if not edges:
        edges = [[0, 0]]

    x = torch.tensor(node_feature_rows, dtype=torch.float32)
    edge_index = torch.tensor(edges, dtype=torch.long).t().contiguous()
    y = torch.tensor([float(target_value)], dtype=torch.float32)
    return Data(x=x, edge_index=edge_index, y=y)


def load_dataset(input_path: Path, target_column: str) -> list[Data]:
    """Load a molecular regression dataset from CSV."""
    frame = pd.read_csv(input_path)
    if target_column not in frame.columns:
        raise ValueError(f"Target column '{target_column}' is missing from {input_path}")

    smiles_column = choose_smiles_column(frame)
    frame = frame.dropna(subset=[smiles_column, target_column])

    dataset: list[Data] = []
    for row_index, row in frame.iterrows():
        try:
            graph = smiles_to_graph(str(row[smiles_column]), float(row[target_column]))
            graph.compound_id = str(row["compound_id"]) if "compound_id" in frame.columns else str(row_index)
            dataset.append(graph)
        except Exception as exc:
            LOGGER.warning("Skipping row %s due to graph conversion error: %s", row_index, exc)

    if len(dataset) < 10:
        raise ValueError("At least 10 valid molecules are required for GNN training.")
    return dataset


class GraphRegressor(nn.Module):
    """Compact graph convolution network for molecular regression."""

    def __init__(self, input_dim: int, hidden_dim: int = 64) -> None:
        super().__init__()
        self.node_encoder = nn.Sequential(nn.Linear(input_dim, hidden_dim), nn.ReLU())
        self.conv1 = GCNConv(hidden_dim, hidden_dim)
        self.conv2 = GCNConv(hidden_dim, hidden_dim)
        self.head = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Linear(hidden_dim // 2, 1),
        )

    def forward(self, data: Data) -> torch.Tensor:
        """Run a forward pass on a batch of molecular graphs."""
        x = self.node_encoder(data.x)
        x = torch.relu(self.conv1(x, data.edge_index))
        x = torch.relu(self.conv2(x, data.edge_index))
        pooled = global_mean_pool(x, data.batch)
        return self.head(pooled).view(-1)


def set_seed(seed: int) -> None:
    """Set random seeds for reproducible training."""
    random.seed(seed)
    torch.manual_seed(seed)


def evaluate(model: nn.Module, loader: DataLoader, device: torch.device) -> tuple[float, float]:
    """Evaluate MSE loss and RMSE on a dataloader."""
    loss_fn = nn.MSELoss()
    total_loss = 0.0
    total_items = 0

    model.eval()
    with torch.no_grad():
        for batch in loader:
            batch = batch.to(device)
            preds = model(batch)
            loss = loss_fn(preds, batch.y.view(-1))
            batch_size = batch.num_graphs
            total_loss += loss.item() * batch_size
            total_items += batch_size

    mse = total_loss / max(total_items, 1)
    rmse = float(torch.sqrt(torch.tensor(mse)).item())
    return mse, rmse


def train_model(
    dataset: list[Data],
    output_path: Path,
    epochs: int,
    batch_size: int,
    learning_rate: float,
    seed: int,
) -> dict[str, object]:
    """Train the GNN and persist the best checkpoint."""
    set_seed(seed)
    train_set, val_set = train_test_split(dataset, test_size=0.2, random_state=seed)
    train_loader = DataLoader(train_set, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_set, batch_size=batch_size, shuffle=False)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = GraphRegressor(input_dim=dataset[0].num_node_features).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    loss_fn = nn.MSELoss()

    best_val_rmse = float("inf")
    history: list[dict[str, float]] = []

    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        item_count = 0

        for batch in train_loader:
            batch = batch.to(device)
            optimizer.zero_grad()
            preds = model(batch)
            loss = loss_fn(preds, batch.y.view(-1))
            loss.backward()
            optimizer.step()
            running_loss += loss.item() * batch.num_graphs
            item_count += batch.num_graphs

        train_mse = running_loss / max(item_count, 1)
        val_mse, val_rmse = evaluate(model, val_loader, device)
        history.append(
            {
                "epoch": epoch,
                "train_mse": round(train_mse, 6),
                "val_mse": round(val_mse, 6),
                "val_rmse": round(val_rmse, 6),
            }
        )
        LOGGER.info(
            "Epoch %s/%s | train_mse=%.4f | val_mse=%.4f | val_rmse=%.4f",
            epoch,
            epochs,
            train_mse,
            val_mse,
            val_rmse,
        )

        if val_rmse < best_val_rmse:
            best_val_rmse = val_rmse
            output_path.parent.mkdir(parents=True, exist_ok=True)
            torch.save(
                {
                    "model_state_dict": model.state_dict(),
                    "input_dim": dataset[0].num_node_features,
                    "hidden_dim": 64,
                    "best_val_rmse": best_val_rmse,
                },
                output_path,
            )

    history_path = output_path.with_suffix(".metrics.json")
    history_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
    LOGGER.info("Saved model checkpoint to %s", output_path)
    LOGGER.info("Saved training metrics to %s", history_path)
    return {
        "best_val_rmse": best_val_rmse,
        "epochs": epochs,
        "model_path": str(output_path),
        "metrics_path": str(history_path),
    }


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI parser."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Input CSV containing SMILES and target values.")
    parser.add_argument("--target", required=True, help="Regression target column name.")
    parser.add_argument(
        "--output",
        default="01_AI_Models/checkpoints/gnn_regressor.pt",
        help="Model checkpoint output path.",
    )
    parser.add_argument("--epochs", type=int, default=50, help="Training epochs.")
    parser.add_argument("--batch-size", type=int, default=32, help="Batch size.")
    parser.add_argument("--lr", type=float, default=1e-3, help="Learning rate.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser


def main() -> int:
    """Entry point for training the graph regressor."""
    parser = build_parser()
    args = parser.parse_args()
    configure_logging(args.verbose)

    try:
        if TORCH_GEOMETRIC_IMPORT_ERROR is not None:
            raise ImportError(
                "torch-geometric is required for gn_model.py. Install it before running the trainer."
            ) from TORCH_GEOMETRIC_IMPORT_ERROR

        input_path = Path(args.input).expanduser().resolve()
        output_path = Path(args.output).expanduser().resolve()
        if not input_path.exists():
            raise FileNotFoundError(f"Input CSV does not exist: {input_path}")

        dataset = load_dataset(input_path, args.target)
        summary = train_model(
            dataset=dataset,
            output_path=output_path,
            epochs=args.epochs,
            batch_size=args.batch_size,
            learning_rate=args.lr,
            seed=args.seed,
        )
        LOGGER.info("Training completed: %s", summary)
        return 0
    except Exception as exc:
        LOGGER.exception("GNN training failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
