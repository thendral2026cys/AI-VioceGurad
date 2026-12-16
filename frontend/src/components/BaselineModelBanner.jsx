import { Info } from 'lucide-react';

export function BaselineModelBanner({ modelVersion, isValidated }) {
  if (isValidated) return null;
  return (
    <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-200 flex items-start gap-3">
      <Info className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
      <div>
        <span className="font-semibold text-amber-300">
          Experimental Baseline Model ({modelVersion || 'v1.0.0-baseline'}):
        </span>{' '}
        Inference runs locally on PyTorch <code className="font-mono text-amber-100">VoiceGuardCNN</code> trained on a
        controlled acoustic &amp; TTS benchmark. It has not yet been validated on external speaker-disjoint datasets
        (ASVspoof 2019/2021 LA, WaveFake). Always treat detections as risk indicators and verify independently.
      </div>
    </div>
  );
}
