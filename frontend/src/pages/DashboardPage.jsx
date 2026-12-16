import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, AlertTriangle, CheckCircle2, Cpu, FileAudio, Mic, ShieldAlert } from 'lucide-react';
import { api } from '../services/api';
import { BaselineModelBanner } from '../components/BaselineModelBanner';
import { ClassificationBadge, SeverityBadge } from '../components/ClassificationBadge';

export function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .getDashboardStats()
      .then(setStats)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="text-sm font-mono text-cyan-400 py-12 text-center">Loading SOC telemetry...</div>;
  }
  if (error) {
    return <div className="soc-card p-6 text-red-400 text-sm">{error}</div>;
  }

  const kpis = [
    { label: 'Total Recordings Analyzed', value: stats.total_analyzed, icon: FileAudio, color: 'text-cyan-400' },
    { label: 'Genuine Human Speech', value: stats.genuine_count, icon: CheckCircle2, color: 'text-emerald-400' },
    { label: 'Potentially AI-Generated', value: stats.ai_generated_count, icon: ShieldAlert, color: 'text-red-400' },
    { label: 'Open Threat Alerts', value: stats.open_alerts_count, icon: AlertTriangle, color: 'text-amber-400' },
  ];

  const m = stats.active_model;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Security Operations Dashboard</h1>
          <p className="text-xs text-slate-400 mt-0.5">Live telemetry aggregated directly from your isolated detection database.</p>
        </div>
        <Link to="/detect" className="soc-btn-primary">
          <Mic className="w-4 h-4" />
          Analyze New Recording
        </Link>
      </div>

      <BaselineModelBanner modelVersion={m?.version} isValidated={m?.is_validated_production} />

      {/* KPI Cards */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="soc-card p-5 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-400">{label}</div>
              <div className="text-3xl font-bold font-mono text-white mt-1">{value}</div>
            </div>
            <div className={`p-3 rounded-lg bg-slate-900 border border-slate-800 ${color}`}>
              <Icon className="w-5 h-5" />
            </div>
          </div>
        ))}
      </div>

      {/* Trends & Model Info */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 soc-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Activity className="w-4 h-4 text-cyan-400" />
              14-Day Detection Trends
            </h2>
            <span className="text-[11px] font-mono text-slate-400">Inconclusive: {stats.inconclusive_count}</span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stats.trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="date" stroke="#64748B" fontSize={10} tickFormatter={(d) => d.slice(5)} />
                <YAxis stroke="#64748B" fontSize={11} allowDecimals={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0B1120', borderColor: '#1E293B', borderRadius: '8px' }} />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="genuine" name="Genuine" stackId="a" fill="#10B981" />
                <Bar dataKey="ai_generated" name="Potentially AI" stackId="a" fill="#EF4444" />
                <Bar dataKey="inconclusive" name="Inconclusive" stackId="a" fill="#F59E0B" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="soc-card p-5 space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Cpu className="w-4 h-4 text-blue-400" />
            Active Detection Model
          </h2>
          {m ? (
            <div className="space-y-3 text-xs">
              <div className="p-3 rounded-lg bg-[#060913] border border-slate-800 space-y-1">
                <div className="font-mono text-cyan-300 font-semibold">{m.version}</div>
                <div className="text-slate-400">{m.architecture}</div>
                <div className="text-[11px] text-amber-300 pt-1">
                  Status: {m.is_validated_production ? 'Validated Production' : 'Controlled Baseline (Unvalidated)'}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2 font-mono">
                <div className="p-2.5 rounded bg-[#060913] border border-slate-800">
                  <div className="text-slate-500 text-[10px]">BASELINE TEST F1</div>
                  <div className="text-white text-sm">{m.f1_score !== null ? `${(m.f1_score * 100).toFixed(1)}%` : 'N/A'}</div>
                </div>
                <div className="p-2.5 rounded bg-[#060913] border border-slate-800">
                  <div className="text-slate-500 text-[10px]">ROC-AUC</div>
                  <div className="text-white text-sm">{m.roc_auc !== null ? m.roc_auc.toFixed(3) : 'N/A'}</div>
                </div>
                <div className="p-2.5 rounded bg-[#060913] border border-slate-800">
                  <div className="text-slate-500 text-[10px]">PRECISION</div>
                  <div className="text-white text-sm">{m.precision !== null ? `${(m.precision * 100).toFixed(1)}%` : 'N/A'}</div>
                </div>
                <div className="p-2.5 rounded bg-[#060913] border border-slate-800">
                  <div className="text-slate-500 text-[10px]">CALIBRATION T</div>
                  <div className="text-white text-sm">{m.calibration_temperature}</div>
                </div>
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed">{m.training_dataset}</p>
            </div>
          ) : (
            <div className="text-xs text-slate-500">No active model configured.</div>
          )}
        </div>
      </div>

      {/* Recent Suspicious & Threat Alerts */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="soc-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Recent Suspicious Recordings</h2>
            <Link to="/history" className="text-xs text-cyan-400 hover:underline">
              View All History
            </Link>
          </div>
          {stats.recent_suspicious.length === 0 ? (
            <div className="text-xs text-slate-500 py-8 text-center border border-dashed border-slate-800 rounded-lg">
              No suspicious recordings flagged yet. Upload a clip in the AI Voice Detection Lab.
            </div>
          ) : (
            <div className="space-y-2.5">
              {stats.recent_suspicious.map((r) => (
                <Link
                  key={r.id}
                  to={`/analysis/${r.id}`}
                  className="block p-3 rounded-lg bg-[#060913] border border-slate-800 hover:border-red-500/40 transition"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-white truncate">{r.original_filename}</span>
                    <ClassificationBadge classification={r.classification} />
                  </div>
                  <div className="flex items-center justify-between text-[11px] font-mono text-slate-400 mt-1.5">
                    <span>Confidence: {(r.confidence_score * 100).toFixed(1)}%</span>
                    <span>{new Date(r.created_at).toLocaleString()}</span>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="soc-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Recent Threat Alerts</h2>
            <Link to="/prevention" className="text-xs text-cyan-400 hover:underline">
              Prevention Centre
            </Link>
          </div>
          {stats.recent_alerts.length === 0 ? (
            <div className="text-xs text-slate-500 py-8 text-center border border-dashed border-slate-800 rounded-lg">
              No active threat alerts.
            </div>
          ) : (
            <div className="space-y-2.5">
              {stats.recent_alerts.map((a) => (
                <div key={a.id} className="p-3 rounded-lg bg-[#060913] border border-slate-800 space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-200 truncate">{a.title}</span>
                    <SeverityBadge severity={a.severity} />
                  </div>
                  <p className="text-xs text-slate-400 line-clamp-2">{a.description}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
