import { NavLink, Outlet } from 'react-router-dom';
import type { User } from '../api/types';

export function Layout({ user, onLogout }: { user: User; onLogout: () => void }) {
  const links = [
    ['/', 'Dashboard'],
    ['/workflows', 'Workflow inbox'],
    ['/documents', 'Documents'],
    ['/claims', 'Claims workbench'],
    ['/evaluations', 'Evaluation']
  ];
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">CF</div>
          <div>
            <strong>CareFlow Agent</strong>
            <span>synthetic operations copilot</span>
          </div>
        </div>
        <nav>
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === '/'}>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-note">
          Synthetic data only. No diagnosis, treatment, or external payer submission.
        </div>
      </aside>
      <main>
        <header className="topbar">
          <div>
            <strong>{user.full_name}</strong>
            <span>{user.role} · {user.tenant_id}</span>
          </div>
          <button className="secondary" onClick={onLogout}>Sign out</button>
        </header>
        <Outlet />
      </main>
    </div>
  );
}
