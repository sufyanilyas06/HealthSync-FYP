import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { clearDoctorSession, getStoredDoctorProfile } from '../api/client';
import { useLayout } from './LayoutContext';

export default function Sidebar() {
  const navigate = useNavigate();
  const { sidebarOpen, closeSidebar } = useLayout();
  const doctor = getStoredDoctorProfile() || {};
  const fullName = doctor.full_name || 'Physician';
  const pmdc = doctor.pmdc_number || 'PMDC Verified';
  const specialty = doctor.specialization || 'Doctor Portal';

  const initials =
    fullName
      .replace(/^Dr\.?\s*/i, '')
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase() || '')
      .join('') || 'DR';

  const handleLogout = () => {
    closeSidebar();
    clearDoctorSession();
    navigate('/login', { replace: true });
  };

  return (
    <>
      {sidebarOpen && (
        <div
          className="sidebar-backdrop"
          onClick={closeSidebar}
          aria-hidden="true"
        />
      )}

      <nav className={`nav-left ${sidebarOpen ? 'open' : ''}`} aria-label="Doctor Portal Navigation">
        <div className="nav-logo" style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '8px' }}>
          <div>
            <div className="brand" style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <span
                style={{
                  width: '32px',
                  height: '32px',
                  borderRadius: '8px',
                  background: '#ffffff',
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  padding: '3px',
                  flexShrink: 0,
                  boxShadow: '0 2px 6px rgba(0,0,0,0.18)',
                }}
              >
                <img
                  src="/healthsync-mark.png"
                  alt="HealthSync Logo"
                  style={{ width: '100%', height: '100%', objectFit: 'contain' }}
                />
              </span>
              HealthSync
            </div>
            <div className="tagline">{specialty} · Clinical Suite</div>
          </div>

          <button
            type="button"
            className="sidebar-close-btn"
            onClick={closeSidebar}
            aria-label="Close navigation menu"
          >
            ✕
          </button>
        </div>

        <div className="nav-sl">Doctor Portal</div>

        <NavLink
          to="/dashboard"
          onClick={closeSidebar}
          className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
        >
          <svg className="ni" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <rect x="3" y="3" width="7" height="7" rx="1" />
            <rect x="14" y="3" width="7" height="7" rx="1" />
            <rect x="3" y="14" width="7" height="7" rx="1" />
            <rect x="14" y="14" width="7" height="7" rx="1" />
          </svg>
          Dashboard & Live QR
        </NavLink>

        <div style={{ marginTop: 'auto', padding: '16px 20px', borderTop: '1px solid rgba(255,255,255,0.08)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '10px' }}>
            <div
              style={{
                width: '34px',
                height: '34px',
                borderRadius: '50%',
                background: 'var(--t600)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: '11.5px',
                fontWeight: '700',
                color: '#fff',
                flexShrink: 0,
              }}
            >
              {initials}
            </div>
            <div style={{ overflow: 'hidden' }}>
              <div style={{ fontSize: '12.5px', fontWeight: '600', color: '#fff', whiteSpace: 'nowrap', textOverflow: 'ellipsis', overflow: 'hidden' }}>
                {fullName}
              </div>
              <div style={{ fontSize: '10.5px', color: 'rgba(255,255,255,0.5)', whiteSpace: 'nowrap', textOverflow: 'ellipsis', overflow: 'hidden' }}>
                {pmdc}
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            style={{
              background: 'rgba(196, 77, 77, 0.15)',
              color: '#ff8a8a',
              border: '1px solid rgba(196, 77, 77, 0.3)',
              borderRadius: '6px',
              width: '100%',
              padding: '8px 10px',
              fontSize: '12px',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '6px',
              fontWeight: '500',
            }}
          >
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4M16 17l5-5-5-5M21 12H9" />
            </svg>
            Sign Out
          </button>
        </div>
      </nav>
    </>
  );
}
