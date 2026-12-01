import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Topbar from '../components/Topbar';
import { DoctorApi } from '../api/client';

export default function DoctorDashboard() {
  const navigate = useNavigate();

  const defaultPatients = [
    {
      id: 'p-fk-001',
      name: 'Fatima Khan',
      age: 58,
      gender: 'F',
      conditions: 'Type 2 Diabetes, Hypertension',
      date: 'Dec 15',
      severity: 'critical',
      initials: 'FK',
      tags: [
        { label: 'Glucose 168', type: 'critical' },
        { label: 'HbA1c 8.4%', type: 'critical' },
        { label: 'LDL 156', type: 'critical' },
      ],
    },
  ];

  const [patientsNeedingAttention, setPatientsNeedingAttention] = useState(defaultPatients);
  const [stats, setStats] = useState({ totalPatients: 127, totalReports: 31, pendingReviews: 12 });

  useEffect(() => {
    DoctorApi.getPatientsList().then((data) => {
      if (data && Array.isArray(data.patients) && data.patients.length > 0) {
        setPatientsNeedingAttention(data.patients);
        setStats({
          totalPatients: data.total_patients || data.patients.length,
          totalReports: data.total_reports || 0,
          pendingReviews: data.pending_reviews || 0,
        });
      }
    });
  }, []);

  return (
    <>
      <Topbar title="Doctor Dashboard" />

      <div className="page-content">
        {/* 4 Metric Cards */}
        <div className="g4">
          <div className="stat-card">
            <div className="stat-label">Total Patients</div>
            <div className="stat-val">{stats.totalPatients}</div>
            <div className="stat-sub">Live PHR Registry</div>
          </div>

          <div className="stat-card">
            <div className="stat-label">New This Week</div>
            <div className="stat-val">{Math.min(stats.totalPatients, 8)}</div>
            <div className="stat-sub">SIM OTP Verified</div>
          </div>

          <div className="stat-card" style={{ borderLeft: '4px solid var(--e500)' }}>
            <div className="stat-label" style={{ color: 'var(--e500)' }}>
              Pending Reviews
            </div>
            <div className="stat-val" style={{ color: 'var(--e500)' }}>
              {stats.pendingReviews}
            </div>
            <div className="stat-sub neg">Abnormal flags</div>
          </div>

          <div className="stat-card">
            <div className="stat-label">Verified Reports</div>
            <div className="stat-val">{stats.totalReports}</div>
            <div className="stat-sub">Longitudinal DB</div>
          </div>
        </div>

        {/* 2-Column Section */}
        <div className="g2">
          {/* Patients Needing Attention */}
          <div className="card">
            <div className="fb mb3">
              <div className="sec-title" style={{ marginBottom: 0 }}>
                Patients Needing Attention
              </div>
              <button
                className="btn bg btn-sm"
                style={{ color: 'var(--t600)' }}
                onClick={() => navigate('/summary/p-fk-001')}
              >
                View All →
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {patientsNeedingAttention.map((pat) => (
                <div
                  key={pat.id}
                  className="pat-row"
                  style={{
                    borderLeft: `4px solid ${pat.severity === 'critical' ? 'var(--e500)' : 'var(--w500)'}`,
                    paddingLeft: '12px',
                    borderRadius: '4px',
                    background: pat.severity === 'critical' ? '#fffaf9' : '#fffdfa',
                  }}
                >
                  <div
                    className="pat-av"
                    style={{
                      background: pat.severity === 'critical' ? 'var(--e100)' : 'var(--w100)',
                      color: pat.severity === 'critical' ? 'var(--e700)' : 'var(--w700)',
                    }}
                  >
                    {pat.initials}
                  </div>

                  <div style={{ flex: 1 }}>
                    <div className="pat-name">
                      {pat.name}, {pat.age}
                      {pat.gender}
                    </div>
                    <div className="pat-meta">
                      {pat.conditions} · {pat.date}
                    </div>
                    <div className="pat-conds">
                      {pat.tags.map((t, idx) => (
                        <span
                          key={idx}
                          className="tag"
                          style={{
                            background: t.type === 'critical' ? 'var(--e100)' : 'var(--w100)',
                            color: t.type === 'critical' ? 'var(--e700)' : 'var(--w700)',
                          }}
                        >
                          {t.label}
                        </span>
                      ))}
                    </div>
                  </div>

                  <button
                    className={`btn btn-sm ${pat.id === 'p-fk-001' ? 'bp' : 'bs'}`}
                    onClick={() => navigate(`/summary/${pat.id}`)}
                  >
                    View
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Recent Activity */}
          <div className="card">
            <div className="sec-title">Recent Activity</div>

            <div style={{ fontSize: '11px', fontWeight: '700', color: 'var(--n400)', textTransform: 'uppercase', letterSpacing: '.05em', marginBottom: '10px' }}>
              TODAY
            </div>

            <div className="act-item">
              <div className="act-icon" style={{ background: 'var(--t100)', color: 'var(--t700)' }}>
                ↑
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: '13.5px', color: 'var(--n900)' }}>
                  <strong>Fatima K.</strong> uploaded a new blood sugar report
                </div>
                <div style={{ fontSize: '11.5px', color: 'var(--n500)', marginTop: '2px' }}>
                  2 minutes ago · Aga Khan Labs
                </div>
              </div>
              <span className="badge ba">3 abnormal</span>
            </div>

            <div className="act-item">
              <div className="act-icon" style={{ background: 'var(--e100)', color: 'var(--e700)' }}>
                !
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: '13.5px', color: 'var(--n900)' }}>
                  <strong>Ahmed R.</strong> recorded a high fasting glucose spike (210 mg/dL)
                </div>
                <div style={{ fontSize: '11.5px', color: 'var(--n500)', marginTop: '2px' }}>
                  15 minutes ago
                </div>
              </div>
              <button
                className="btn btn-sm bs"
                onClick={() => navigate('/summary/p-fk-001')}
              >
                Review
              </button>
            </div>

            <div className="act-item">
              <div className="act-icon" style={{ background: 'var(--s100)', color: 'var(--s700)' }}>
                ✓
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: '13.5px', color: 'var(--n900)' }}>
                  <strong>Sara M.</strong> acknowledged your Metformin dose recommendation
                </div>
                <div style={{ fontSize: '11.5px', color: 'var(--n500)', marginTop: '2px' }}>
                  1 hour ago
                </div>
              </div>
            </div>

            <div style={{ fontSize: '11px', fontWeight: '700', color: 'var(--n400)', textTransform: 'uppercase', letterSpacing: '.05em', margin: '14px 0 10px' }}>
              YESTERDAY
            </div>

            <div className="act-item">
              <div className="act-icon" style={{ background: 'var(--t100)', color: 'var(--t700)' }}>
                ↑
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: '13.5px', color: 'var(--n900)' }}>
                  <strong>Ali K.</strong> uploaded a kidney function panel
                </div>
                <div style={{ fontSize: '11.5px', color: 'var(--n500)', marginTop: '2px' }}>
                  Yesterday, 4:30 PM · Chughtai Lab
                </div>
              </div>
            </div>

            <div className="act-item">
              <div className="act-icon" style={{ background: 'var(--t100)', color: 'var(--t700)' }}>
                +
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: '13.5px', color: 'var(--n900)' }}>
                  New patient <strong>Zainab M.</strong> linked via QR code
                </div>
                <div style={{ fontSize: '11.5px', color: 'var(--n500)', marginTop: '2px' }}>
                  Yesterday, 2:15 PM
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
