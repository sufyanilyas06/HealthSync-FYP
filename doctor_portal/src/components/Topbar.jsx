import React from 'react';
import { useNavigate } from 'react-router-dom';

export default function Topbar({
  title,
  showBack,
  backTo = '/dashboard',
  actions,
  searchValue,
  onSearchChange,
}) {
  const navigate = useNavigate();

  return (
    <header className="topbar">
      {showBack && (
        <button
          className="btn bg btn-sm"
          onClick={() => navigate(backTo)}
          style={{ color: 'var(--n600)', padding: '0 8px' }}
        >
          ← Back
        </button>
      )}

      <div className="tb-title">{title}</div>

      <div className="tb-right">
        {typeof onSearchChange === 'function' && (
          <div style={{ position: 'relative' }}>
            <input
              type="text"
              className="fi"
              placeholder="Filter linked patients…"
              value={searchValue || ''}
              onChange={(e) => onSearchChange(e.target.value)}
              style={{ width: '240px', height: '36px', fontSize: '13px', paddingLeft: '32px' }}
            />
            <svg
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              stroke="var(--n500)"
              strokeWidth="2"
              style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)' }}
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
