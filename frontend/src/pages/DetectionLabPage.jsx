import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  AudioWaveform,
  CheckCircle2,
  Download,
  FileAudio,
  Lock,
  ShieldAlert,
  UploadCloud,
} from 'lucide-react';
import { api } from '../services/api';
import { ClassificationBadge } from '../components/ClassificationBadge';
import { BaselineModelBanner } from '../components/BaselineModelBanner';

const ALLOWED_EXTS = ['.wav', '.mp3', '.flac', '.ogg', '.aiff'];
const MAX_MB = 25;

export function DetectionLabPage() {
  const fileInputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [retainAudio, setRetainAudio] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [stageText, setStageText] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  useEffect(() => {
    api
      .getPreferences()
      .then((p) => setRetainAudio(Boolean(p.retain_audio_consent)))
      .catch(() => {});
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleFileSelect = (file) => {
    setError('');
    setResult(null);
    if (!file) return;

    const lower = file.name.toLowerCase();
    const validExt = ALLOWED_EXTS.some((ext) => lower.endsWith(ext));
    if (!validExt) {
      setError(`Unsupported file extension. Allowed formats: ${ALLOWED_EXTS.join(', ')}`);
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(`File exceeds ${MAX_MB} MB upload limit.`);
      return;
    }

    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleAnalyze = async () => {
    if (!selectedFile) return;
    setError('');
    setUploading(true);
    setProgress(0);
    setStageText('Uploading recording securely...');

    try {
      const data = await api.uploadAudio(selectedFile, retainAudio, (pct) => {
        setProgress(pct);
        if (pct >= 100) {
          setStageText('Running Librosa preprocessing, MFCC extraction, and PyTorch VoiceGuardCNN inference...');
        }
      });
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      setStageText('');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">AI Voice Detection Lab</h1>
        <p className="text-xs text-slate-400 mt-0.5">
          Upload an audio recording for local spectral forensics, PyTorch deepfake screening, and known-threat matching.
        </p>
      </div>

      <BaselineModelBanner
        modelVersion={result?.model_version || 'v1.0.0-baseline'}
        isValidated={result?.is_validated_production ?? false}
      />

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Upload & Controls */}
        <div className="lg:col-span-5 soc-card-glow p-6 space-y-5">
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              handleFileSelect(e.dataTransfer.files?.[0]);
            }}
            onClick={() => fileInputRef.current?.click()}
            className="border-2 border-dashed border-slate-700 hover:border-cyan-400/70 rounded-xl p-8 text-center cursor-pointer bg-[#060913]/80 transition space-y-3"
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".wav,.mp3,.flac,.ogg,.aiff,audio/*"
              className="hidden"
              onChange={(e) => handleFileSelect(e.target.files?.[0])}
            />
            <div className="w-12 h-12 mx-auto rounded-full bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center text-cyan-400">
              <UploadCloud className="w-6 h-6" />
            </div>
            <div>
              <div className="text-sm font-medium text-white">Drop voice recording or click to browse</div>
              <div className="text-xs text-slate-400 mt-1">WAV, MP3, FLAC, OGG, AIFF • Max {MAX_MB} MB • 0.5s – 180s</div>
            </div>
          </div>

          {selectedFile && (
            <div className="p-4 rounded-xl bg-[#060913] border border-slate-800 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <FileAudio className="w-4 h-4 text-cyan-400 shrink-0" />
                  <span className="text-sm font-medium text-white truncate">{selectedFile.name}</span>
                </div>
                <span className="text-xs font-mono text-slate-400 shrink-0">
                  {(selectedFile.size / 1024).toFixed(1)} KB
                </span>
              </div>
              {previewUrl && <audio controls src={previewUrl} className="w-full h-9" />}
            </div>
          )}

          <label className="flex items-start gap-3 p-3.5 rounded-xl bg-[#060913] border border-slate-800 cursor-pointer">
            <input
              type="checkbox"
              checked={retainAudio}
              onChange={(e) => setRetainAudio(e.target.checked)}
              className="mt-1 accent-cyan-500"
            />
            <div className="text-xs">
              <div className="font-medium text-slate-200 flex items-center gap-1.5">
                <Lock className="w-3.5 h-3.5 text-cyan-400" />
                Consent to encrypted audio retention
              </div>
              <div className="text-slate-400 mt-0.5">
                Off by default. When enabled, audio is AES-256 encrypted on disk for later playback until retention expires.
              </div>
            </div>
          </label>

          {error && (
            <div className="rounded-lg bg-red-500/10 border border-red-500/30 p-3 text-xs text-red-300 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {uploading && (
            <div className="space-y-2">
              <div className="flex justify-between text-xs font-mono text-cyan-300">
                <span>{stageText}</span>
                <span>{progress}%</span>
              </div>
              <div className="w-full h-2 rounded-full bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-blue-500 to-cyan-400 transition-all duration-200"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>
          )}

          <button
            onClick={handleAnalyze}
            disabled={!selectedFile || uploading}
            className="w-full soc-btn-primary py-3"
          >
            <AudioWaveform className="w-4 h-4" />
            {uploading ? 'Analyzing Audio...' : 'Run AI Voice Detection'}
          </button>
        </div>

        {/* Detection Output */}
        <div className="lg:col-span-7 soc-card p-6">
          {!result ? (
            <div className="h-full min-h-[340px] flex flex-col items-center justify-center text-center space-y-3 text-slate-500">
              <ShieldAlert className="w-10 h-10 text-slate-700" />
              <div className="text-sm font-medium text-slate-300">Awaiting Audio Sample</div>
              <p className="text-xs max-w-md">
                Upload a recording and click &ldquo;Run AI Voice Detection&rdquo; to inspect calibrated model
                predictions, SHA-256/acoustic match warnings, and recommended verification steps.
              </p>
            </div>
          ) : (
            <div className="space-y-5">
              {/* Known Match Warning */}
              {result.match_warning?.matched && (
                <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-xs text-red-200 flex items-start gap-3">
                  <AlertTriangle className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold text-red-300">
                      Previous Recording Match ({result.match_warning.match_type})
                    </div>
                    <p className="mt-1 leading-relaxed">{result.match_warning.warning_message}</p>
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-800">
                <div>
                  <div className="text-xs font-mono text-slate-400">CLASSIFICATION VERDICT</div>
                  <div className="mt-1.5">
                    <ClassificationBadge classification={result.classification} />
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-xs font-mono text-slate-400">CONFIDENCE SCORE</div>
                  <div className="text-3xl font-bold font-mono text-white">
                    {(result.confidence_score * 100).toFixed(1)}%
                  </div>
                </div>
              </div>

              <div className="grid sm:grid-cols-3 gap-3 text-xs font-mono">
                <div className="p-3 rounded-lg bg-[#060913] border border-slate-800">
                  <div className="text-slate-500">STATUS</div>
                  <div className="text-slate-100 mt-0.5">{result.analysis_status}</div>
                </div>
                <div className="p-3 rounded-lg bg-[#060913] border border-slate-800">
                  <div className="text-slate-500">ACTIVE DURATION</div>
                  <div className="text-slate-100 mt-0.5">{result.duration_seconds}s</div>
                </div>
                <div className="p-3 rounded-lg bg-[#060913] border border-slate-800">
                  <div className="text-slate-500">MODEL VERSION</div>
                  <div className="text-cyan-300 mt-0.5">{result.model_version}</div>
                </div>
                <div className="p-3 rounded-lg bg-[#060913] border border-slate-800">
                  <div className="text-slate-500">FORMAT / CODEC</div>
                  <div className="text-slate-100 mt-0.5 truncate">
                    {result.audio_metadata?.detected_container} ({result.audio_metadata?.sample_rate} Hz)
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-[#060913] border border-slate-800">
                  <div className="text-slate-500">FILE SIZE</div>
                  <div className="text-slate-100 mt-0.5">
                    {((result.audio_metadata?.file_size_bytes || 0) / 1024).toFixed(1)} KB
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-[#060913] border border-slate-800">
                  <div className="text-slate-500">TIMESTAMP</div>
                  <div className="text-slate-100 mt-0.5 truncate">
                    {new Date(result.created_at).toLocaleTimeString()}
                  </div>
                </div>
              </div>

              <div className="space-y-3">
                <div className="p-4 rounded-xl bg-[#060913] border border-slate-800 space-y-1.5">
                  <div className="text-xs font-mono text-cyan-400">TECHNICAL EXPLANATION</div>
                  <p className="text-sm text-slate-300 leading-relaxed">{result.report?.summary_explanation}</p>
                </div>

                <div className="p-4 rounded-xl bg-blue-950/30 border border-blue-500/30 space-y-1.5">
                  <div className="text-xs font-mono text-blue-300 flex items-center gap-1.5">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    RECOMMENDED SECURITY ACTION
                  </div>
                  <p className="text-sm text-slate-200 leading-relaxed">{result.report?.recommended_action}</p>
                </div>
              </div>

              <div className="flex flex-wrap gap-3 pt-2">
                <Link to={`/analysis/${result.id}`} className="soc-btn-primary">
                  <AudioWaveform className="w-4 h-4" />
                  Open Spectrogram &amp; Audio Analysis
                </Link>
                <button onClick={() => api.exportReport(result.id, 'json')} className="soc-btn-secondary">
                  <Download className="w-4 h-4" />
                  Export JSON Report
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
