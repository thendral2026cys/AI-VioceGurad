# Datasets Documentation (`datasets/`)

## Why External Speech Deepfake Datasets Are Required for Production Validation
Audio deepfake detection generalizes poorly if trained only on synthetic toy waveforms or a single TTS engine. For validated real-world performance, the `VoiceGuardCNN` model must be trained and evaluated on speaker-disjoint, generator-disjoint public benchmarks.

## Recommended Properly Licensed Datasets

1. **ASVspoof 2019 (Logical Access - LA)**
   - **Source**: University of Edinburgh / ASVspoof Consortium (`https://datashare.ed.ac.uk/handle/10283/3336`)
   - **License**: ODC-By / Academic research & evaluation license
   - **Contents**: Genuine human speech (VCTK speakers) vs. 19 TTS and Voice Conversion (VC) spoofing algorithms across strict train/dev/eval speaker-disjoint splits.
2. **ASVspoof 2021 (LA & Deepfake - DF)**
   - **Source**: Zenodo / ASVspoof Consortium (`https://www.asvspoof.org/index2021.html`)
   - **Contents**: Adds real telephony codecs (G.711, Opus) and lossy audio compression (MP3, AAC) to test robustness against channel degradation.
3. **WaveFake**
   - **Source**: Zenodo (`https://zenodo.org/record/5642694`)
   - **License**: Creative Commons / Research
   - **Contents**: Multi-architectural neural vocoder fakes (MelGAN, Parallel WaveGAN, HiFi-GAN, WaveGlow, FullBand-MelGAN) vs. LJSpeech/JSUT genuine audio.
4. **In-the-Wild Audio Deepfake Dataset**
   - **Source**: Fraunhofer AISEC (`https://deepfake-total.com/in_the_wild`)
   - **Contents**: Real-world celebrity/public figure genuine vs. spoofed clips with realistic background noise and recording variability.

## Local Prototype Baseline Dataset Policy
Because multi-gigabyte external datasets (ASVspoof ~7+ GB, WaveFake ~13+ GB) are not bundled in this repository and exceed local workspace distribution limits:
- This prototype includes a reproducible **Controlled Baseline Corpus Generator & Trainer** (`backend/ai_engine/train_baseline.py`) that builds a speaker/utterance-disjoint train/validation/test split from real multi-voice speech synthesis + acoustic human-vocal modulation benchmarks and evaluates real `VoiceGuardCNN` weights (`models/voiceguard_cnn_v1.0.0-baseline.pt`).
- The model registry explicitly flags `is_validated_production = False` on the baseline model so users and reviewers clearly distinguish the working local baseline from an ASVspoof-validated production model.

## Integrating External Datasets
Place extracted audio into:
```
datasets/
├── train/
│   ├── genuine/   (*.wav, *.flac, *.mp3)
│   └── synthetic/ (*.wav, *.flac, *.mp3)
├── val/
│   ├── genuine/
│   └── synthetic/
└── test/
    ├── genuine/
    └── synthetic/
```
Then run:
```powershell
cd backend
.\.venv\Scripts\python.exe -m ai_engine.train_baseline --data-dir ..\datasets --version v1.1.0-asvspoof --epochs 20
```
