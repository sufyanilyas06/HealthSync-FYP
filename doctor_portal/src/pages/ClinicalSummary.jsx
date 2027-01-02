import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Topbar from '../components/Topbar';
import { DoctorApi } from '../api/client';
import { ScientificText } from '../utils/unitFormatter';

function formatRemaining(totalSeconds) {
  if (totalSeconds == null) return '24h Scoped';
  if (totalSeconds <= 0) return 'Expired';
  const hrs = Math.floor(totalSeconds / 3600);
  const mins = Math.floor((totalSeconds % 3600) / 60);
  return `${hrs}h ${String(mins).padStart(2, '0')}m remaining`;
}

function buildSparklinePoints(values = []) {
  if (!values || values.length === 0) return '5,14 115,14';
  const pts = values.length === 1 ? [values[0], values[0]] : values;
  const minVal = Math.min(...pts);
  const maxVal = Math.max(...pts);
  const range = maxVal - minVal || 1;
  return pts
    .map((v, i) => {
      const x = 5 + (100 / Math.max(pts.length - 1, 1)) * i;
      const y = 24 - ((v - minVal) / range) * 18;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
}

export default function ClinicalSummary() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [accessError, setAccessError] = useState(null);
  const [remainingSeconds, setRemainingSeconds] = useState(null);
  const [activeBiomarkerModal, setActiveBiomarkerModal] = useState(null);

  useEffect(() => {
    let isMounted = true;
    async function loadData() {
      setLoading(true);
      setAccessError(null);
      try {
        const res = await DoctorApi.getClinicalSummary(id);
        if (isMounted && res) {
          setData(res);
          setRemainingSeconds(res.patient?.remaining_seconds ?? null);
        }
      } catch (err) {
        if (isMounted) {
          const status = err.response?.status;
          const detail = err.response?.data?.detail;
          if (status === 403) {
            setAccessError(
              detail || 'Access expired or revoked by the patient. Ask the patient to scan your Clinic QR code again.'
            );
          } else {
            setAccessError(detail || 'Unable to load patient clinical summary.');
          }
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    }
    if (id) loadData();
    return () => {
      isMounted = false;
    };
  }, [id]);

  // Tick remaining access countdown
  useEffect(() => {
    if (remainingSeconds == null) return;
    const t = setInterval(() => {
      setRemainingSeconds((prev) => (prev != null && prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(t);
  }, [remainingSeconds != null]);

  const topbarActions = (
    <div style={{ display: 'flex', gap: '8px' }}>
      <button className="btn bs btn-sm" onClick={() => window.print()}>
        Print / Export PDF
      </button>
    </div>
  );

  if (loading) {
    return (
      <>
        <Topbar title="Loading Clinical Summary…" showBack backTo="/dashboard" />
        <div className="page-content" style={{ textAlign: 'center', padding: '60px', color: 'var(--n500)' }}>
          Retrieving verified patient summary…
        </div>
      </>
    );
  }

  if (accessError || !data) {
    return (
      <>
        <Topbar title="Access Restricted" showBack backTo="/dashboard" />
        <div className="page-content" style={{ maxWidth: '580px', margin: '40px auto' }}>
          <div className="card" style={{ textAlign: 'center', padding: '36px 28px', borderColor: '#fca5a5', background: '#fffaf9' }}>
            <div style={{ fontSize: '36px', marginBottom: '12px' }}>🔒</div>
            <div style={{ fontSize: '18px', fontWeight: '700', color: 'var(--e700)', marginBottom: '8px' }}>
              Patient Access Expired or Revoked
            </div>
            <div style={{ fontSize: '13.5px', color: 'var(--n700)', lineHeight: '1.6', marginBottom: '22px' }}>
              {accessError}
            </div>
            <button className="btn bp" onClick={() => navigate('/dashboard')}>
              ← Return to Dashboard & Show Clinic QR
            </button>
          </div>
        </div>
      </>
    );
  }

  const patient = data.patient;
  const abnormalFlags = data.recent_abnormal_flags || [];
  const reports = data.recent_reports || [];
  const conditions = data.clinical_conditions || [];
  const sparklines = data.sparklines || [];
  const recs = data.recommendations || [];

  const initials = (patient.full_name || 'PT')
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() || '')
    .join('');

  const shortHsId = patient.patient_id ? `HS-${String(patient.patient_id).slice(0, 6).toUpperCase()}` : 'HS-PHR';
  const linkedSinceStr = patient.linked_since
    ? new Date(patient.linked_since).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
    : 'Active Session';

  const medicationsList = (patient.current_medications || 'None reported')
    .split(',')
    .map((m) => m.trim())
    .filter(Boolean);

  return (
    <>
      <Topbar
        title={`${patient.full_name} — Clinical Summary`}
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
              {initials}
            </div>

            <div style={{ flex: 1 }}>
              <div style={{ fontSize: '18.5px', fontWeight: '700', color: '#fff', letterSpacing: '-0.3px' }}>
                {patient.full_name}, {patient.age}
                {patient.gender ? patient.gender[0] : ''}
              </div>
              <div style={{ fontSize: '13px', color: 'rgba(255,255,255,.7)', marginTop: '2px' }}>
                {shortHsId} · Blood Type: {patient.blood_group || 'O+'} · {patient.contact_number || patient.email_address}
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

            <div className="summary-meta">
              <div style={{ fontSize: '11px', color: 'rgba(255,255,255,.55)' }}>Consented Access</div>
              <div style={{ fontSize: '13px', color: '#86efac', fontWeight: '600', fontFamily: 'var(--m)' }}>
                ⏱ {formatRemaining(remainingSeconds)}
              </div>
              <div style={{ fontSize: '11px', color: 'rgba(255,255,255,.55)', marginTop: '4px' }}>
                Linked: {linkedSinceStr}
              </div>
              <div style={{ fontSize: '10.5px', color: 'rgba(255,255,255,.65)', marginTop: '4px', fontFamily: 'var(--m)' }}>
                ⚡ Render: {data.execution_time_ms} ms (SLA &lt; 5s)
              </div>
            </div>
          </div>
        </div>

        {/* Abnormal Highlights Alert Card */}
        {abnormalFlags.length > 0 ? (
          <div className="card ac">
            <div className="fg mb2">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--e500)" strokeWidth="2.5">
                <path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z" />
                <line x1="12" y1="9" x2="12" y2="13" />
                <line x1="12" y1="17" x2="12.01" y2="17" />
              </svg>
              <span style={{ fontSize: '14px', fontWeight: '700', color: 'var(--e700)' }}>
                {abnormalFlags.length} abnormal value{abnormalFlags.length === 1 ? '' : 's'} in latest report
                {abnormalFlags[0]?.recorded_at ? ` (${abnormalFlags[0].recorded_at})` : ''}
              </span>
            </div>

            <div className="g3" style={{ gap: '12px' }}>
              {abnormalFlags.map((flag, idx) => (
                <div
                  key={idx}
                  style={{
                    padding: '12px',
                    background: 'var(--e100)',
                    borderRadius: '8px',
                    border: '1px solid #fca5a5',
                  }}
                >
                  <div style={{ fontSize: '11px', color: 'var(--e700)', fontWeight: '600' }}>
                    {flag.marker_name} ({flag.risk_flag.toUpperCase()})
                  </div>
                  <div style={{ fontSize: '20px', fontWeight: '700', color: 'var(--e500)', lineHeight: '1.2' }}>
                    <ScientificText text={`${flag.extracted_value} ${flag.unit || ''}`} />
                  </div>
                  <div style={{ fontSize: '11.5px', color: 'var(--e700)', marginTop: '2px' }}>
                    Reference: <ScientificText text={flag.reference_range || 'Standard'} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="card" style={{ background: '#f0fdf4', borderColor: '#bbf7d0' }}>
            <div style={{ fontSize: '13.5px', fontWeight: '600', color: 'var(--s700)' }}>
              ✓ No abnormal biomarkers flagged in the latest verified report.
            </div>
          </div>
        )}

        {/* AI Longitudinal Narrative */}
        <div className="card" style={{ background: 'var(--t50)', borderColor: 'var(--t200)' }}>
          <div className="fb mb2">
            <div className="card-title" style={{ marginBottom: 0, color: 'var(--t800)' }}>
              AI Longitudinal Summary
            </div>
            <span className="badge" style={{ background: 'var(--t100)', color: 'var(--t800)' }}>
              DECISION SUPPORT
            </span>
          </div>
          <div style={{ fontSize: '13px', color: 'var(--n800)', lineHeight: '1.6' }}>
            {data.ai_summary}
          </div>
          <div style={{ fontSize: '11px', color: 'var(--n500)', marginTop: '8px', fontStyle: 'italic' }}>
            {data.disclaimer}
          </div>
        </div>

        {/* 2-Column Grid: Dynamic Sparkline Trends + Recent Reports */}
        <div className="g2">
          {/* Dynamic Biomarker Trends Card */}
          <div className="card">
            <div className="fb mb3">
              <div className="card-title" style={{ marginBottom: 0 }}>
                Key Biomarker Trends
              </div>
              <span className="text-xs" style={{ color: 'var(--t600)', fontWeight: '600' }}>
                Longitudinal History
              </span>
            </div>

            {sparklines.length === 0 ? (
              <div style={{ fontSize: '12.5px', color: 'var(--n500)', padding: '14px 0' }}>
                No verified biomarker observations recorded yet.
              </div>
            ) : (
              sparklines.map((sp, idx) => {
                const isAbn = sp.risk_flag !== 'normal';
                const strokeColor =
                  sp.risk_flag === 'high' || sp.risk_flag === 'critical'
                    ? '#c44d4d'
                    : sp.risk_flag === 'low'
                    ? '#e6a23c'
                    : '#3d9970';
                const poly = buildSparklinePoints(sp.points);
                const lastPt = poly.split(' ').pop().split(',');

                return (
                  <div key={idx} className="sp-row">
                    <div className="sp-name">{sp.marker_name}</div>
                    <svg className="sp-svg" height="28" viewBox="0 0 120 28">
                      <polyline
                        points={poly}
                        fill="none"
                        stroke={strokeColor}
                        strokeWidth="2"
                        strokeLinejoin="round"
                      />
                      <circle cx={lastPt[0]} cy={lastPt[1]} r="3" fill={strokeColor} />
                    </svg>
                    <div
                      className="sp-val"
                      style={{ color: isAbn ? 'var(--e500)' : 'var(--s700)', fontSize: '12px' }}
                    >
                      <ScientificText text={sp.display_value} />
                    </div>
                    <button
                      className="btn bg btn-sm"
                      style={{ padding: '0 8px', fontSize: '11px', color: 'var(--t600)' }}
                      onClick={() =>
                        setActiveBiomarkerModal({
                          name: sp.marker_name,
                          unit: sp.unit,
                          minRef: sp.min_ref,
                          maxRef: sp.max_ref,
                          points: sp.points,
                          dates: sp.dates,
                        })
                      }
                    >
                      History
                    </button>
                  </div>
                );
              })
            )}
          </div>

          {/* Recent Reports Table */}
          <div className="card">
            <div className="card-title">Recent Verified Reports (Last 5)</div>
            {reports.length === 0 ? (
              <div style={{ fontSize: '12.5px', color: 'var(--n500)', padding: '14px 0' }}>
                This patient has not uploaded any verified laboratory reports yet.
              </div>
            ) : (
              <div className="table-scroll">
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
                      <tr key={r.report_id || i}>
                        <td>{r.upload_date || 'Recent'}</td>
                        <td>{r.lab_name || 'Diagnostic Lab'}</td>
                        <td style={{ fontWeight: '500' }}>{r.report_type || 'Lab Panel'}</td>
                        <td>
                          <span className={`badge ${r.abnormal_count > 0 ? (r.abnormal_count >= 2 ? 'ba' : 'bb') : 'bn'}`}>
                            {r.abnormal_count} {r.abnormal_count === 1 ? 'flag' : 'flags'}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        {/* 2-Column Grid: Medications & Allergies + Recommendations */}
        <div className="g2">
          <div className="card">
            <div className="card-title">Patient Reported Medications & Allergies</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginBottom: '14px' }}>
              {medicationsList.map((med, i) => (
                <div
                  key={i}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    padding: '9px 12px',
                    background: 'var(--n50)',
                    borderRadius: '6px',
                    border: '1px solid var(--n100)',
                    fontSize: '13px',
                    fontWeight: '500',
                    color: 'var(--n900)',
                  }}
                >
                  {med}
                </div>
              ))}
            </div>
            <div style={{ fontSize: '11.5px', fontWeight: '700', color: 'var(--n500)', textTransform: 'uppercase', marginBottom: '4px' }}>
              Known Allergies
            </div>
            <div style={{ fontSize: '13px', color: 'var(--n800)' }}>
              {patient.allergies || 'No known allergies'}
            </div>
          </div>

          <div className="card">
            <div className="fb mb2">
              <div className="card-title" style={{ marginBottom: 0 }}>
                Clinical Recommendations
              </div>
              <button
                className="btn bp btn-sm"
                onClick={() => navigate(`/recommendations/${patient.patient_id}`)}
              >
                + Add Recommendation
              </button>
            </div>

            {recs.length === 0 ? (
              <div style={{ fontSize: '12.5px', color: 'var(--n500)', padding: '12px 0' }}>
                No clinical recommendations published yet. Click "+ Add Recommendation" to advise this patient.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', marginTop: '8px' }}>
                {recs.map((rec, i) => {
                  const isHigh = (rec.urgency_level || '').toUpperCase() === 'HIGH';
                  const createdStr = rec.created_at
                    ? new Date(rec.created_at).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })
                    : 'Recent';
                  return (
                    <div key={rec.recommendation_id || i} className="tl-item">
                      <div
                        className={`tl-dot ${isHigh ? 'alert' : 'rec'}`}
                        style={{ width: '28px', height: '28px', fontSize: '10.5px' }}
                      >
                        {isHigh ? '!' : 'R'}
                      </div>
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <div className="tl-date">
                          {createdStr} · {rec.doctor_name} · {rec.rec_type || 'Follow-up Test'} · {(rec.urgency_level || 'Medium').toUpperCase()}
                        </div>
                        <div className="tl-title" style={{ fontSize: '13px', lineHeight: '1.5' }}>
                          {rec.clinical_notes}
                        </div>
                        {rec.follow_up_date && (
                          <div style={{ fontSize: '11.5px', color: 'var(--t700)', marginTop: '2px' }}>
                            Follow-up: {rec.follow_up_date}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            <div className="disclaimer mt2">
              Clinical decisions should be based on your full physical assessment, not solely on patient-provided diagnostic data.
            </div>
          </div>
        </div>

        {/* Modal for Biomarker Full History */}
        {activeBiomarkerModal && (
          <div
            onClick={() => setActiveBiomarkerModal(null)}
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
              onClick={(e) => e.stopPropagation()}
              style={{
                background: '#fff',
                padding: '24px',
                borderRadius: '12px',
                maxWidth: '460px',
                width: '90%',
                boxShadow: 'var(--sh3)',
              }}
            >
              <div style={{ fontSize: '16px', fontWeight: '700', marginBottom: '6px' }}>
                {activeBiomarkerModal.name} — Recorded History
              </div>
              {activeBiomarkerModal.minRef != null && activeBiomarkerModal.maxRef != null && (
                <div style={{ fontSize: '12px', color: 'var(--s700)', marginBottom: '12px' }}>
                  Reference Range:{' '}
                  <ScientificText
                    text={`${activeBiomarkerModal.minRef}–${activeBiomarkerModal.maxRef} ${activeBiomarkerModal.unit || ''}`}
                  />
                </div>
              )}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', marginBottom: '18px' }}>
                {(activeBiomarkerModal.dates || []).map((dt, idx) => (
                  <div
                    key={idx}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      padding: '8px 10px',
                      background: 'var(--n50)',
                      borderRadius: '6px',
                      fontSize: '13px',
                    }}
                  >
                    <span>{dt}</span>
                    <strong style={{ fontFamily: 'var(--m)' }}>
                      <ScientificText text={`${activeBiomarkerModal.points[idx]} ${activeBiomarkerModal.unit || ''}`} />
                    </strong>
                  </div>
                ))}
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
