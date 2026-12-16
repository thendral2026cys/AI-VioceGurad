import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, Fingerprint, Info, Search } from 'lucide-react';
import { api } from '../services/api';
import { ClassificationBadge } from '../components/ClassificationBadge';

export function ThreatIntelPage() {
  const [intel, setIntel] = useState(null);
  const [hashInput, setHashInput] = useState('');
  const [hashResult, setHashResult] = useState(null);
  const [hashError, setHashError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getThreatMatches()
      .then(setIntel)
      .finally(() => setLoading(false));
  }, []);

  const handleHashCheck = async (e) => {
    e.preventDefault();
    setHashError('');
    setHashResult(null);
    try {
      const res = await api.checkHash(hashInput.trim());
      setHashResult(res);
    } catch (err) {
      setHashError(err.message);
    }
  };

  if (loading) {
    return <div className="text-sm font-mono text-cyan-400 py-12 text-center">Loading threat intelligence...</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Threat Intelligence &amp; Known Recording Detection</h1>
        <p className="text-xs text-slate-400 mt-0.5">
          Cryptographic SHA-256 deduplication and acoustic perceptual fingerprint tracking for recurring suspicious recordings.
        </p>
      </div>

      {/* Forensic Disclaimer */}
      <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-4 text-xs text-cyan-100 flex items-start gap-3">
        <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-cyan-300">Forensic Boundary Notice: </span>
          {intel?.technical_disclaimer}
        </div>
      </div>

      {/* Summary & Hash Lookup */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="soc-card p-5 space-y-3">
          <div className="text-xs text-slate-400">Tracked Suspicious Fingerprints</div>
          <div className="text-3xl font-bold font-mono text-red-400">{intel?.tracked_suspicious_count ?? 0}</div>
          <div className="text-xs text-slate-400 pt-2 border-t border-slate-800">
            Repeat / Duplicate Match Events:{' '}
            <span className="font-mono text-amber-300">{intel?.duplicate_match_events ?? 0}</span>
          </div>
        </div>

        <form onSubmit={handleHashCheck} className="lg:col-span-2 soc-card p-5 space-y-3">
          <div className="text-sm font-semibold text-white flex items-center gap-2">
            <Fingerprint className="w-4 h-4 text-cyan-400" />
            SHA-256 Known-Recording Hash Lookup
          </div>
          <div className="flex flex-col sm:flex-row gap-2">
            <input
              type="text"
              required
              minLength={64}
              maxLength={64}
              value={hashInput}
              onChange={(e) => setHashInput(e.target.value)}
              placeholder="Enter 64-character SHA-256 hex digest..."
              className="soc-input font-mono text-xs flex-1"
            />
            <button type="submit" className="soc-btn-primary shrink-0">
              <Search className="w-4 h-4" />
              Lookup Hash
            </button>
          </div>
          {hashError && (
            <div className="text-xs text-red-400 flex items-center gap-1.5">
              <AlertCircle className="w-3.5 h-3.5" />
              {hashError}
            </div>
          )}
          {hashResult && (
            <div
              className={`p-3 rounded-lg border text-xs ${
                hashResult.is_suspicious
                  ? 'bg-red-500/10 border-red-500/30 text-red-200'
                  : 'bg-[#060913] border-slate-800 text-slate-300'
              }`}
            >
              <div className="font-semibold">{hashResult.message}</div>
              {hashResult.found && (
                <div className="font-mono text-[11px] text-slate-400 mt-1">
                  Seen {hashResult.match_count} time(s) • First: {new Date(hashResult.first_seen_at).toLocaleString()} • Last:{' '}
                  {new Date(hashResult.last_seen_at).toLocaleString()}
                </div>
              )}
            </div>
          )}
        </form>
      </div>

      {/* Fingerprint Registry Table */}
      <div className="soc-card overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-800 text-sm font-semibold text-white">
          Fingerprinted Recordings Registry
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#060913] border-b border-slate-800 text-slate-400 font-mono uppercase">
              <tr>
                <th className="px-4 py-3">Recording</th>
                <th className="px-4 py-3">Verdict</th>
                <th className="px-4 py-3">SHA-256 Digest</th>
                <th className="px-4 py-3">Perceptual Hash</th>
                <th className="px-4 py-3">First Seen</th>
                <th className="px-4 py-3">Last Seen</th>
                <th className="px-4 py-3">Seen</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {!intel?.records?.length ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    No fingerprinted recordings available yet.
                  </td>
                </tr>
              ) : (
                intel.records.map((r) => (
                  <tr key={r.detection_id} className="hover:bg-slate-800/30">
                    <td className="px-4 py-3">
                      <Link to={`/analysis/${r.detection_id}`} className="text-cyan-300 hover:underline font-medium">
                        {r.original_filename}
                      </Link>
                      {r.is_duplicate_match && (
                        <span className="ml-2 text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300">
                          REPEAT
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <ClassificationBadge classification={r.classification} />
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-400" title={r.sha256_hash}>
                      {r.sha256_hash.slice(0, 16)}…
                    </td>
                    <td className="px-4 py-3 font-mono text-cyan-400">{r.perceptual_hash}</td>
                    <td className="px-4 py-3 font-mono text-slate-400">{new Date(r.first_seen_at).toLocaleString()}</td>
                    <td className="px-4 py-3 font-mono text-slate-400">{new Date(r.last_seen_at).toLocaleString()}</td>
                    <td className="px-4 py-3 font-mono text-white">{r.seen_count}x</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
