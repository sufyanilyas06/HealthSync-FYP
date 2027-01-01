import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { QRCodeSVG } from 'qrcode.react';
import Topbar from '../components/Topbar';
import { DoctorApi, getStoredDoctorProfile } from '../api/client';

function formatCountdown(totalSeconds) {
  if (totalSeconds == null || totalSeconds <= 0) return 'Expired';
  const hrs = Math.floor(totalSeconds / 3600);
  const mins = Math.floor((totalSeconds % 3600) / 60);
  const secs = totalSeconds % 60;
  if (hrs > 0) return `${hrs}h ${String(mins).padStart(2, '0')}m left`;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export default function DoctorDashboard() {
  const navigate = useNavigate();
  const doctor = getStoredDoctorProfile() || {};

  const [patients, setPatients] = useState([]);
  const [recentActivity, setRecentActivity] = useState([]);
  const [stats, setStats] = useState({ totalPatients: 0, totalReports: 0, pendingReviews: 0 });
  const [searchQuery, setSearchQuery] = useState('');
  const [loadingPatients, setLoadingPatients] = useState(true);

  // Live 5-minute Rotating QR State
  const [qrData, setQrData] = useState(null);
  const [qrSecondsLeft, setQrSecondsLeft] = useState(0);
  const [loadingQr, setLoadingQr] = useState(false);
  const [showQrModal, setShowQrModal] = useState(false);

  const loadLinkedPatients = useCallback(async () => {
    try {
      const data = await DoctorApi.getLinkedPatients();
      if (data) {
        setPatients(data.patients || []);
        setRecentActivity(data.recent_activity || []);
        setStats({
          totalPatients: data.total_patients || 0,
          totalReports: data.total_reports || 0,
          pendingReviews: data.pending_reviews || 0,
        });
      }
    } catch (err) {
      console.error('Failed to fetch linked patients:', err);
    } finally {
      setLoadingPatients(false);
    }
  }, []);

  const refreshPairingQr = useCallback(async () => {
    setLoadingQr(true);
    try {
      const res = await DoctorApi.generatePairingQr();
      setQrData(res);
      setQrSecondsLeft(res.expires_in_seconds || 300);
    } catch (err) {
      console.error('Failed to generate pairing QR:', err);
    } finally {
      setLoadingQr(false);
    }
  }, []);

  // Initial load + 6-second live sync polling (patients appear instantly on scan & disappear on revoke)
  useEffect(() => {
    loadLinkedPatients();
    refreshPairingQr();

    const pollInterval = setInterval(() => {
      loadLinkedPatients();
    }, 6000);

    return () => clearInterval(pollInterval);
  }, [loadLinkedPatients, refreshPairingQr]);

  // 1-second countdown for QR rotation (auto-refreshes every 5 minutes) & patient remaining times
  useEffect(() => {
    const tick = setInterval(() => {
      setQrSecondsLeft((prev) => {
        if (prev <= 0) return 0;
        if (prev === 1) {
          refreshPairingQr();
          return 300;
        }
        return prev - 1;
      });
      setPatients((prevList) =>
        prevList
          .map((p) => ({
            ...p,
            remaining_seconds: Math.max(0, (p.remaining_seconds || 0) - 1),
          }))
          .filter((p) => p.remaining_seconds > 0)
      );
    }, 1000);

    return () => clearInterval(tick);
  }, [refreshPairingQr]);

  const filteredPatients = patients.filter((p) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      p.name.toLowerCase().includes(q) ||
      (p.conditions || '').toLowerCase().includes(q) ||
      p.id.toLowerCase().includes(q)
    );
  });

  const formattedCode = qrData?.pairing_code
    ? `${qrData.pairing_code.slice(0, 3)} ${qrData.pairing_code.slice(3)}`
    : '--- ---';

  const topbarActions = (
    <button
      className="btn bp btn-sm"
      onClick={() => setShowQrModal(true)}
      style={{ display: 'flex', alignItems: 'center', gap: '6px' }}
    >
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <rect x="3" y="3" width="7" height="7" />
        <rect x="14" y="3" width="7" height="7" />
        <rect x="3" y="14" width="7" height="7" />
        <path d="M14 14h3v3h-3zM20 14v6h-6" />
      </svg>
      Link Patient (Show QR)
    </button>
  );

  return (
    <>
      <Topbar
        title={`Doctor Dashboard · ${doctor.full_name || 'Physician'}`}
        actions={topbarActions}
        searchValue={searchQuery}
        onSearchChange={setSearchQuery}
      />

      <div className="page-content">
        {/* 4 Live Metric Cards */}
        <div className="g4">
          <div className="stat-card">
            <div className="stat-label">Active Linked Patients</div>
            <div className="stat-val">{stats.totalPatients}</div>
            <div className="stat-sub">24h QR Consented</div>
          </div>

          <div className="stat-card" style={{ borderLeft: '4px solid var(--e500)' }}>
            <div className="stat-label" style={{ color: 'var(--e500)' }}>
              Abnormal Flags
            </div>
            <div className="stat-val" style={{ color: 'var(--e500)' }}>
              {stats.pendingReviews}
            </div>
            <div className="stat-sub neg">Patients needing review</div>
          </div>

          <div className="stat-card">
            <div className="stat-label">Verified Reports</div>
            <div className="stat-val">{stats.totalReports}</div>
            <div className="stat-sub">Across active patients</div>
          </div>

          <div className="stat-card" style={{ borderLeft: '4px solid var(--t600)' }}>
            <div className="stat-label" style={{ color: 'var(--t700)' }}>
              Clinic Pairing Code
            </div>
            <div className="stat-val" style={{ fontFamily: 'var(--m)', fontSize: '22px', color: 'var(--t800)' }}>
              {formattedCode}
            </div>
            <div className="stat-sub">Auto-rotates in {formatCountdown(qrSecondsLeft)}</div>
          </div>
        </div>

        {/* 2-Column Main Section: Linked Patients Queue + Live Clinic QR Pairing Card */}
        <div className="g2">
          {/* Active Consented Patients Queue */}
          <div className="card">
            <div className="fb mb3">
              <div>
                <div className="sec-title" style={{ marginBottom: '2px' }}>
                  Active Linked Patients (24h Window)
                </div>
                <div style={{ fontSize: '11.5px', color: 'var(--n500)' }}>
                  Only patients who scanned your QR code appear here · Auto-syncing live
                </div>
              </div>
              <button className="btn bs btn-sm" onClick={loadLinkedPatients}>
                Refresh
              </button>
            </div>

            {loadingPatients ? (
              <div style={{ padding: '28px', textAlign: 'center', color: 'var(--n500)', fontSize: '13px' }}>
                Loading active consented patients…
              </div>
            ) : filteredPatients.length === 0 ? (
              <div
                style={{
                  padding: '32px 20px',
                  textAlign: 'center',
                  background: 'var(--n50)',
                  borderRadius: '10px',
                  border: '1px dashed var(--n300)',
                }}
              >
                <div style={{ fontSize: '15px', fontWeight: '600', color: 'var(--n800)', marginBottom: '6px' }}>
                  No Active Linked Patients Yet
                </div>
                <div style={{ fontSize: '12.5px', color: 'var(--n500)', lineHeight: '1.6', maxWidth: '340px', margin: '0 auto 14px' }}>
                  Ask your patient to open the <strong>HealthSync Mobile App</strong>, tap <strong>Share / Link Doctor</strong>, and scan your QR code on the right.
                </div>
                <button className="btn bp btn-sm" onClick={() => setShowQrModal(true)}>
                  Open Fullscreen Clinic QR →
                </button>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {filteredPatients.map((pat) => {
                  const isCrit = pat.severity === 'critical';
                  const isWarn = pat.severity === 'warning';
                  const accent = isCrit ? 'var(--e500)' : isWarn ? 'var(--w500)' : 'var(--s500)';
                  return (
                    <div
                      key={pat.id}
                      className="pat-row"
                      style={{
                        borderLeft: `4px solid ${accent}`,
                        paddingLeft: '12px',
                        borderRadius: '6px',
                        background: isCrit ? '#fffaf9' : '#fafdfd',
                      }}
                    >
                      <div
                        className="pat-av"
                        style={{
                          background: isCrit ? 'var(--e100)' : 'var(--t100)',
                          color: isCrit ? 'var(--e700)' : 'var(--t800)',
                        }}
                      >
                        {pat.initials}
                      </div>

                      <div style={{ flex: 1 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                          <span className="pat-name">
                            {pat.name}, {pat.age}
                            {pat.gender}
                          </span>
                          <span
                            className="tag"
                            style={{
                              background: 'var(--t100)',
                              color: 'var(--t800)',
                              fontFamily: 'var(--m)',
                              fontSize: '10.5px',
                            }}
                          >
                            ⏱ {formatCountdown(pat.remaining_seconds)}
                          </span>
                        </div>
                        <div className="pat-meta">
                          {pat.conditions} · {pat.report_count} report{pat.report_count === 1 ? '' : 's'} · {pat.date}
                        </div>
                        <div className="pat-conds">
                          {(pat.tags || []).map((t, idx) => (
                            <span
                              key={idx}
                              className="tag"
                              style={{
                                background:
                                  t.type === 'critical'
                                    ? 'var(--e100)'
                                    : t.type === 'warning'
                                    ? 'var(--w100)'
                                    : 'var(--s100)',
                                color:
                                  t.type === 'critical'
                                    ? 'var(--e700)'
                                    : t.type === 'warning'
                                    ? 'var(--w700)'
                                    : 'var(--s700)',
                              }}
                            >
                              {t.label}
                            </span>
                          ))}
                        </div>
                      </div>

                      <button
                        className="btn btn-sm bp"
                        onClick={() => navigate(`/summary/${pat.id}`)}
                      >
                        View Summary
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Live Clinic QR Pairing Card (WhatsApp Web-style) */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div className="card" style={{ textAlign: 'center', border: '1px solid var(--t200)', background: 'linear-gradient(180deg, #ffffff 0%, #f4fafb 100%)' }}>
              <div className="fb mb2">
                <div className="sec-title" style={{ marginBottom: 0 }}>
                  Patient Scan QR (WhatsApp-Style)
                </div>
                <span className="badge" style={{ background: 'var(--t100)', color: 'var(--t800)', fontFamily: 'var(--m)' }}>
                  ↻ {formatCountdown(qrSecondsLeft)}
                </span>
              </div>

              <div style={{ fontSize: '12px', color: 'var(--n600)', marginBottom: '16px', textAlign: 'left', lineHeight: '1.5' }}>
                Patient scans this QR code using the <strong>HealthSync Mobile App</strong> to sync their lab history with you for <strong>24 hours</strong> (revocable anytime by patient).
              </div>

              <div
                style={{
                  display: 'inline-flex',
                  padding: '16px',
                  background: '#fff',
                  borderRadius: '14px',
                  border: '2px solid var(--t200)',
                  boxShadow: '0 4px 14px rgba(13,59,68,0.06)',
                  marginBottom: '14px',
                }}
              >
                {loadingQr || !qrData?.qr_payload ? (
                  <div style={{ width: 176, height: 176, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--n500)', fontSize: '12px' }}>
                    Generating QR…
                  </div>
                ) : (
                  <QRCodeSVG
                    value={qrData.qr_payload}
                    size={176}
                    bgColor="#ffffff"
                    fgColor="#0d3b44"
                    level="M"
                  />
                )}
              </div>

              <div style={{ fontSize: '11px', color: 'var(--n500)', textTransform: 'uppercase', letterSpacing: '.06em' }}>
                Or Patient Enters 6-Digit Code
              </div>
              <div
                style={{
                  fontFamily: 'var(--m)',
                  fontSize: '26px',
                  fontWeight: '700',
                  color: 'var(--t900)',
                  letterSpacing: '4px',
                  margin: '4px 0 12px',
                }}
              >
                {formattedCode}
              </div>

              <div style={{ display: 'flex', gap: '8px', justifyContent: 'center', flexWrap: 'wrap' }}>
                <button className="btn bs btn-sm" onClick={refreshPairingQr} disabled={loadingQr}>
                  Rotate QR Now
                </button>
                <button className="btn bp btn-sm" onClick={() => setShowQrModal(true)}>
                  Fullscreen QR
                </button>
              </div>
            </div>

            {/* Live Recent Activity */}
            <div className="card">
              <div className="sec-title">Live Consent & Report Feed</div>
              {recentActivity.length === 0 ? (
                <div style={{ fontSize: '12.5px', color: 'var(--n500)' }}>
                  Waiting for patient QR scans. Newly linked patients and their latest reports will appear here automatically.
                </div>
              ) : (
                recentActivity.map((act, idx) => (
                  <div key={idx} className="act-item">
                    <div
                      className="act-icon"
                      style={{
                        background: act.type === 'alert' ? 'var(--e100)' : 'var(--t100)',
                        color: act.type === 'alert' ? 'var(--e700)' : 'var(--t700)',
                      }}
                    >
                      {act.type === 'alert' ? '!' : act.type === 'link' ? '+' : '↑'}
                    </div>
                    <div style={{ flex: 1 }}>
                      <div style={{ fontSize: '13px', color: 'var(--n900)' }}>
                        <strong>{act.patient_name}</strong> {act.action}
                      </div>
                      <div style={{ fontSize: '11px', color: 'var(--n500)', marginTop: '2px' }}>
                        {act.time}
                      </div>
                    </div>
                    <button
                      className="btn btn-sm bs"
                      onClick={() => navigate(`/summary/${act.patient_id}`)}
                    >
                      Open
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Fullscreen QR Modal for Easy Scanning Across Clinic Desk */}
      {showQrModal && (
        <div
          onClick={() => setShowQrModal(false)}
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(13, 59, 68, 0.72)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
          }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{
              background: '#fff',
              padding: '24px 20px',
              borderRadius: '18px',
              maxWidth: '420px',
              width: '92%',
              maxHeight: '92vh',
              overflowY: 'auto',
              textAlign: 'center',
              boxShadow: '0 20px 50px rgba(0,0,0,0.25)',
            }}
          >
            <div style={{ fontSize: '18px', fontWeight: '700', color: 'var(--t900)', marginBottom: '4px' }}>
              {doctor.full_name || 'Physician'} · Clinic QR
            </div>
            <div style={{ fontSize: '12.5px', color: 'var(--n500)', marginBottom: '18px' }}>
              {doctor.specialization || 'Specialist'} · {doctor.clinic_name || 'HealthSync Clinic'}
            </div>

            <div style={{ display: 'inline-flex', padding: '16px', background: '#fff', borderRadius: '16px', border: '2px solid var(--t200)', marginBottom: '16px', maxWidth: '100%' }}>
              {qrData?.qr_payload && (
                <QRCodeSVG
                  value={qrData.qr_payload}
                  size={210}
                  style={{ width: '100%', height: 'auto', maxWidth: '210px' }}
                  bgColor="#ffffff"
                  fgColor="#0d3b44"
                  level="M"
                />
              )}
            </div>

            <div style={{ fontSize: '11.5px', color: 'var(--n500)', textTransform: 'uppercase', letterSpacing: '.06em' }}>
              6-Digit Pairing Code (Valid {formatCountdown(qrSecondsLeft)})
            </div>
            <div style={{ fontFamily: 'var(--m)', fontSize: '30px', fontWeight: '700', color: 'var(--t900)', letterSpacing: '5px', margin: '6px 0 18px' }}>
              {formattedCode}
            </div>

            <div style={{ display: 'flex', gap: '10px' }}>
              <button className="btn bs" style={{ flex: 1 }} onClick={refreshPairingQr}>
                Refresh Code
              </button>
              <button className="btn bp" style={{ flex: 1 }} onClick={() => setShowQrModal(false)}>
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
