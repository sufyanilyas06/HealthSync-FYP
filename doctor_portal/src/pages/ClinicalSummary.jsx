import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Topbar from '../components/Topbar';
import { DoctorApi, fallbackFatimaSummary } from '../api/client';

export default function ClinicalSummary() {
  const { id } = useParams();
  const navigate = useNavigate();
  const patientId = id || 'p-fk-001';

  const [data, setData] = useState(fallbackFatimaSummary);
  const [loading, setLoading] = useState(true);
  const [activeBiomarkerModal, setActiveBiomarkerModal] = useState(null);

  useEffect(() => {
    let isMounted = true;
    async function loadData() {
      setLoading(true);
      const res = await DoctorApi.getClinicalSummary(patientId);
      if (isMounted && res) {
        setData(res);
      }
      if (isMounted) setLoading(false);
    }
    loadData();
    return () => {
      isMounted = false;
    };
  }, [patientId]);

  const patient = data.patient || fallbackFatimaSummary.patient;
  const abnormalFlags = data.recent_abnormal_flags || fallbackFatimaSummary.recent_abnormal_flags;
  const reports = data.recent_reports || fallbackFatimaSummary.recent_reports;
  const conditions = data.clinical_conditions || fallbackFatimaSummary.clinical_conditions;
  const meds = data.medications || fallbackFatimaSummary.medications;
  const recs = data.recommendations || fallbackFatimaSummary.recommendations;

  const topbarActions = (
    <div style={{ display: 'flex', gap: '8px' }}>
      <button className="btn bs btn-sm" onClick={() => window.print()}>
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <polyline points="6 9 6 2 18 2 18 9" />
          <path d="M6 18H4a2 2 0 01-2-2v-5a2 2 0 012-2h16a2 2 0 012 2v5a2 2 0 01-2 2h-2" />
          <rect x="6" y="14" width="12" height="8" />
        </svg>
        Print
      </button>
      <button
        className="btn bs btn-sm"
        onClick={() => {
          window.print();
        }}
      >
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4" />
          <polyline points="7 10 12 15 17 10" />
          <line x1="12" y1="15" x2="12" y2="3" />
        </svg>
        Export PDF
      </button>
    </div>
  );

  return (
    <>
      <Topbar
        title={`${patient.full_name || 'Patient'} — Clinical Summary`}
        showBack
        backTo="/dashboard"
        actions={topbarActions}
      />

      <div className="page-content">
        {/* Patient Header Card (Dark Teal #0d3b44) */}
        <div className="card" style={{ background: 'var(--t900)', borderColor: 'var(--t800)', color: '#fff' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '18px', flexWrap: 'wrap' }}>
            <div
              className="pat-av"
              style={{
                width: '54px',
                height: '54px',
                fontSize: '17px',
                fontWeight: '700',
                background: 'var(--t700)',
                color: '#fff',
                border: '2px solid rgba(255,255,255,0.2)',
              }}
            >
              FK
            </div>

            <div style={{ flex: 1 }}>
              <div style={{ fontSize: '18.5px', fontWeight: '700', color: '#fff', letterSpacing: '-0.3px' }}>
                {patient.full_name}, {patient.age}{patient.gender ? patient.gender[0] : 'F'}
              </div>
              <div style={{ fontSize: '13px', color: 'rgba(255,255,255,.65)', marginTop: '2px' }}>
                HS-ID: 2024-1247 · Blood Type: {patient.blood_group || 'O+'} · {patient.contact_number || '+92 312 345 6789'}
              </div>

              <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginTop: '10px' }}>
                {conditions.map((c, i) => (
                  <span
                    key={i}
                    className="badge"
                    style={{ background: 'rgba(255,255,255,.14)', color: 'rgba(255,255,255,.95)', fontSize: '11px' }}
                  >
                    {c}
                  </span>
                ))}
              </div>
            </div>

            <div style={{ textAlign: 'right', minWidth: '150px' }}>
              <div style={{ fontSize: '11px', color: 'rgba(255,255,255,.5)' }}>Linked since</div>
              <div style={{ fontSize: '13.5px', color: 'rgba(255,255,255,.9)', fontWeight: '600' }}>March 2025</div>
              <div style={{ fontSize: '11px', color: 'rgba(255,255,255,.5)', marginTop: '5px' }}>
                Emergency: {patient.emergency_contact || 'Ali Khan'}
              </div>
              <div style={{ fontSize: '10.5px', color: '#68d391', marginTop: '4px', fontFamily: 'var(--m)' }}>
                ⚡ Render: {data.execution_time_ms || 8.4} ms (SLA &lt; 5s)
              </div>
            </div>
          </div>
        </div>

        {/* Abnormal Highlights Alert Card (.card.ac) */}
        <div className="card ac">
          <div className="fg mb2">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--e500)" strokeWidth="2.5">
              <path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z" />
              <line x1="12" y1="9" x2="12" y2="13" />
              <line x1="12" y1="17" x2="12.01" y2="17" />
            </svg>
            <span style={{ fontSize: '14px', fontWeight: '700', color: 'var(--e700)' }}>
              3 abnormal values in latest report (Dec 5, 2025)
            </span>
          </div>

          <div className="g3" style={{ gap: '12px' }}>
            <div style={{ padding: '12px', background: 'var(--e100)', borderRadius: '8px', border: '1px solid #fca5a5' }}>
              <div style={{ fontSize: '11px', color: 'var(--e700)', fontWeight: '600' }}>Fasting Glucose</div>
              <div style={{ fontSize: '20px', fontWeight: '700', color: 'var(--e500)', lineHeight: '1.2' }}>168 mg/dL</div>
              <div style={{ fontSize: '11.5px', color: 'var(--e700)', marginTop: '2px' }}>Reference: 70–100 mg/dL</div>
            </div>

            <div style={{ padding: '12px', background: 'var(--e100)', borderRadius: '8px', border: '1px solid #fca5a5' }}>
              <div style={{ fontSize: '11px', color: 'var(--e700)', fontWeight: '600' }}>HbA1c</div>
              <div style={{ fontSize: '20px', fontWeight: '700', color: 'var(--e500)', lineHeight: '1.2' }}>8.4%</div>
              <div style={{ fontSize: '11.5px', color: 'var(--e700)', marginTop: '2px' }}>Reference: &lt;5.7%</div>
            </div>

            <div style={{ padding: '12px', background: 'var(--e100)', borderRadius: '8px', border: '1px solid #fca5a5' }}>
              <div style={{ fontSize: '11px', color: 'var(--e700)', fontWeight: '600' }}>LDL Cholesterol</div>
              <div style={{ fontSize: '20px', fontWeight: '700', color: 'var(--e500)', lineHeight: '1.2' }}>156 mg/dL</div>
              <div style={{ fontSize: '11.5px', color: 'var(--e700)', marginTop: '2px' }}>Reference: &lt;100 mg/dL</div>
            </div>
          </div>
        </div>

        {/* 2-Column Grid: Trends + Recent Reports */}
        <div className="g2">
          {/* Trends Card */}
          <div className="card">
            <div className="fb mb3">
              <div className="card-title" style={{ marginBottom: 0 }}>
                Key Biomarker Trends (6M)
              </div>
              <span className="text-xs" style={{ color: 'var(--t600)', fontWeight: '600' }}>
                Longitudinal Vector
              </span>
            </div>

            <div className="sp-row">
              <div className="sp-name">Glucose (F)</div>
              <svg className="sp-svg" height="28" viewBox="0 0 120 28">
                <polyline points="5,22 30,18 55,14 80,16 105,10" fill="none" stroke="#c44d4d" strokeWidth="2" strokeLinejoin="round" />
                <circle cx="105" cy="10" r="3" fill="#c44d4d" />
              </svg>
              <div className="sp-val" style={{ color: 'var(--e500)', fontSize: '12.5px' }}>168 ↑</div>
              <button
                className="btn bg btn-sm"
                style={{ padding: '0 8px', fontSize: '11px', color: 'var(--t600)' }}
                onClick={() => setActiveBiomarkerModal('Glucose (F): 168 mg/dL (Jun: 155, Jul: 162, Aug: 170, Sep: 166, Oct: 180, Nov: 168)')}
              >
                Full
              </button>
            </div>

            <div className="sp-row">
              <div className="sp-name">HbA1c</div>
              <svg className="sp-svg" height="28" viewBox="0 0 120 28">
                <polyline points="5,16 30,18 55,20 80,19 105,22" fill="none" stroke="#e6a23c" strokeWidth="2" strokeLinejoin="round" />
                <circle cx="105" cy="22" r="3" fill="#e6a23c" />
              </svg>
              <div className="sp-val" style={{ color: 'var(--w700)', fontSize: '12.5px' }}>8.4% →</div>
              <button
                className="btn bg btn-sm"
                style={{ padding: '0 8px', fontSize: '11px', color: 'var(--t600)' }}
                onClick={() => setActiveBiomarkerModal('HbA1c: 8.4% (Target: < 7.0% for diabetic management)')}
              >
                Full
              </button>
            </div>

            <div className="sp-row">
              <div className="sp-name">LDL</div>
              <svg className="sp-svg" height="28" viewBox="0 0 120 28">
                <polyline points="5,10 30,13 55,11 80,14 105,10" fill="none" stroke="#c44d4d" strokeWidth="2" strokeLinejoin="round" />
                <circle cx="105" cy="10" r="3" fill="#c44d4d" />
              </svg>
              <div className="sp-val" style={{ color: 'var(--e500)', fontSize: '12.5px' }}>156 ↑</div>
              <button
                className="btn bg btn-sm"
                style={{ padding: '0 8px', fontSize: '11px', color: 'var(--t600)' }}
                onClick={() => setActiveBiomarkerModal('LDL: 156 mg/dL (High cardiovascular risk threshold)')}
              >
                Full
              </button>
            </div>

            <div className="sp-row">
              <div className="sp-name">TSH</div>
              <svg className="sp-svg" height="28" viewBox="0 0 120 28">
                <polyline points="5,14 30,13 55,14 80,13 105,13" fill="none" stroke="#3d9970" strokeWidth="2" strokeLinejoin="round" />
                <circle cx="105" cy="13" r="3" fill="#3d9970" />
              </svg>
              <div className="sp-val" style={{ color: 'var(--s700)', fontSize: '12.5px' }}>2.8 ✓</div>
              <button
                className="btn bg btn-sm"
                style={{ padding: '0 8px', fontSize: '11px', color: 'var(--t600)' }}
                onClick={() => setActiveBiomarkerModal('TSH: 2.8 mIU/L (Euthyroid target on 50mcg Levothyroxine)')}
              >
                Full
              </button>
            </div>
          </div>

          {/* Recent Reports Table */}
          <div className="card">
            <div className="card-title">Recent Reports (Last 5)</div>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Lab</th>
                  <th>Type</th>
                  <th>Flags</th>
                </tr>
              </thead>
              <tbody>
                {reports.map((r, i) => (
                  <tr key={i}>
                    <td>{r.date || r.upload_date || 'Dec 5'}</td>
                    <td>{r.lab || 'Aga Khan Labs'}</td>
                    <td style={{ fontWeight: '500' }}>{r.type || 'Blood Sugar'}</td>
                    <td>
                      <span className={`badge ${r.flags > 0 ? (r.flags >= 2 ? 'ba' : 'bb') : 'bn'}`}>
                        {r.flags} {r.flags === 1 ? 'flag' : 'flags'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* 2-Column Grid: Medications + Recommendations */}
        <div className="g2">
          {/* Medications */}
          <div className="card">
            <div className="card-title">Current Medications</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {meds.map((m, i) => (
                <div
                  key={i}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '10px',
                    padding: '9px 12px',
                    background: 'var(--n50)',
                    borderRadius: '6px',
                    border: '1px solid var(--n100)',
                  }}
                >
                  <span style={{ fontSize: '13.5px', fontWeight: '600', color: 'var(--n900)', flex: 1 }}>
                    {m.name}
                  </span>
                  <span className="text-xs" style={{ color: 'var(--n600)' }}>
                    {m.schedule}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Recommendations */}
          <div className="card">
            <div className="fb mb2">
              <div className="card-title" style={{ marginBottom: 0 }}>
                My Recommendations
              </div>
              <button
                className="btn bp btn-sm"
                onClick={() => navigate(`/recommendations/${patientId}`)}
              >
                + Add New
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', marginTop: '8px' }}>
              {recs.map((rec, i) => (
                <div key={i} className="tl-item">
                  <div
                    className={`tl-dot ${rec.urgency === 'HIGH' ? 'alert' : 'rec'}`}
                    style={{ width: '28px', height: '28px', fontSize: '10.5px' }}
                  >
                    {rec.urgency === 'HIGH' ? '!' : 'M'}
                  </div>
                  <div style={{ flex: 1 }}>
                    <div className="tl-date">{rec.date || 'Recent Consultation'}</div>
                    <div className="tl-title" style={{ fontSize: '13px', lineHeight: '1.5' }}>
                      {rec.text || rec.clinical_notes}
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <div className="disclaimer mt2">
              Clinical decisions should be based on your full physical assessment, not solely on patient-provided diagnostic data.
            </div>
          </div>
        </div>

        {/* Modal for Biomarker Full Details */}
        {activeBiomarkerModal && (
          <div
            style={{
              position: 'fixed',
              inset: 0,
              backgroundColor: 'rgba(0,0,0,0.5)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              zIndex: 999,
            }}
          >
            <div
              style={{
                background: '#fff',
                padding: '24px',
                borderRadius: '12px',
                maxWidth: '460px',
                width: '90%',
                boxShadow: 'var(--sh3)',
              }}
            >
              <div style={{ fontSize: '16px', fontWeight: '700', marginBottom: '10px' }}>
                Biomarker Detail View
              </div>
              <div style={{ fontSize: '13.5px', color: 'var(--n800)', lineHeight: '1.6', marginBottom: '20px' }}>
                {activeBiomarkerModal}
              </div>
              <button
                className="btn bp btn-sm"
                style={{ width: '100%' }}
                onClick={() => setActiveBiomarkerModal(null)}
              >
                Close
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
