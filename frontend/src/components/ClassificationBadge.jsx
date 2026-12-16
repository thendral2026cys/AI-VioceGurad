import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert } from 'lucide-react';

export function ClassificationBadge({ classification }) {
  if (classification === 'GENUINE') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
        <CheckCircle2 className="w-3.5 h-3.5" />
        Genuine Speech
      </span>
    );
  }
  if (classification === 'POTENTIALLY_AI_GENERATED') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-red-500/15 text-red-400 border border-red-500/30">
        <ShieldAlert className="w-3.5 h-3.5" />
        Potentially AI-Generated
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-500/15 text-amber-400 border border-amber-500/30">
      <HelpCircle className="w-3.5 h-3.5" />
      Inconclusive
    </span>
  );
}

export function SeverityBadge({ severity }) {
  const map = {
    CRITICAL: 'bg-red-500/20 text-red-300 border-red-500/40',
    HIGH: 'bg-orange-500/20 text-orange-300 border-orange-500/40',
    MEDIUM: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
    LOW: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  };
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-mono border ${map[severity] || map.MEDIUM}`}>
      <AlertTriangle className="w-3 h-3" />
      {severity}
    </span>
  );
}
