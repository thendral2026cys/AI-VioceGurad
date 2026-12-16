"""PyTorch Dual-Branch Acoustic + Log-Mel CNN model for AI Voice Cloning Detection."""

from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn


class VoiceGuardCNN(nn.Module):
    """
    Lightweight dual-branch classifier:
      - Spectral branch: 4-block 2D CNN over (1, 64, 128) Log-Mel Spectrogram
      - Forensic branch: 2-layer MLP over 16 standardized acoustic features
    Outputs a single raw logit (positive -> synthetic / potentially AI-generated).
    """

    def __init__(self, num_acoustic_features: int = 16):
        super().__init__()
        self.spectral_net = nn.Sequential(
            nn.Conv2d(1, 24, kernel_size=3, padding=1),
            nn.BatchNorm2d(24),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(24, 48, kernel_size=3, padding=1),
            nn.BatchNorm2d(48),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(48, 96, kernel_size=3, padding=1),
            nn.BatchNorm2d(96),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(96, 128, kernel_size=3, padding=1),
            nn.BatchNorm2d(128),
            nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.acoustic_net = nn.Sequential(
            nn.Linear(num_acoustic_features, 32),
            nn.BatchNorm1d(32),
            nn.ReLU(inplace=True),
            nn.Dropout(0.15),
            nn.Linear(32, 32),
            nn.ReLU(inplace=True),
        )
        self.classifier = nn.Sequential(
            nn.Dropout(0.25),
            nn.Linear(128 + 32, 64),
            nn.ReLU(inplace=True),
            nn.Linear(64, 1),
        )

    def forward(self, mel_spec: torch.Tensor, acoustic_feats: torch.Tensor) -> torch.Tensor:
        s = self.spectral_net(mel_spec).flatten(1)
        a = self.acoustic_net(acoustic_feats)
        fused = torch.cat([s, a], dim=1)
        return self.classifier(fused).squeeze(-1)


def save_checkpoint(
    path: Path,
    model: VoiceGuardCNN,
    *,
    feature_mean: np.ndarray,
    feature_std: np.ndarray,
    temperature: float,
    version: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model_state_dict": model.state_dict(),
        "feature_mean": feature_mean.astype(np.float32),
        "feature_std": feature_std.astype(np.float32),
        "temperature": float(temperature),
        "version": version,
        "metadata": metadata or {},
    }
    torch.save(payload, path)


def load_checkpoint(path: Path, device: Optional[torch.device] = None) -> Tuple[VoiceGuardCNN, Dict[str, Any]]:
    target_device = device or torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ckpt = torch.load(path, map_location=target_device, weights_only=False)
    model = VoiceGuardCNN()
    model.load_state_dict(ckpt["model_state_dict"])
    model.to(target_device)
    model.eval()
    return model, ckpt
