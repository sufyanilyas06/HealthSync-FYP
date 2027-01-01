import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useLayout } from './LayoutContext';

export default function Topbar({
  title,
  showBack,
  backTo = '/dashboard',
  actions,
  searchValue,
  onSearchChange,
}) {
  const navigate = useNavigate();
  const { toggleSidebar } = useLayout();

  return (
    <header className="topbar">
      <div className="tb-left">
        <button
          type="button"
          className="icon-btn mobile-menu-btn"
          onClick={toggleSidebar}
          aria-label="Open navigation menu"
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <line x1="3" y1="6" x2="21" y2="6" />
            <line x1="3" y1="12" x2="21" y2="12" />
            <line x1="3" y1="18" x2="21" y2="18" />
          </svg>
        </button>

        {showBack && (
          <button
            type="button"
            className="btn bg btn-sm"
            onClick={() => navigate(backTo)}
            style={{ color: 'var(--n600)', padding: '0 8px', flexShrink: 0 }}
          >
            ← Back
          </button>
        )}

        <div className="tb-title">{title}</div>
      </div>

      <div className="tb-right">
        {typeof onSearchChange === 'function' && (
          <div className="topbar-search">
            <input
              type="text"
              className="fi"
              placeholder="Filter linked patients…"
              value={searchValue || ''}
              onChange={(e) => onSearchChange(e.target.value)}
              style={{ width: '100%', height: '36px', fontSize: '13px', paddingLeft: '32px' }}
            />
            <svg
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              stroke="var(--n500)"
              strokeWidth="2"
              style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', pointerEvents: 'none' }}
            >
              <circle cx="11" cy="11" r="8" />
              <line x1="21" y1="21" x2="16.65" y2="16.65" />
            </svg>
          </div>
        )}

        {actions}
      </div>
    </header>
  );
}
