import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  AudioWaveform,
  Database,
  Fingerprint,
  LayoutDashboard,
  LogOut,
  Menu,
  Mic,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
  X,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';

export function DashboardLayout({ children }) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { to: '/dashboard', label: 'Security Dashboard', icon: LayoutDashboard },
    { to: '/detect', label: 'AI Voice Detection Lab', icon: Mic },
    { to: '/analysis', label: 'Audio Analysis', icon: AudioWaveform },
    { to: '/history', label: 'Detection History', icon: Database },
    { to: '/threat-intel', label: 'Threat Intelligence', icon: Fingerprint },
    { to: '/prevention', label: 'Security & Prevention', icon: ShieldAlert },
  ];

  if (user?.role === 'admin') {
    navItems.push({ to: '/admin', label: 'Admin Console', icon: UserCheck });
  }

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const SidebarContent = () => (
    <div className="flex flex-col h-full">
      <div className="px-5 py-5 border-b border-slate-800/90 flex items-center gap-3">
        <div className="w-9 h-9 rounded-lg bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
          <ShieldCheck className="w-5 h-5" />
        </div>
        <div>
          <div className="font-bold text-sm tracking-wide text-white">AI-VoiceGuard</div>
          <div className="text-[11px] font-mono text-cyan-400">VOICE SOC v1.0</div>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navItems.map(({ to, label, icon: Icon }) => {
          const active = location.pathname === to || (to !== '/dashboard' && location.pathname.startsWith(to));
          return (
            <Link
              key={to}
              to={to}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition ${
                active
                  ? 'bg-blue-600/20 text-cyan-300 border border-cyan-500/35 shadow-[0_0_14px_rgba(6,182,212,0.12)]'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 border border-transparent'
              }`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-800/90 space-y-3">
        <div className="rounded-lg bg-[#060913] border border-slate-800 p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-200 truncate">{user?.full_name}</span>
            <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 border border-blue-500/30">
              {user?.role}
            </span>
          </div>
          <div className="text-[11px] text-slate-500 truncate mt-0.5">{user?.email}</div>
        </div>
        <button onClick={handleLogout} className="w-full soc-btn-secondary text-xs py-2">
          <LogOut className="w-3.5 h-3.5" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#060913] text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 bg-[#0B1120] border-r border-slate-800/90 sticky top-0 h-screen">
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/70" onClick={() => setMobileOpen(false)} />
          <div className="relative w-64 bg-[#0B1120] border-r border-slate-800 h-full z-10">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute top-4 right-4 text-slate-400 hover:text-white"
            >
              <X className="w-5 h-5" />
            </button>
            <SidebarContent />
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-slate-800/90 bg-[#0B1120]/70 backdrop-blur px-4 lg:px-6 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-lg border border-slate-700 text-slate-300"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-2 text-xs font-mono text-slate-400">
              <Activity className="w-3.5 h-3.5 text-emerald-400" />
              <span>LOCAL AI ENGINE ONLINE</span>
            </div>
          </div>
          <Link to="/detect" className="soc-btn-primary text-xs py-1.5 px-3">
            <Mic className="w-3.5 h-3.5" />
            New Scan
          </Link>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
