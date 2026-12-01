import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';

export default function Topbar({ title, showBack, backTo = '/dashboard', actions }) {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');

  const handleSearch = (e) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      navigate(`/summary/p-fk-001?q=${encodeURIComponent(searchQuery)}`);
    }
  };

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
        <form onSubmit={handleSearch} style={{ position: 'relative' }}>
          <input
            type="text"
            className="fi"
            placeholder="Search patients by name / HS-ID…"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            style={{ width: '260px', height: '36px', fontSize: '13px', paddingLeft: '32px' }}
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
        </form>

        {actions}

        <div className="icon-btn" title="Notifications" style={{ position: 'relative' }}>
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M18 8A6 6 0 006 8c0 7-3 9-3 9h18s-3-2-3-9" />
            <circle cx="12" cy="21" r="1" />
          </svg>
          <div
            style={{
              position: 'absolute',
              top: '6px',
              right: '6px',
              width: '7px',
              height: '7px',
              borderRadius: '50%',
              backgroundColor: 'var(--e500)',
              border: '1.5px solid #fff',
            }}
          />
        </div>

        <div className="icon-btn" title="Doctor Profile" onClick={() => navigate('/login')}>
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2" />
            <circle cx="12" cy="7" r="4" />
          </svg>
        </div>
      </div>
    </header>
  );
}
