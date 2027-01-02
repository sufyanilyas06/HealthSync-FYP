import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { SuperAdminApi } from '../api/client';

const REJECTION_PRESETS = [
  'PMDC license number could not be verified in official registry.',
  'Submitted email or clinic affiliation details appear incomplete or inaccurate.',
  'Duplicate or mismatched physician identity credentials.',
];

export default function SuperAdminPortal() {
  const navigate = useNavigate();

  const [isAuthed, setIsAuthed] = useState(() => SuperAdminApi.isAuthenticated());
  const [maskedEmail, setMaskedEmail] = useState('ms***66@gmail.com');
  const [adminEmail, setAdminEmail] = useState(() => SuperAdminApi.getStoredEmail());

  // OTP Login state
  const [otpStep, setOtpStep] = useState('request'); // 'request' | 'verify'
  const [otpCode, setOtpCode] = useState('');
  const [cooldown, setCooldown] = useState(0);
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState('');
  const [authInfo, setAuthInfo] = useState('');

  // Dashboard state
  const [doctors, setDoctors] = useState([]);
  const [counts, setCounts] = useState({ pending: 0, approved: 0, rejected: 0, total: 0 });
  const [activeTab, setActiveTab] = useState('pending');
  const [searchTerm, setSearchTerm] = useState('');
  const [loadingList, setLoadingList] = useState(false);
  const [actionBusyId, setActionBusyId] = useState(null);
  const [toast, setToast] = useState(null);

  // Reject Modal state
  const [rejectTarget, setRejectTarget] = useState(null);
  const [rejectReason, setRejectReason] = useState('');

  useEffect(() => {
    SuperAdminApi.getConfig()
      .then((cfg) => {
        if (cfg?.masked_email) setMaskedEmail(cfg.masked_email);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setInterval(() => {
      setCooldown((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(t);
  }, [cooldown]);

  const showToast = (message, tone = 'success') => {
    setToast({ message, tone });
    setTimeout(() => {
      setToast((curr) => (curr?.message === message ? null : curr));
    }, 4500);
  };

  const loadDoctors = async () => {
    setLoadingList(true);
    try {
      const data = await SuperAdminApi.getDoctors('all');
      setDoctors(data?.doctors || []);
      setCounts(data?.counts || { pending: 0, approved: 0, rejected: 0, total: 0 });
      if (data?.admin_email) setAdminEmail(data.admin_email);
    } catch (err) {
      if (err.response?.status === 401 || err.response?.status === 403) {
        SuperAdminApi.clearSession();
        setIsAuthed(false);
        setOtpStep('request');
        setAuthError('Your Super Admin session expired. Please verify with a fresh email OTP.');
      } else {
        showToast('Failed to load physician verification queue.', 'error');
      }
    } finally {
      setLoadingList(false);
    }
  };

  useEffect(() => {
    if (isAuthed) {
      loadDoctors();
    }
  }, [isAuthed]);

  const handleSendOtp = async () => {
    setAuthLoading(true);
    setAuthError('');
    setAuthInfo('');
    try {
      const res = await SuperAdminApi.sendOtp();
      if (res?.masked_email) setMaskedEmail(res.masked_email);
      setOtpStep('verify');
      setCooldown(30);
      setOtpCode('');
      setAuthInfo(res?.message || `A 6-digit security code has been sent to ${maskedEmail}.`);
    } catch (err) {
      const detail = err.response?.data?.detail;
      setAuthError(typeof detail === 'string' ? detail : 'Unable to send OTP email right now.');
    } finally {
      setAuthLoading(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    if (otpCode.trim().length < 6) {
      setAuthError('Please enter the full 6-digit code from your email.');
      return;
    }
    setAuthLoading(true);
    setAuthError('');
    try {
      const res = await SuperAdminApi.verifyOtp(otpCode);
      setAdminEmail(res?.email || '');
      setIsAuthed(true);
      setOtpCode('');
    } catch (err) {
      const detail = err.response?.data?.detail;
      setAuthError(typeof detail === 'string' ? detail : 'Invalid or expired verification code.');
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = () => {
    SuperAdminApi.clearSession();
    setIsAuthed(false);
    setOtpStep('request');
    setOtpCode('');
    setAuthInfo('');
    setAuthError('');
  };

  const handleApprove = async (doc) => {
    setActionBusyId(doc.doctor_id);
    try {
      const res = await SuperAdminApi.approveDoctor(doc.doctor_id);
      const mailNote = res?.email_sent
        ? 'Approval email sent to physician.'
        : 'Approved (email notification pending server mail config).';
      showToast(`${doc.full_name} approved! ${mailNote}`, 'success');
      await loadDoctors();
    } catch (err) {
      const detail = err.response?.data?.detail;
      showToast(typeof detail === 'string' ? detail : 'Could not approve physician.', 'error');
    } finally {
      setActionBusyId(null);
    }
  };

  const handleConfirmReject = async () => {
    if (!rejectTarget) return;
    const doc = rejectTarget;
    setActionBusyId(doc.doctor_id);
    try {
      const res = await SuperAdminApi.rejectDoctor(doc.doctor_id, rejectReason);
      const mailNote = res?.email_sent
        ? 'Rejection notice emailed to physician.'
        : 'Rejected (email delivery skipped).';
      showToast(`${doc.full_name} rejected. ${mailNote}`, 'warning');
      setRejectTarget(null);
      setRejectReason('');
      await loadDoctors();
    } catch (err) {
      const detail = err.response?.data?.detail;
      showToast(typeof detail === 'string' ? detail : 'Could not reject physician.', 'error');
    } finally {
      setActionBusyId(null);
    }
  };

  const filteredDoctors = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return doctors.filter((doc) => {
      const st = (doc.verification_status || 'approved').toLowerCase();
      if (activeTab !== 'all' && st !== activeTab) return false;
      if (!q) return true;
      return (
        (doc.full_name || '').toLowerCase().includes(q) ||
        (doc.email_address || '').toLowerCase().includes(q) ||
        (doc.pmdc_number || '').toLowerCase().includes(q) ||
        (doc.specialization || '').toLowerCase().includes(q) ||
        (doc.clinic_name || '').toLowerCase().includes(q)
      );
    });
  }, [doctors, activeTab, searchTerm]);

  const formatDate = (iso) => {
    if (!iso) return '—';
    try {
      return new Date(iso).toLocaleString('en-PK', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return iso;
    }
  };

  // ── UNAUTHENTICATED: STRICT LOCKED EMAIL-OTP GATE ──
  if (!isAuthed) {
    return (
      <div
        style={{
          minHeight: '100vh',
          background: 'linear-gradient(155deg, #09232c 0%, #0f3a44 55%, #124c54 100%)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          padding: '24px 16px',
        }}
      >
        <div
          style={{
            width: '100%',
            maxWidth: '440px',
            background: '#ffffff',
            borderRadius: '20px',
            padding: '32px 28px',
            boxShadow: '0 24px 60px rgba(0,0,0,0.32)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '20px' }}>
            <div
              style={{
                width: '48px',
                height: '48px',
                borderRadius: '12px',
                background: '#f3f9fa',
                border: '1px solid #d9eaec',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                padding: '6px',
                flexShrink: 0,
              }}
            >
              <img
                src="/healthsync-mark.png"
                alt="HealthSync"
                style={{ width: '100%', height: '100%', objectFit: 'contain' }}
              />
            </div>
            <div>
              <div
                style={{
                  display: 'inline-block',
                  fontSize: '10.5px',
                  fontWeight: '700',
                  textTransform: 'uppercase',
                  letterSpacing: '0.8px',
                  color: '#0f766e',
                  background: '#e6f7f5',
                  padding: '3px 8px',
                  borderRadius: '999px',
                  marginBottom: '4px',
                }}
              >
                Restricted Access
              </div>
              <h1 style={{ margin: 0, fontSize: '20px', fontWeight: '700', color: '#0f2730' }}>
                Super Admin Console
              </h1>
            </div>
          </div>

          <p style={{ fontSize: '13.5px', color: '#51666e', lineHeight: 1.55, margin: '0 0 18px 0' }}>
            Physician PMDC verification is locked exclusively to the authorized HealthSync Super Admin email via one-time email verification.
          </p>

          <div
            style={{
              background: '#f4f9fa',
              border: '1px solid #d8e7ea',
              borderRadius: '12px',
              padding: '12px 14px',
              marginBottom: '18px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '10px',
            }}
          >
            <div>
              <div style={{ fontSize: '11px', fontWeight: '600', color: '#6b8087', textTransform: 'uppercase' }}>
                Authorized Super Admin
              </div>
              <div style={{ fontSize: '14px', fontWeight: '700', color: '#0f2730', fontFamily: 'DM Mono, monospace', marginTop: '2px' }}>
                {maskedEmail}
              </div>
            </div>
            <span
              style={{
                fontSize: '11px',
                fontWeight: '700',
                color: '#0f766e',
                background: '#dcf5f1',
                padding: '4px 9px',
                borderRadius: '8px',
                whiteSpace: 'nowrap',
              }}
            >
              OTP Locked
            </span>
          </div>

          {authError && (
            <div
              style={{
                background: '#fef2f2',
                border: '1px solid #fecaca',
                color: '#b91c1c',
                borderRadius: '10px',
                padding: '10px 12px',
                fontSize: '12.5px',
                marginBottom: '14px',
                lineHeight: 1.45,
              }}
            >
              {authError}
            </div>
          )}

          {authInfo && (
            <div
              style={{
                background: '#ecfdf5',
                border: '1px solid #a7f3d0',
                color: '#065f46',
                borderRadius: '10px',
                padding: '10px 12px',
                fontSize: '12.5px',
                marginBottom: '14px',
                lineHeight: 1.45,
              }}
            >
              {authInfo}
            </div>
          )}

          {otpStep === 'request' ? (
            <button
              type="button"
              disabled={authLoading}
              onClick={handleSendOtp}
              className="btn bp"
              style={{ width: '100%', height: '44px', fontSize: '14px', fontWeight: '700', justifyContent: 'center' }}
            >
              {authLoading ? 'Dispatching Security Code…' : 'Send 6-Digit OTP to Super Admin Email →'}
            </button>
          ) : (
            <form onSubmit={handleVerifyOtp} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              <div>
                <label className="fl">Enter 6-Digit Security Code</label>
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  autoFocus
                  className="fi"
                  placeholder="• • • • • •"
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
                  style={{
                    textAlign: 'center',
                    fontSize: '24px',
                    fontWeight: '700',
                    letterSpacing: '10px',
                    fontFamily: 'DM Mono, monospace',
                    height: '52px',
                  }}
                />
              </div>

              <button
                type="submit"
                disabled={authLoading || otpCode.length < 6}
                className="btn bp"
                style={{ width: '100%', height: '44px', fontSize: '14px', fontWeight: '700', justifyContent: 'center' }}
              >
                {authLoading ? 'Verifying Code…' : 'Verify & Open Console'}
              </button>

              <button
                type="button"
                disabled={authLoading || cooldown > 0}
                onClick={handleSendOtp}
                className="btn bg"
                style={{ width: '100%', justifyContent: 'center', fontSize: '12.5px' }}
              >
                {cooldown > 0 ? `Resend code in ${cooldown}s` : 'Resend 6-Digit Security Code'}
              </button>
            </form>
          )}

          <div style={{ marginTop: '20px', paddingTop: '16px', borderTop: '1px solid #edf2f4', textAlign: 'center' }}>
            <button
              type="button"
              onClick={() => navigate('/login')}
              style={{
                background: 'none',
                border: 'none',
                color: '#4f6a72',
                fontSize: '13px',
                fontWeight: '600',
                cursor: 'pointer',
              }}
            >
              ← Return to Doctor Portal Login
            </button>
          </div>
        </div>
      </div>
    );
  }

  // ── AUTHENTICATED: SUPER ADMIN PHYSICIAN VERIFICATION DASHBOARD ──
  const statusStyles = {
    pending: { bg: '#fff7e6', color: '#b45309', border: '#fde68a', label: 'Pending Review' },
    approved: { bg: '#ecfdf5', color: '#047857', border: '#a7f3d0', label: 'Approved' },
    rejected: { bg: '#fef2f2', color: '#b91c1c', border: '#fecaca', label: 'Rejected' },
  };

  return (
    <div style={{ minHeight: '100vh', background: '#f5f8f9' }}>
      {/* Top Bar */}
      <header
        style={{
          background: '#0d343e',
          color: '#ffffff',
          padding: '14px 24px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '12px',
          boxShadow: '0 2px 12px rgba(0,0,0,0.12)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div
            style={{
              width: '38px',
              height: '38px',
              borderRadius: '10px',
              background: '#ffffff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '4px',
            }}
          >
            <img src="/healthsync-mark.png" alt="HealthSync" style={{ width: '100%', height: '100%', objectFit: 'contain' }} />
          </div>
          <div>
            <div style={{ fontSize: '16px', fontWeight: '700', letterSpacing: '-0.2px' }}>
              HealthSync · Super Admin Verification Console
            </div>
            <div style={{ fontSize: '12px', color: 'rgba(255,255,255,0.68)' }}>
              Signed in as {adminEmail || maskedEmail}
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <button
            type="button"
            onClick={loadDoctors}
            disabled={loadingList}
            style={{
              background: 'rgba(255,255,255,0.12)',
              color: '#fff',
              border: '1px solid rgba(255,255,255,0.2)',
              borderRadius: '8px',
              padding: '8px 14px',
              fontSize: '12.5px',
              fontWeight: '600',
              cursor: 'pointer',
            }}
          >
            {loadingList ? 'Refreshing…' : '↻ Refresh Queue'}
          </button>
          <button
            type="button"
            onClick={handleLogout}
            style={{
              background: 'rgba(220, 68, 68, 0.2)',
              color: '#ffc2c2',
              border: '1px solid rgba(220, 68, 68, 0.4)',
              borderRadius: '8px',
              padding: '8px 14px',
              fontSize: '12.5px',
              fontWeight: '600',
              cursor: 'pointer',
            }}
          >
            Sign Out
          </button>
        </div>
      </header>

      <main style={{ maxWidth: '1160px', margin: '0 auto', padding: '24px 18px 48px' }}>
        {toast && (
          <div
            style={{
              marginBottom: '18px',
              padding: '12px 16px',
              borderRadius: '12px',
              fontSize: '13.5px',
              fontWeight: '600',
              background:
                toast.tone === 'error'
                  ? '#fef2f2'
                  : toast.tone === 'warning'
                  ? '#fffbeb'
                  : '#ecfdf5',
              color:
                toast.tone === 'error'
                  ? '#b91c1c'
                  : toast.tone === 'warning'
                  ? '#92400e'
                  : '#065f46',
              border: `1px solid ${
                toast.tone === 'error'
                  ? '#fecaca'
                  : toast.tone === 'warning'
                  ? '#fde68a'
                  : '#a7f3d0'
              }`,
            }}
          >
            {toast.message}
          </div>
        )}

        {/* KPI Cards */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))',
            gap: '14px',
            marginBottom: '22px',
          }}
        >
          {[
            { key: 'pending', label: 'Pending Review', val: counts.pending, accent: '#d97706', bg: '#fffbeb' },
            { key: 'approved', label: 'Approved Doctors', val: counts.approved, accent: '#059669', bg: '#ecfdf5' },
            { key: 'rejected', label: 'Rejected', val: counts.rejected, accent: '#dc2626', bg: '#fef2f2' },
            { key: 'all', label: 'Total Physicians', val: counts.total, accent: '#0f766e', bg: '#f0fdfa' },
          ].map((kpi) => (
            <button
              key={kpi.key}
              type="button"
              onClick={() => setActiveTab(kpi.key)}
              style={{
                textAlign: 'left',
                background: '#ffffff',
                borderRadius: '14px',
                padding: '16px 18px',
                border: activeTab === kpi.key ? `2px solid ${kpi.accent}` : '1px solid #e1eaec',
                cursor: 'pointer',
                boxShadow: '0 2px 8px rgba(15, 39, 48, 0.04)',
              }}
            >
              <div style={{ fontSize: '12px', fontWeight: '600', color: '#61757c', marginBottom: '6px' }}>
                {kpi.label}
              </div>
              <div style={{ fontSize: '28px', fontWeight: '800', color: kpi.accent, lineHeight: 1.1 }}>
                {kpi.val}
              </div>
            </button>
          ))}
        </div>

        {/* Filter Bar */}
        <div
          style={{
            background: '#ffffff',
            borderRadius: '14px',
            border: '1px solid #e1eaec',
            padding: '14px 16px',
            marginBottom: '18px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '12px',
          }}
        >
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            {[
              { id: 'pending', label: `Pending (${counts.pending})` },
              { id: 'approved', label: `Approved (${counts.approved})` },
              { id: 'rejected', label: `Rejected (${counts.rejected})` },
              { id: 'all', label: `All (${counts.total})` },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                style={{
                  padding: '8px 14px',
                  borderRadius: '9px',
                  border: '1px solid ' + (activeTab === tab.id ? '#0f766e' : '#d8e4e7'),
                  background: activeTab === tab.id ? '#0f766e' : '#f8fbfb',
                  color: activeTab === tab.id ? '#ffffff' : '#3d545b',
                  fontSize: '12.5px',
                  fontWeight: '600',
                  cursor: 'pointer',
                }}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <input
            type="text"
            className="fi"
            placeholder="Search by doctor name, PMDC #, email, specialty…"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            style={{ width: '100%', maxWidth: '320px', height: '38px', fontSize: '13px' }}
          />
        </div>

        {/* Physician Applications List */}
        {loadingList && doctors.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '56px 20px', color: '#5c7279', fontSize: '14px' }}>
            Loading physician verification requests…
          </div>
        ) : filteredDoctors.length === 0 ? (
          <div
            style={{
              background: '#ffffff',
              borderRadius: '16px',
              border: '1px solid #e1eaec',
              padding: '48px 24px',
              textAlign: 'center',
            }}
          >
            <div style={{ fontSize: '32px', marginBottom: '10px' }}>🩺</div>
            <div style={{ fontSize: '16px', fontWeight: '700', color: '#132d35', marginBottom: '4px' }}>
              No physicians in this queue
            </div>
            <div style={{ fontSize: '13px', color: '#647980' }}>
              {activeTab === 'pending'
                ? 'All pending doctor registration requests have been reviewed.'
                : 'No physician profiles matched your current filter.'}
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
            {filteredDoctors.map((doc) => {
              const stKey = (doc.verification_status || 'approved').toLowerCase();
              const badge = statusStyles[stKey] || statusStyles.approved;
              const isBusy = actionBusyId === doc.doctor_id;

              return (
                <div
                  key={doc.doctor_id}
                  style={{
                    background: '#ffffff',
                    borderRadius: '16px',
                    border: '1px solid #dfeaec',
                    padding: '20px',
                    boxShadow: '0 2px 10px rgba(15, 39, 48, 0.04)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '14px',
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'flex-start',
                      justifyContent: 'space-between',
                      flexWrap: 'wrap',
                      gap: '12px',
                    }}
                  >
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                        <h3 style={{ margin: 0, fontSize: '17px', fontWeight: '700', color: '#0f2730' }}>
                          {doc.full_name}
                        </h3>
                        <span
                          style={{
                            fontSize: '11.5px',
                            fontWeight: '700',
                            padding: '4px 10px',
                            borderRadius: '999px',
                            background: badge.bg,
                            color: badge.color,
                            border: `1px solid ${badge.border}`,
                          }}
                        >
                          {badge.label}
                        </span>
                      </div>
                      <div style={{ fontSize: '13px', color: '#556c73', marginTop: '4px' }}>
                        {doc.specialization} · {doc.clinic_name || 'Clinic not specified'}
                      </div>
                    </div>

                    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                      {stKey !== 'approved' && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleApprove(doc)}
                          style={{
                            background: '#059669',
                            color: '#ffffff',
                            border: 'none',
                            borderRadius: '9px',
                            padding: '9px 16px',
                            fontSize: '13px',
                            fontWeight: '700',
                            cursor: isBusy ? 'wait' : 'pointer',
                          }}
                        >
                          {isBusy ? 'Processing…' : '✓ Accept & Approve'}
                        </button>
                      )}
                      {stKey !== 'rejected' && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => {
                            setRejectTarget(doc);
                            setRejectReason(doc.rejection_reason || '');
                          }}
                          style={{
                            background: '#fff5f5',
                            color: '#c53030',
                            border: '1px solid #feb2b2',
                            borderRadius: '9px',
                            padding: '9px 16px',
                            fontSize: '13px',
                            fontWeight: '700',
                            cursor: isBusy ? 'wait' : 'pointer',
                          }}
                        >
                          ✕ {stKey === 'approved' ? 'Revoke / Reject' : 'Reject'}
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Credentials Grid */}
                  <div
                    style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
                      gap: '10px',
                      background: '#f7fbfb',
                      border: '1px solid #e6f0f2',
                      borderRadius: '11px',
                      padding: '12px 14px',
                      fontSize: '13px',
                    }}
                  >
                    <div>
                      <div style={{ fontSize: '11px', color: '#6b8087', fontWeight: '600', textTransform: 'uppercase' }}>
                        PMDC License Number
                      </div>
                      <div style={{ fontFamily: 'DM Mono, monospace', fontWeight: '700', color: '#0f2730', marginTop: '2px' }}>
                        {doc.pmdc_number}
                      </div>
                    </div>
                    <div>
                      <div style={{ fontSize: '11px', color: '#6b8087', fontWeight: '600', textTransform: 'uppercase' }}>
                        Email Address
                      </div>
                      <div style={{ color: '#1b3840', fontWeight: '500', marginTop: '2px', wordBreak: 'break-all' }}>
                        {doc.email_address || '—'}
                      </div>
                    </div>
                    <div>
                      <div style={{ fontSize: '11px', color: '#6b8087', fontWeight: '600', textTransform: 'uppercase' }}>
                        Submitted On
                      </div>
                      <div style={{ color: '#1b3840', marginTop: '2px' }}>
                        {formatDate(doc.created_at)}
                      </div>
                    </div>
                    <div>
                      <div style={{ fontSize: '11px', color: '#6b8087', fontWeight: '600', textTransform: 'uppercase' }}>
                        Reviewed At
                      </div>
                      <div style={{ color: '#1b3840', marginTop: '2px' }}>
                        {doc.verified_at ? formatDate(doc.verified_at) : 'Awaiting Review'}
                      </div>
                    </div>
                  </div>

                  {stKey === 'rejected' && doc.rejection_reason && (
                    <div
                      style={{
                        background: '#fff5f5',
                        borderLeft: '3px solid #dc2626',
                        borderRadius: '8px',
                        padding: '10px 12px',
                        fontSize: '12.5px',
                        color: '#7f1d1d',
                      }}
                    >
                      <strong>Rejection Reason:</strong> {doc.rejection_reason}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </main>

      {/* Rejection Reason Modal */}
      {rejectTarget && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(9, 25, 32, 0.62)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '16px',
            zIndex: 1000,
          }}
        >
          <div
            style={{
              width: '100%',
              maxWidth: '470px',
              background: '#ffffff',
              borderRadius: '18px',
              padding: '24px',
              boxShadow: '0 24px 60px rgba(0,0,0,0.28)',
            }}
          >
            <h3 style={{ margin: '0 0 6px 0', fontSize: '18px', fontWeight: '700', color: '#122932' }}>
              Reject Physician Registration
            </h3>
            <p style={{ margin: '0 0 14px 0', fontSize: '13px', color: '#586d75', lineHeight: 1.5 }}>
              Rejecting <strong>{rejectTarget.full_name}</strong> ({rejectTarget.pmdc_number}) will block portal access and send an email notification to <strong>{rejectTarget.email_address}</strong>.
            </p>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', marginBottom: '12px' }}>
              {REJECTION_PRESETS.map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setRejectReason(preset)}
                  style={{
                    fontSize: '11.5px',
                    padding: '5px 9px',
                    borderRadius: '8px',
                    border: '1px solid #dce6e8',
                    background: '#f6fafb',
                    color: '#2e4850',
                    cursor: 'pointer',
                    textAlign: 'left',
                  }}
                >
                  + {preset}
                </button>
              ))}
            </div>

            <label className="fl">Reason / Note for Physician (included in email)</label>
            <textarea
              rows={3}
              className="fi"
              placeholder="Explain why the registration could not be approved…"
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              style={{ width: '100%', padding: '10px 12px', resize: 'vertical', marginBottom: '18px' }}
            />

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
              <button
                type="button"
                className="btn bg"
                onClick={() => {
                  setRejectTarget(null);
                  setRejectReason('');
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={actionBusyId === rejectTarget.doctor_id}
                onClick={handleConfirmReject}
                style={{
                  background: '#dc2626',
                  color: '#ffffff',
                  border: 'none',
                  borderRadius: '9px',
                  padding: '10px 18px',
                  fontSize: '13px',
                  fontWeight: '700',
                  cursor: 'pointer',
                }}
              >
                {actionBusyId === rejectTarget.doctor_id ? 'Rejecting…' : 'Confirm Rejection & Email'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
