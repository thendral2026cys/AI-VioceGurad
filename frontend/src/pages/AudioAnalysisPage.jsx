import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AudioWaveform, Download, Mic } from 'lucide-react';
import { api } from '../services/api';
import { ClassificationBadge } from '../components/ClassificationBadge';
import {
  FrequencySpectrumChart,
  MfccHeatmapCanvas,
  SpectrogramCanvas,
  WaveformCanvas,
} from '../charts/AudioVisualizers';

export function AudioAnalysisPage() {
  const { id } = useParams();
  const [detail, setDetail] = useState(null);
  const [audioUrl, setAudioUrl] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    let objectUrl = null;

    async function load() {
      setLoading(true);
      setError('');
      try {
        let targetId = id;
        if (!targetId) {
          const hist = await api.getHistory({ page: 1, page_size: 1 });
          if (!hist.items.length) {
            setDetail(null);
            setLoading(false);
            return;
          }
          targetId = hist.items[0].id;
        }
        const d = await api.getDetection(targetId);
        if (!active) return;
        setDetail(d);

        if (d.is_retained) {
          try {
            objectUrl = await api.fetchRetainedAudioUrl(targetId);
            if (active) setAudioUrl(objectUrl);
          } catch {
            if (active) setAudioUrl(null);
          }
        }
      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    }

    load();
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [id]);

  if (loading) {
    return <div className="text-sm font-mono text-cyan-400 py-12 text-center">Loading audio forensics...</div>;
  }
  if (error) {
    return <div className="soc-card p-6 text-red-400 text-sm">{error}</div>;
  }
  if (!detail) {
    return (
      <div className="soc-card p-10 text-center space-y-4">
        <AudioWaveform className="w-10 h-10 text-slate-600 mx-auto" />
        <div className="text-base font-semibold text-white">No Analyzed Recording Selected</div>
        <p className="text-xs text-slate-400">Upload an audio clip in the Detection Lab to view waveform, spectrogram, and MFCC visuals.</p>
        <Link to="/detect" className="soc-btn-primary">
          <Mic className="w-4 h-4" />
          Go to Detection Lab
        </Link>
      </div>
    );
  }

  const m = detail.report?.feature_metrics_json || {};
  const prep = detail.audio_metadata?.preprocessing_summary || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Technical Audio Analysis</h1>
          <p className="text-xs font-mono text-slate-400 mt-0.5">
            {detail.original_filename} • ID: {detail.id}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <ClassificationBadge classification={detail.classification} />
          <button onClick={() => api.exportReport(detail.id, 'json')} className="soc-btn-secondary text-xs">
            <Download className="w-3.5 h-3.5" />
            JSON
          </button>
          <button onClick={() => api.exportReport(detail.id, 'csv')} className="soc-btn-secondary text-xs">
            <Download className="w-3.5 h-3.5" />
            CSV
          </button>
        </div>
      </div>

      {audioUrl && (
        <div className="soc-card p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="text-xs font-mono text-cyan-300">ENCRYPTED RETAINED AUDIO PLAYBACK</div>
          <audio controls src={audioUrl} className="flex-1 max-w-md h-9" />
        </div>
      )}

      {/* Waveform & Spectrogram */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="soc-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">Time-Domain Waveform</h2>
          <p className="text-xs text-slate-400">
            Shows loudness and natural speech pauses over time. Overly uniform amplitude can indicate synthetic generation.
          </p>
          <WaveformCanvas waveform={detail.report?.waveform_json} />
        </div>

        <div className="soc-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">Log-Mel Spectrogram</h2>
          <p className="text-xs text-slate-400">
            Visualizes energy across Mel frequency bands over time. Vocoders often leave sharp high-frequency cutoffs or repeating bands.
          </p>
          <SpectrogramCanvas spectrogram={detail.report?.spectrogram_json} />
        </div>
      </div>

      {/* Frequency Spectrum & MFCC */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="soc-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">Averaged Frequency Spectrum (FFT)</h2>
          <p className="text-xs text-slate-400">
            Distribution of acoustic energy from low fundamentals (80–350 Hz) to upper fricatives (&gt;4 kHz).
          </p>
          <FrequencySpectrumChart spectrum={detail.report?.frequency_spectrum_json} />
        </div>

        <div className="soc-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">MFCC Feature Matrix (20 Coefficients)</h2>
          <p className="text-xs text-slate-400">
            Mel-Frequency Cepstral Coefficients capture vocal tract resonance shape and frame-to-frame articulation smoothness.
          </p>
          <MfccHeatmapCanvas mfcc={detail.report?.mfcc_json} />
        </div>
      </div>

      {/* Preprocessing & Forensic Metrics */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="soc-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">Audio Preprocessing Pipeline</h2>
          <div className="space-y-2 text-xs font-mono">
            <div className="flex justify-between py-1 border-b border-slate-800/80">
              <span className="text-slate-400">Container / Codec</span>
              <span className="text-slate-200">{detail.audio_metadata?.detected_container} ({detail.audio_metadata?.codec_info})</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-800/80">
              <span className="text-slate-400">Sample Rate</span>
              <span className="text-slate-200">{prep.original_sample_rate} Hz → {prep.target_sample_rate} Hz</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-800/80">
              <span className="text-slate-400">Channels</span>
              <span className="text-slate-200">{prep.channels_converted}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-800/80">
              <span className="text-slate-400">Estimated SNR</span>
              <span className="text-slate-200">{detail.audio_metadata?.snr_db} dB</span>
            </div>
            <div className="flex justify-between py-1">
              <span className="text-slate-400">Model Prediction</span>
              <span className="text-cyan-300">{(detail.raw_ai_probability * 100).toFixed(1)}% synthetic prob</span>
            </div>
          </div>
        </div>

        <div className="lg:col-span-2 soc-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">Extracted Acoustic Forensic Metrics</h2>
          <div className="grid sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono">
            {[
              ['Centroid Mean', `${Math.round(m.spectral_centroid_mean || 0)} Hz`],
              ['Bandwidth Mean', `${Math.round(m.spectral_bandwidth_mean || 0)} Hz`],
              ['Rolloff (85%)', `${Math.round(m.spectral_rolloff_mean || 0)} Hz`],
              ['Spectral Flatness', (m.spectral_flatness_mean ?? 0).toFixed(4)],
              ['High-Freq (>4kHz)', `${((m.high_freq_energy_ratio || 0) * 100).toFixed(2)}%`],
              ['Pitch Median', `${(m.pitch_median_hz ?? 0).toFixed(1)} Hz`],
              ['Pitch Jitter Std', `${(m.pitch_jitter_std ?? 0).toFixed(2)} Hz`],
              ['MFCC Delta Var', (m.mfcc_delta_var_mean ?? 0).toFixed(2)],
            ].map(([k, v]) => (
              <div key={k} className="p-3 rounded-lg bg-[#060913] border border-slate-800">
                <div className="text-slate-500 text-[10px]">{k}</div>
                <div className="text-slate-100 text-sm mt-1">{v}</div>
              </div>
            ))}
          </div>
          <p className="text-xs text-slate-400 leading-relaxed pt-1">{detail.report?.summary_explanation}</p>
        </div>
      </div>
    </div>
  );
}
