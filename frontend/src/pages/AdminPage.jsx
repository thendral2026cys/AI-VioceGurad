import { useEffect, useState } from 'react';
import { Activity, Cpu, Lock, Server, Shield, Users } from 'lucide-react';
import { api } from '../services/api';
import { SeverityBadge } from '../components/ClassificationBadge';

export function AdminPage() {
  const [overview, setOverview] = useState(null);
  const [health, setHealth] = useState(null);
  const [users, setUsers] = useState([]);
  const [models, setModels] = useState([]);
  const [policy, setPolicy] = useState(null);
  const [logs, setLogs] = useState([]);
  const [incidents, setIncidents] = useState([]);
  const [error, setError] = useState('');
  const [msg, setMsg] = useState('');

  const loadAll = async () => {
    try {
      const [ov, hl, us, md, pol, lg, inc] = await Promise.all([
        api.adminOverview(),
        api.adminHealth(),
        api.adminUsers(),
        api.adminModels(),
        api.adminGetPolicy(),
        api.adminAuditLogs(),
        api.adminIncidents(),
      ]);
      setOverview(ov);
      setHealth(hl);
      setUsers(us);
      setModels(md);
      setPolicy(pol);
      setLogs(lg);
      setIncidents(inc);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const toggleUserActive = async (u) => {
    setError('');
    try {
      await api.adminUpdateUser(u.id, { is_active: !u.is_active });
      loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSavePolicy = async (e) => {
    e.preventDefault();
    setMsg('');
    const updated = await api.adminUpdatePolicy({
      default_retention_days: Number(policy.default_retention_days),
      max_retention_days: Number(policy.max_retention_days),
      allow_user_audio_retention: policy.allow_user_audio_retention,
      inconclusive_low_threshold: Number(policy.inconclusive_low_threshold),
      inconclusive_high_threshold: Number(policy.inconclusive_high_threshold),
    });
    setPolicy(updated);
    setMsg('System retention & calibration policy updated.');
  };

  if (error && !overview) {
    return <div className="soc-card p-6 text-red-400 text-sm">{error}</div>;
  }
  if (!overview) {
    return <div className="text-sm font-mono text-cyan-400 py-12 text-center">Loading Admin Console...</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Administrator Governance Console</h1>
        <p className="text-xs text-slate-400 mt-0.5">{overview.privacy_notice}</p>
      </div>

      {error && <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-xs text-red-300">{error}</div>}
      {msg && <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300">{msg}</div>}

      {/* System KPIs + Health */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="soc-card p-4">
          <div className="text-xs text-slate-400 flex items-center gap-1.5"><Users className="w-3.5 h-3.5 text-cyan-400" /> Total Users</div>
          <div className="text-2xl font-bold font-mono text-white mt-1">{overview.total_users} ({overview.active_users} active)</div>
        </div>
        <div className="soc-card p-4">
          <div className="text-xs text-slate-400 flex items-center gap-1.5"><Activity className="w-3.5 h-3.5 text-blue-400" /> System Detections</div>
          <div className="text-2xl font-bold font-mono text-white mt-1">{overview.total_detections} ({overview.ai_detections} AI)</div>
        </div>
        <div className="soc-card p-4">
          <div className="text-xs text-slate-400 flex items-center gap-1.5"><Shield className="w-3.5 h-3.5 text-amber-400" /> Open Incidents</div>
          <div className="text-2xl font-bold font-mono text-white mt-1">{overview.open_incidents}</div>
        </div>
        <div className="soc-card p-4">
          <div className="text-xs text-slate-400 flex items-center gap-1.5"><Server className="w-3.5 h-3.5 text-emerald-400" /> System Health</div>
          <div className="text-sm font-mono text-emerald-300 mt-1.5">
            DB: {health?.database_status} • Torch {health?.pytorch_version} ({health?.inference_device})
          </div>
        </div>
      </div>

      {/* Model Registry & Policy */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="soc-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Cpu className="w-4 h-4 text-cyan-400" />
            Model Versions Registry
          </h2>
          <div className="space-y-2.5">
            {models.map((m) => (
              <div key={m.id} className="p-3.5 rounded-lg bg-[#060913] border border-slate-800 space-y-1.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-cyan-300">{m.version}</span>
                  <div className="flex items-center gap-2">
                    <span className={`px-2 py-0.5 rounded font-mono text-[10px] ${m.is_validated_production ? 'bg-emerald-500/20 text-emerald-300' : 'bg-amber-500/20 text-amber-300'}`}>
                      {m.is_validated_production ? 'VALIDATED' : 'BASELINE'}
                    </span>
                    {m.is_active ? (
                      <span className="px-2 py-0.5 rounded font-mono text-[10px] bg-blue-500/20 text-blue-300">ACTIVE</span>
                    ) : (
                      <button
                        onClick={() => api.adminActivateModel(m.id).then(loadAll)}
                        className="text-cyan-400 hover:underline font-mono text-[11px]"
                      >
                        Activate
                      </button>
                    )}
                  </div>
                </div>
                <div className="text-slate-400">{m.architecture}</div>
                <div className="text-slate-500 font-mono">
                  F1: {m.f1_score ?? 'N/A'} | AUC: {m.roc_auc ?? 'N/A'} | T={m.calibration_temperature}
                </div>
              </div>
            ))}
          </div>
        </div>

        {policy && (
          <form onSubmit={handleSavePolicy} className="soc-card p-5 space-y-3">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Lock className="w-4 h-4 text-cyan-400" />
              Retention &amp; Calibration Policy
            </h2>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="text-slate-400 block mb-1">Default Retention (days)</label>
                <input
                  type="number"
                  min={1}
                  max={365}
                  value={policy.default_retention_days}
                  onChange={(e) => setPolicy({ ...policy, default_retention_days: e.target.value })}
                  className="soc-input font-mono"
                />
              </div>
              <div>
                <label className="text-slate-400 block mb-1">Max Retention (days)</label>
                <input
                  type="number"
                  min={1}
                  max={365}
                  value={policy.max_retention_days}
                  onChange={(e) => setPolicy({ ...policy, max_retention_days: e.target.value })}
                  className="soc-input font-mono"
                />
              </div>
              <div>
                <label className="text-slate-400 block mb-1">Inconclusive Low Cutoff</label>
                <input
                  type="number"
                  step="0.01"
                  min={0.1}
                  max={0.49}
                  value={policy.inconclusive_low_threshold}
                  onChange={(e) => setPolicy({ ...policy, inconclusive_low_threshold: e.target.value })}
                  className="soc-input font-mono"
                />
              </div>
              <div>
                <label className="text-slate-400 block mb-1">Inconclusive High Cutoff</label>
                <input
                  type="number"
                  step="0.01"
                  min={0.51}
                  max={0.9}
                  value={policy.inconclusive_high_threshold}
                  onChange={(e) => setPolicy({ ...policy, inconclusive_high_threshold: e.target.value })}
                  className="soc-input font-mono"
                />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-300 pt-1">
              <input
                type="checkbox"
                checked={policy.allow_user_audio_retention}
                onChange={(e) => setPolicy({ ...policy, allow_user_audio_retention: e.target.checked })}
                className="accent-cyan-500"
              />
              Allow users to opt-in to encrypted server-side audio retention
            </label>
            <button type="submit" className="soc-btn-primary text-xs">
              Update System Policy
            </button>
          </form>
        )}
      </div>

      {/* Users & Incidents */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="soc-card overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-800 text-sm font-semibold text-white">User Access Control</div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#060913] text-slate-400 font-mono">
                <tr>
                  <th className="px-4 py-2.5">User</th>
                  <th className="px-4 py-2.5">Role</th>
                  <th className="px-4 py-2.5">Scans</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-2.5">
                      <div className="font-medium text-white">{u.username}</div>
                      <div className="text-[11px] text-slate-500">{u.email}</div>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-cyan-300">{u.role}</td>
                    <td className="px-4 py-2.5 font-mono">{u.detection_count}</td>
                    <td className="px-4 py-2.5">
                      <button
                        onClick={() => toggleUserActive(u)}
                        className={`px-2 py-0.5 rounded font-mono text-[11px] ${
                          u.is_active ? 'bg-emerald-500/20 text-emerald-300' : 'bg-red-500/20 text-red-300'
                        }`}
                      >
                        {u.is_active ? 'ACTIVE' : 'DISABLED'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="soc-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">Recent System Incidents</h2>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {incidents.length === 0 ? (
              <div className="text-xs text-slate-500">No incidents recorded.</div>
            ) : (
              incidents.map((inc) => (
                <div key={inc.id} className="p-3 rounded-lg bg-[#060913] border border-slate-800 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-white truncate">{inc.title}</span>
                    <SeverityBadge severity={inc.severity} />
                  </div>
                  <div className="text-[11px] font-mono text-slate-400">
                    {inc.alert_type} • {inc.status} • {new Date(inc.created_at).toLocaleString()}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Audit Logs */}
      <div className="soc-card overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-800 text-sm font-semibold text-white">Immutable Security Audit Logs</div>
        <div className="overflow-x-auto max-h-80">
          <table className="w-full text-left text-xs font-mono">
            <thead className="bg-[#060913] text-slate-400 sticky top-0">
              <tr>
                <th className="px-4 py-2.5">Timestamp</th>
                <th className="px-4 py-2.5">Action</th>
                <th className="px-4 py-2.5">Resource</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="px-4 py-2 text-slate-400 whitespace-nowrap">{new Date(l.created_at).toLocaleString()}</td>
                  <td className="px-4 py-2 text-cyan-300">{l.action}</td>
                  <td className="px-4 py-2 text-slate-300">{l.resource_type}</td>
                  <td className="px-4 py-2">
                    <span className={l.status === 'SUCCESS' ? 'text-emerald-400' : 'text-red-400'}>{l.status}</span>
                  </td>
                  <td className="px-4 py-2 text-slate-400 truncate max-w-xs">{JSON.stringify(l.details_json)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
