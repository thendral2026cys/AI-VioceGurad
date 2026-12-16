import { useEffect, useState } from 'react';
import { CheckCircle2, PhoneCall, ShieldAlert } from 'lucide-react';
import { api } from '../services/api';
import { SeverityBadge } from '../components/ClassificationBadge';

export function PreventionPage() {
  const [alerts, setAlerts] = useState([]);
  const [playbooks, setPlaybooks] = useState([]);
  const [policyNotice, setPolicyNotice] = useState('');
  const [form, setForm] = useState({
    severity: 'HIGH',
    title: '',
    impersonated_context: 'Company Manager / Executive',
    description: '',
  });
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState('');

  const load = () => {
    api.getAlerts().then(setAlerts).catch(() => {});
    api
      .getPlaybooks()
      .then((res) => {
        setPlaybooks(res.playbooks || []);
        setPolicyNotice(res.policy_notice || '');
      })
      .catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const handleSubmitIncident = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setFeedback('');
    try {
      await api.submitIncident(form);
      setForm({ severity: 'HIGH', title: '', impersonated_context: 'Company Manager / Executive', description: '' });
      setFeedback('Security incident logged and verification checklist attached.');
      load();
    } catch (err) {
      setFeedback(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleAlertStatus = async (id, status) => {
    await api.updateAlert(id, { status });
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Security &amp; Impersonation Prevention Centre</h1>
        <p className="text-xs text-slate-400 mt-0.5">
          Manage suspicious voice alerts, file impersonation incidents, and follow safe verification playbooks.
        </p>
      </div>

      {policyNotice && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200 flex items-start gap-3">
          <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <span>{policyNotice}</span>
        </div>
      )}

      {/* Playbooks */}
      <div className="grid md:grid-cols-3 gap-4">
        {playbooks.map((pb) => (
          <div key={pb.id} className="soc-card p-5 space-y-3">
            <div className="flex items-center gap-2 text-cyan-300 text-xs font-mono uppercase">
              <PhoneCall className="w-4 h-4" />
              {pb.target}
            </div>
            <div className="text-xs text-slate-400 italic">{pb.risk_scenario}</div>
            <ul className="space-y-1.5 text-xs text-slate-200">
              {pb.steps.map((s) => (
                <li key={s} className="flex items-start gap-2">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                  <span>{s}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Incident Form */}
        <form onSubmit={handleSubmitIncident} className="lg:col-span-5 soc-card p-5 space-y-4 h-fit">
          <h2 className="text-sm font-semibold text-white">Report Impersonation Incident</h2>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Impersonated Role / Context</label>
            <select
              value={form.impersonated_context}
              onChange={(e) => setForm({ ...form, impersonated_context: e.target.value })}
              className="soc-input"
            >
              <option>Family Member / Close Contact</option>
              <option>College Staff / Professor</option>
              <option>Company Manager / Executive</option>
              <option>Bank / Official Support</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Severity</label>
            <select
              value={form.severity}
              onChange={(e) => setForm({ ...form, severity: e.target.value })}
              className="soc-input"
            >
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Incident Title</label>
            <input
              type="text"
              required
              minLength={4}
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="Urgent fee transfer call claiming to be HOD"
              className="soc-input"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Incident Details</label>
            <textarea
              required
              minLength={10}
              rows={4}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Describe the call/recording, requested action, and how you verified it..."
              className="soc-input"
            />
          </div>
          {feedback && <div className="text-xs text-cyan-300">{feedback}</div>}
          <button type="submit" disabled={submitting} className="w-full soc-btn-primary">
            {submitting ? 'Submitting...' : 'Log Security Incident'}
          </button>
        </form>

        {/* Alerts List */}
        <div className="lg:col-span-7 soc-card p-5 space-y-4">
          <h2 className="text-sm font-semibold text-white">Security Alerts &amp; Incident Reports</h2>
          {alerts.length === 0 ? (
            <div className="text-xs text-slate-500 py-10 text-center border border-dashed border-slate-800 rounded-lg">
              No security alerts or incidents logged.
            </div>
          ) : (
            <div className="space-y-3">
              {alerts.map((a) => (
                <div key={a.id} className="p-4 rounded-xl bg-[#060913] border border-slate-800 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <SeverityBadge severity={a.severity} />
                      <span className="text-sm font-semibold text-white">{a.title}</span>
                    </div>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                      {a.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed">{a.description}</p>
                  <div className="text-[11px] text-cyan-300/90 bg-cyan-950/20 border border-cyan-500/20 rounded p-2">
                    {a.recommended_verification}
                  </div>
                  <div className="flex flex-wrap gap-2 pt-1">
                    {a.status === 'OPEN' && (
                      <button
                        onClick={() => handleAlertStatus(a.id, 'ACKNOWLEDGED')}
                        className="soc-btn-secondary text-xs py-1 px-2.5"
                      >
                        Acknowledge
                      </button>
                    )}
                    {a.status !== 'RESOLVED' && (
                      <button
                        onClick={() => handleAlertStatus(a.id, 'RESOLVED')}
                        className="soc-btn-secondary text-xs py-1 px-2.5 text-emerald-300"
                      >
                        Mark Resolved
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
