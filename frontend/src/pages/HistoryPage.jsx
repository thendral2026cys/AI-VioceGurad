import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AudioWaveform, Download, Eye, Lock, Search, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import { ClassificationBadge } from '../components/ClassificationBadge';

export function HistoryPage() {
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [search, setSearch] = useState('');
  const [classification, setClassification] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [sortDir, setSortDir] = useState('desc');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [prefs, setPrefs] = useState(null);
  const [prefSaved, setPrefSaved] = useState(false);

  const loadHistory = useCallback(() => {
    setLoading(true);
    api
      .getHistory({
        search,
        classification,
        date_from: dateFrom ? `${dateFrom}T00:00:00Z` : '',
        sort_by: 'created_at',
        sort_dir: sortDir,
        page,
        page_size: 8,
      })
      .then(setData)
      .finally(() => setLoading(false));
  }, [search, classification, dateFrom, sortDir, page]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  useEffect(() => {
    api.getPreferences().then(setPrefs).catch(() => {});
  }, []);

  const handleDelete = async (id) => {
    await api.deleteHistory(id);
    loadHistory();
  };

  const handleSavePrefs = async (e) => {
    e.preventDefault();
    if (!prefs) return;
    const updated = await api.updatePreferences({
      retain_audio_consent: prefs.retain_audio_consent,
      retention_days: Number(prefs.retention_days),
      auto_alert_high_risk: prefs.auto_alert_high_risk,
      share_anonymized_hashes: prefs.share_anonymized_hashes,
    });
    setPrefs(updated);
    setPrefSaved(true);
    setTimeout(() => setPrefSaved(false), 2500);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Detection History &amp; Privacy Controls</h1>
        <p className="text-xs text-slate-400 mt-0.5">
          Searchable, strictly user-isolated audit trail of your voice scans, reports, and retention settings.
        </p>
      </div>

      {/* Filters */}
      <div className="soc-card p-4 grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search filename..."
            className="soc-input pl-9"
          />
        </div>
        <select
          value={classification}
          onChange={(e) => {
            setPage(1);
            setClassification(e.target.value);
          }}
          className="soc-input"
        >
          <option value="">All Classifications</option>
          <option value="GENUINE">Genuine</option>
          <option value="POTENTIALLY_AI_GENERATED">Potentially AI-Generated</option>
          <option value="INCONCLUSIVE">Inconclusive</option>
        </select>
        <input
          type="date"
          value={dateFrom}
          onChange={(e) => {
            setPage(1);
            setDateFrom(e.target.value);
          }}
          className="soc-input"
        />
        <select value={sortDir} onChange={(e) => setSortDir(e.target.value)} className="soc-input">
          <option value="desc">Newest First</option>
          <option value="asc">Oldest First</option>
        </select>
      </div>

      {/* History Table */}
      <div className="soc-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#060913] border-b border-slate-800 text-slate-400 font-mono uppercase">
              <tr>
                <th className="px-4 py-3">Filename</th>
                <th className="px-4 py-3">Classification</th>
                <th className="px-4 py-3">Confidence</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Model</th>
                <th className="px-4 py-3">Date (UTC)</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-cyan-400 font-mono">
                    Loading records...
                  </td>
                </tr>
              ) : data.items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-500">
                    No matching detection records found.
                  </td>
                </tr>
              ) : (
                data.items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-800/30 transition">
                    <td className="px-4 py-3 font-medium text-slate-200 max-w-[200px] truncate">
                      {item.original_filename}
                      {item.is_duplicate_match && (
                        <span className="ml-2 text-[10px] font-mono px-1.5 py-0.5 rounded bg-red-500/15 text-red-300 border border-red-500/30">
                          MATCH
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <ClassificationBadge classification={item.classification} />
                    </td>
                    <td className="px-4 py-3 font-mono text-white">{(item.confidence_score * 100).toFixed(1)}%</td>
                    <td className="px-4 py-3 font-mono text-slate-400">{item.duration_seconds}s</td>
                    <td className="px-4 py-3 font-mono text-cyan-300">{item.model_version}</td>
                    <td className="px-4 py-3 font-mono text-slate-400">{new Date(item.created_at).toLocaleString()}</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-2">
                        <Link
                          to={`/analysis/${item.id}`}
                          title="Open Audio Analysis & Report"
                          className="p-1.5 rounded bg-slate-800 hover:bg-blue-600/30 text-cyan-300"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </Link>
                        <button
                          onClick={() => api.exportReport(item.id, 'json')}
                          title="Export JSON"
                          className="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300"
                        >
                          <Download className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => handleDelete(item.id)}
                          title="Delete Record"
                          className="p-1.5 rounded bg-slate-800 hover:bg-red-600/30 text-red-400"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="px-4 py-3 border-t border-slate-800 flex items-center justify-between text-xs text-slate-400">
          <span>
            Showing page {data.page} of {data.total_pages} ({data.total} total)
          </span>
          <div className="flex gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="soc-btn-secondary py-1 px-3 text-xs"
            >
              Previous
            </button>
            <button
              disabled={page >= data.total_pages}
              onClick={() => setPage((p) => p + 1)}
              className="soc-btn-secondary py-1 px-3 text-xs"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* Retention Preferences */}
      {prefs && (
        <form onSubmit={handleSavePrefs} className="soc-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Lock className="w-4 h-4 text-cyan-400" />
              Audio Retention &amp; Privacy Preferences
            </h2>
            {prefSaved && <span className="text-xs font-mono text-emerald-400">Preferences saved</span>}
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            <label className="flex items-center gap-2.5 p-3 rounded-lg bg-[#060913] border border-slate-800">
              <input
                type="checkbox"
                checked={prefs.retain_audio_consent}
                onChange={(e) => setPrefs({ ...prefs, retain_audio_consent: e.target.checked })}
                className="accent-cyan-500"
              />
              <span>Retain encrypted audio by default</span>
            </label>
            <label className="flex items-center gap-2.5 p-3 rounded-lg bg-[#060913] border border-slate-800">
              <input
                type="checkbox"
                checked={prefs.auto_alert_high_risk}
                onChange={(e) => setPrefs({ ...prefs, auto_alert_high_risk: e.target.checked })}
                className="accent-cyan-500"
              />
              <span>Auto-create high-risk alerts</span>
            </label>
            <label className="flex items-center gap-2.5 p-3 rounded-lg bg-[#060913] border border-slate-800">
              <input
                type="checkbox"
                checked={prefs.share_anonymized_hashes}
                onChange={(e) => setPrefs({ ...prefs, share_anonymized_hashes: e.target.checked })}
                className="accent-cyan-500"
              />
              <span>Share suspicious SHA-256 hashes</span>
            </label>
            <div className="p-3 rounded-lg bg-[#060913] border border-slate-800 flex items-center justify-between gap-2">
              <span>Retention Days</span>
              <input
                type="number"
                min={1}
                max={90}
                value={prefs.retention_days}
                onChange={(e) => setPrefs({ ...prefs, retention_days: e.target.value })}
                className="w-20 bg-slate-900 border border-slate-700 rounded px-2 py-1 text-right font-mono"
              />
            </div>
          </div>
          <div className="flex justify-end">
            <button type="submit" className="soc-btn-primary text-xs">
              Save Privacy Policy Settings
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
