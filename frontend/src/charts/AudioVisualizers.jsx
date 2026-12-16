import { useEffect, useRef } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export function WaveformCanvas({ waveform = [] }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !waveform.length) return;
    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;
    ctx.clearRect(0, 0, width, height);

    ctx.fillStyle = '#060913';
    ctx.fillRect(0, 0, width, height);

    // Center baseline
    ctx.strokeStyle = '#1E293B';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, height / 2);
    ctx.lineTo(width, height / 2);
    ctx.stroke();

    const barW = width / waveform.length;
    waveform.forEach((pt, idx) => {
      const x = idx * barW;
      const yTop = height / 2 - Math.abs(pt.max) * (height * 0.46);
      const yBot = height / 2 + Math.abs(pt.min) * (height * 0.46);
      ctx.fillStyle = '#06B6D4';
      ctx.fillRect(x, yTop, Math.max(1, barW - 0.5), Math.max(1, yBot - yTop));

      const rmsH = pt.rms * (height * 0.46);
      ctx.fillStyle = '#3B82F6';
      ctx.fillRect(x, height / 2 - rmsH, Math.max(1, barW - 0.5), Math.max(1, rmsH * 2));
    });
  }, [waveform]);

  if (!waveform.length) {
    return <div className="text-xs text-slate-500 py-8 text-center">No waveform data available.</div>;
  }

  return (
    <div className="space-y-1.5">
      <canvas ref={canvasRef} width={760} height={170} className="w-full h-44 rounded-lg border border-slate-800" />
      <div className="flex justify-between text-[11px] font-mono text-slate-400">
        <span>0.00s</span>
        <span>Cyan: Peak Envelope | Blue: RMS Energy</span>
        <span>{waveform[waveform.length - 1]?.t?.toFixed(2) || '0.00'}s</span>
      </div>
    </div>
  );
}

function heatColor(norm) {
  const t = Math.max(0, Math.min(1, norm));
  if (t < 0.25) {
    const u = t / 0.25;
    return `rgb(${Math.round(6 + u * 10)}, ${Math.round(12 + u * 35)}, ${Math.round(30 + u * 90)})`;
  }
  if (t < 0.55) {
    const u = (t - 0.25) / 0.3;
    return `rgb(${Math.round(16 + u * 10)}, ${Math.round(47 + u * 135)}, ${Math.round(120 + u * 95)})`;
  }
  if (t < 0.82) {
    const u = (t - 0.55) / 0.27;
    return `rgb(${Math.round(26 + u * 219)}, ${Math.round(182 - u * 24)}, ${Math.round(215 - u * 195)})`;
  }
  const u = (t - 0.82) / 0.18;
  return `rgb(255, ${Math.round(158 + u * 90)}, ${Math.round(20 + u * 215)})`;
}

export function SpectrogramCanvas({ spectrogram }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !spectrogram?.matrix_db?.length) return;
    const matrix = spectrogram.matrix_db;
    const rows = matrix.length;
    const cols = matrix[0]?.length || 0;
    if (!cols) return;

    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;
    ctx.clearRect(0, 0, width, height);

    const minDb = spectrogram.min_db ?? -80;
    const maxDb = spectrogram.max_db ?? 0;
    const span = Math.max(1e-3, maxDb - minDb);

    const cellW = width / cols;
    const cellH = height / rows;

    for (let r = 0; r < rows; r++) {
      // Draw low frequencies at bottom, high frequencies at top
      const drawY = height - (r + 1) * cellH;
      for (let c = 0; c < cols; c++) {
        const val = matrix[r][c];
        const norm = (val - minDb) / span;
        ctx.fillStyle = heatColor(norm);
        ctx.fillRect(c * cellW, drawY, Math.ceil(cellW), Math.ceil(cellH));
      }
    }
  }, [spectrogram]);

  if (!spectrogram?.matrix_db?.length) {
    return <div className="text-xs text-slate-500 py-8 text-center">No spectrogram data available.</div>;
  }

  return (
    <div className="space-y-1.5">
      <canvas ref={canvasRef} width={760} height={220} className="w-full h-56 rounded-lg border border-slate-800" />
      <div className="flex justify-between text-[11px] font-mono text-slate-400">
        <span>Freq: {spectrogram.freqs_hz?.[0]} Hz – {spectrogram.freqs_hz?.[spectrogram.freqs_hz.length - 1]} Hz</span>
        <span>Dynamic Range: {spectrogram.min_db} dB to {spectrogram.max_db} dB</span>
      </div>
    </div>
  );
}

export function MfccHeatmapCanvas({ mfcc }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !mfcc?.matrix?.length) return;
    const matrix = mfcc.matrix;
    const rows = matrix.length;
    const cols = matrix[0]?.length || 0;
    if (!cols) return;

    let minV = Infinity;
    let maxV = -Infinity;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        if (matrix[r][c] < minV) minV = matrix[r][c];
        if (matrix[r][c] > maxV) maxV = matrix[r][c];
      }
    }
    const span = Math.max(1e-3, maxV - minV);
    const ctx = canvas.getContext('2d');
    const cellW = canvas.width / cols;
    const cellH = canvas.height / rows;

    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const norm = (matrix[r][c] - minV) / span;
        ctx.fillStyle = heatColor(norm);
        ctx.fillRect(c * cellW, r * cellH, Math.ceil(cellW), Math.ceil(cellH));
      }
    }
  }, [mfcc]);

  if (!mfcc?.matrix?.length) {
    return <div className="text-xs text-slate-500 py-8 text-center">No MFCC data available.</div>;
  }

  return (
    <div className="space-y-1.5">
      <canvas ref={canvasRef} width={760} height={190} className="w-full h-48 rounded-lg border border-slate-800" />
      <div className="flex justify-between text-[11px] font-mono text-slate-400">
        <span>20 Mel-Frequency Cepstral Coefficients (MFCC-1 to MFCC-20)</span>
        <span>Duration: {mfcc.duration_seconds}s</span>
      </div>
    </div>
  );
}

export function FrequencySpectrumChart({ spectrum }) {
  if (!spectrum?.freqs_hz?.length) {
    return <div className="text-xs text-slate-500 py-8 text-center">No frequency spectrum available.</div>;
  }
  const data = spectrum.freqs_hz.map((hz, i) => ({
    hz: Math.round(hz),
    db: spectrum.magnitude_db[i],
  }));

  return (
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
          <defs>
            <linearGradient id="specGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#06B6D4" stopOpacity={0.45} />
              <stop offset="95%" stopColor="#06B6D4" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
          <XAxis dataKey="hz" stroke="#64748B" fontSize={11} tickFormatter={(v) => `${v}Hz`} />
          <YAxis stroke="#64748B" fontSize={11} tickFormatter={(v) => `${v}dB`} />
          <Tooltip
            contentStyle={{ backgroundColor: '#0B1120', borderColor: '#1E293B', borderRadius: '8px', fontSize: '12px' }}
            formatter={(val) => [`${val} dB`, 'Magnitude']}
            labelFormatter={(lbl) => `${lbl} Hz`}
          />
          <Area type="monotone" dataKey="db" stroke="#06B6D4" strokeWidth={2} fill="url(#specGrad)" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
