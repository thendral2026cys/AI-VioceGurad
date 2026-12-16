import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  AudioWaveform,
  Cpu,
  Fingerprint,
  Lock,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';

export function LandingPage() {
  const { user } = useAuth();

  const features = [
    {
      icon: AudioWaveform,
      title: 'Local Spectral & MFCC Forensics',
      desc: 'Extracts 64-band Log-Mel Spectrograms, 20 MFCCs, high-frequency energy ratios, and pitch micro-jitter locally with Librosa and PyTorch.',
    },
    {
      icon: Cpu,
      title: 'Calibrated VoiceGuardCNN',
      desc: 'Dual-branch neural detector with temperature scaling and an explicit INCONCLUSIVE zone when recordings are short, noisy, or ambiguous.',
    },
    {
      icon: Fingerprint,
      title: 'Known-Recording Threat Intel',
      desc: 'Computes SHA-256 cryptographic hashes and perceptual acoustic fingerprints to warn when a suspicious audio clip has been seen before.',
    },
    {
      icon: Lock,
      title: 'Privacy-First Encrypted Retention',
      desc: 'Audio is deleted after analysis by default. Optional retention requires explicit consent and AES-256 encryption isolated per user.',
    },
    {
      icon: ShieldAlert,
      title: 'Impersonation Prevention Playbooks',
      desc: 'Provides actionable out-of-band callback verification workflows without making automated fraud accusations.',
    },
    {
      icon: Activity,
      title: 'SOC Telemetry & Audit Logging',
      desc: 'Real database-backed security dashboards, exportable forensic reports, and strict role-based administrator governance.',
    },
  ];

  const steps = [
    '01. Secure Upload & Magic-Byte Inspection',
    '02. 16 kHz Mono Decoding & Noise Check',
    '03. Log-Mel & 16-Feature Extraction',
    '04. PyTorch VoiceGuardCNN Inference',
    '05. Fingerprint & Duplicate Threat Match',
    '06. Calibrated Verdict & Verification Action',
  ];

  return (
    <div className="min-h-screen bg-[#060913] text-slate-100">
      <header className="border-b border-slate-800/80 bg-[#0B1120]/80 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-5 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <span className="font-bold tracking-wide text-white">AI-VoiceGuard</span>
          </div>
          <div className="flex items-center gap-3">
            {user ? (
              <Link to="/dashboard" className="soc-btn-primary">
                Open Security Dashboard
                <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="soc-btn-secondary">
                  Sign In
                </Link>
                <Link to="/register" className="soc-btn-primary">
                  Get Started
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-5 py-14 space-y-16">
        {/* Hero */}
        <section className="grid lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 text-xs font-mono">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              VOICE IMPERSONATION &amp; DEEPFAKE DEFENSE SOC
            </div>
            <h1 className="text-4xl sm:text-5xl font-bold tracking-tight text-white leading-tight">
              Detect AI-Cloned Voices Before{' '}
              <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-cyan-400">
                Impersonation Succeeds
              </span>
            </h1>
            <p className="text-slate-400 text-base sm:text-lg max-w-2xl leading-relaxed">
              Attackers increasingly clone the voices of family members, professors, and executives to conduct fraud and
              social engineering. AI-VoiceGuard runs a local neural acoustic analysis pipeline to screen suspicious
              recordings, track repeat threat artifacts, and guide safe independent verification.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link to={user ? '/detect' : '/register'} className="soc-btn-primary px-6 py-3">
                Get Started — Launch Detection Lab
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link to="/login" className="soc-btn-secondary px-6 py-3">
                Analyst Sign In
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5 soc-card-glow p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <span className="text-xs font-mono text-cyan-400">DETECTION PIPELINE ARCHITECTURE</span>
              <span className="text-[11px] font-mono text-emerald-400">LOCAL CPU / GPU</span>
            </div>
            <div className="space-y-2.5">
              {steps.map((s) => (
                <div
                  key={s}
                  className="px-3.5 py-2.5 rounded-lg bg-[#060913] border border-slate-800/90 text-xs font-mono text-slate-300 flex items-center justify-between"
                >
                  <span>{s}</span>
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400" />
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Features */}
        <section className="space-y-6">
          <div>
            <h2 className="text-2xl font-bold text-white">Core Security Capabilities</h2>
            <p className="text-sm text-slate-400 mt-1">
              Built end-to-end with FastAPI, SQLAlchemy, Librosa, PyTorch, and React—with zero paid external AI APIs.
            </p>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
            {features.map(({ icon: Icon, title, desc }) => (
              <div key={title} className="soc-card p-5 space-y-3 hover:border-cyan-500/40 transition">
                <div className="w-10 h-10 rounded-lg bg-blue-500/10 border border-blue-500/25 flex items-center justify-center text-cyan-400">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-semibold text-white">{title}</h3>
                <p className="text-sm text-slate-400 leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
