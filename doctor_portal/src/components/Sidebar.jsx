import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';

export default function Sidebar() {
  const navigate = useNavigate();

  const handleLogout = () => {
    localStorage.removeItem('healthsync_doctor_token');
    localStorage.removeItem('healthsync_doctor_profile');
    navigate('/login');
  };

  return (
    <nav className="nav-left">
      <div className="nav-logo">
        <div className="brand">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M20.84 4.61a5.5 5.5 0 00-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 00-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 000-7.78z" />
          </svg>
          HealthSync
        </div>
        <div className="tagline">Doctor Portal · Clinical Suite</div>
      </div>

      <div className="nav-sl">Doctor Portal</div>

      <NavLink
        to="/dashboard"
        className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
      >
        <svg className="ni" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <rect x="3" y="3" width="7" height="7" rx="1" />
          <rect x="14" y="3" width="7" height="7" rx="1" />
          <rect x="3" y="14" width="7" height="7" rx="1" />
          <rect x="14" y="14" width="7" height="7" rx="1" />
        </svg>
        Doctor Dashboard
      </NavLink>

      <NavLink
        to="/summary/p-fk-001"
        className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
      >
        <svg className="ni" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        Clinical Summary
        <span className="dot-badge" title="Abnormal values require review" />
      </NavLink>

      <NavLink
        to="/recommendations/p-fk-001"
        className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
      >
        <svg className="ni" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
        </svg>
        Add Recommendation
      </NavLink>

      <div className="nav-sl">Account & Access</div>

      <NavLink
        to="/login"
        className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
      >
        <svg className="ni" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M15 3h4a2 2 0 012 2v14a2 2 0 01-2 2h-4M10 17l5-5-5-5M15 12H3" />
        </svg>
        Switch / Sign In
      </NavLink>

      <div style={{ marginTop: 'auto', padding: '16px 20px', borderTop: '1px solid rgba(255,255,255,0.08)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '10px' }}>
          <div style={{
            width: '32px',
            height: '32px',
            borderRadius: '50%',
            background: 'var(--t600)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: '11px',
            fontWeight: '700',
            color: '#fff'
          }}>
            DA
          </div>
          <div style={{ overflow: 'hidden' }}>
            <div style={{ fontSize: '12.5px', fontWeight: '600', color: '#fff', whiteSpace: 'nowrap', textOverflow: 'ellipsis' }}>
              Dr. Ahmed Raza
            </div>
            <div style={{ fontSize: '10.5px', color: 'rgba(255,255,255,0.45)' }}>
              PMDC-74921-S
            </div>
          </div>
        </div>
        <button
          onClick={handleLogout}
          style={{
            background: 'rgba(196, 77, 77, 0.15)',
            color: '#ff8a8a',
            border: '1px solid rgba(196, 77, 77, 0.3)',
            borderRadius: '6px',
            width: '100%',
            padding: '6px 10px',
            fontSize: '11.5px',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: '6px',
            fontWeight: '500'
          }}
        >
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4M16 17l5-5-5-5M21 12H9" />
          </svg>
          Sign Out
        </button>
      </div>
    </nav>
  );
}
