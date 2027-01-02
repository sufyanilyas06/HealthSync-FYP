import React, { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DoctorApi } from '../api/client';

export default function DoctorLogin() {
  const navigate = useNavigate();
  const [mode, setMode] = useState('login'); // 'login' | 'register'

  // Login state
  const [emailOrPmdc, setEmailOrPmdc] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  // Register state
  const [fullName, setFullName] = useState('');
  const [regEmail, setRegEmail] = useState('');
  const [regPassword, setRegPassword] = useState('');
  const [pmdcNumber, setPmdcNumber] = useState('');
  const [specialization, setSpecialization] = useState('Endocrinology');
  const [clinicName, setClinicName] = useState('');

  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [errorKind, setErrorKind] = useState('error'); // 'error' | 'pending'
  const [pendingPopup, setPendingPopup] = useState(null);

  // Hidden Super Admin entry: 5 quick clicks on HealthSync logo opens /super-admin
  const logoClickCountRef = useRef(0);
  const logoClickTimerRef = useRef(null);

  const handleHiddenLogoTap = () => {
    logoClickCountRef.current += 1;
    if (logoClickTimerRef.current) {
      clearTimeout(logoClickTimerRef.current);
    }
    if (logoClickCountRef.current >= 5) {
      logoClickCountRef.current = 0;
      navigate('/super-admin');
      return;
    }
    logoClickTimerRef.current = setTimeout(() => {
      logoClickCountRef.current = 0;
    }, 3500);
  };

  const specialties = [
    'Endocrinology',
    'Cardiology',
    'Nephrology',
    'Internal Medicine',
    'Hematology',
    'Gastroenterology',
    'Pulmonology',
    'General Physician',
  ];

  const handleLogin = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    setErrorMessage('');
    setErrorKind('error');

    try {
      await DoctorApi.login(emailOrPmdc, password);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (detail && typeof detail === 'object') {
        if (detail.error === 'DoctorPendingVerification') {
          setErrorKind('pending');
        }
        setErrorMessage(
          detail.message || 'Your account cannot sign in right now. Please contact support.'
        );
      } else {
        setErrorMessage(
          typeof detail === 'string'
            ? detail
            : 'Unable to sign in. Verify your email/PMDC ID and password, or register a new physician account.'
        );
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    if (regPassword.length < 6) {
      setErrorMessage('Password must be at least 6 characters long.');
      return;
    }

    setIsLoading(true);
    setErrorMessage('');
    setErrorKind('error');

    try {
      const res = await DoctorApi.register({
        full_name: fullName,
        email: regEmail,
        password: regPassword,
        pmdc_number: pmdcNumber,
        specialization,
        clinic_name: clinicName,
      });

      if (res?.requires_verification || res?.verification_status === 'pending') {
        setPendingPopup({
          full_name: fullName.trim(),
          email: regEmail.trim(),
          pmdc_number: pmdcNumber.trim(),
          specialization,
          clinic_name: clinicName.trim(),
          message:
            res?.message ||
            'Your physician registration has been submitted for PMDC credential review. You will receive an email confirmation once our verification team approves your account.',
        });
        setEmailOrPmdc(regEmail.trim());
        setPassword('');
        setFullName('');
        setRegEmail('');
        setRegPassword('');
        setPmdcNumber('');
        setClinicName('');
        return;
      }

      navigate('/dashboard', { replace: true });
    } catch (err) {
      const detail = err.response?.data?.detail;
      setErrorMessage(
        typeof detail === 'string'
          ? detail
          : detail?.message || 'Registration failed. Ensure your PMDC number and email are unique.'
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="login-layout">
      {/* Left Brand Showcase Banner (collapses neatly into top header on tablet/mobile) */}
      <div className="login-hero">
        <div
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '12px',
            marginBottom: '12px',
          }}
        >
          <div
            onClick={handleHiddenLogoTap}
            style={{
              width: '52px',
              height: '52px',
              borderRadius: '14px',
              background: '#ffffff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '6px',
              boxShadow: '0 6px 18px rgba(0,0,0,0.22)',
              flexShrink: 0,
              userSelect: 'none',
            }}
          >
            <img
              src="/healthsync-mark.png"
              alt="HealthSync Logo"
              style={{ width: '100%', height: '100%', objectFit: 'contain' }}
            />
          </div>
          <div>
            <div style={{ fontSize: '26px', fontWeight: '700', color: '#fff', lineHeight: 1.15 }}>
              HealthSync
            </div>
            <div style={{ fontSize: '13px', color: 'rgba(255,255,255,.6)' }}>
              Doctor Portal · Secure Consent-Driven Access
            </div>
          </div>
        </div>

        <div className="login-hero-features" style={{ display: 'flex', flexDirection: 'column', gap: '24px', marginTop: '32px' }}>
          <div style={{ display: 'flex', gap: '14px', alignItems: 'flex-start' }}>
            <div
              style={{
                width: '36px',
                height: '36px',
                borderRadius: '8px',
                background: 'rgba(255,255,255,.08)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
                fontSize: '16px',
              }}
            >
              📱
            </div>
            <div>
              <div style={{ fontSize: '14px', fontWeight: '600', color: 'rgba(255,255,255,.92)', marginBottom: '2px' }}>
                Instant QR Patient Linking
              </div>
              <div style={{ fontSize: '12px', color: 'rgba(255,255,255,.5)', lineHeight: 1.5 }}>
                Display your clinic QR code on screen. Patients scan it from their phone to sync records for 24 hours.
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', gap: '14px', alignItems: 'flex-start' }}>
            <div
              style={{
                width: '36px',
                height: '36px',
                borderRadius: '8px',
                background: 'rgba(255,255,255,.08)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
                fontSize: '16px',
              }}
            >
              📊
            </div>
            <div>
              <div style={{ fontSize: '14px', fontWeight: '600', color: 'rgba(255,255,255,.92)', marginBottom: '2px' }}>
                1-Page Longitudinal Summary
              </div>
              <div style={{ fontSize: '12px', color: 'rgba(255,255,255,.5)', lineHeight: 1.5 }}>
                Review verified biomarkers, abnormal risk flags, and longitudinal trends in under 5 seconds.
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', gap: '14px', alignItems: 'flex-start' }}>
            <div
              style={{
                width: '36px',
                height: '36px',
                borderRadius: '8px',
                background: 'rgba(255,255,255,.08)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
                fontSize: '16px',
              }}
            >
              🔒
            </div>
            <div>
              <div style={{ fontSize: '14px', fontWeight: '600', color: 'rgba(255,255,255,.92)', marginBottom: '2px' }}>
                Patient-Controlled 24h Privacy
              </div>
              <div style={{ fontSize: '12px', color: 'rgba(255,255,255,.5)', lineHeight: 1.5 }}>
                Patient access auto-expires after 24 hours and can be revoked anytime from the patient app.
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Right Auth Form */}
      <div className="login-form-pane">
        <div style={{ width: '100%', maxWidth: '420px' }}>
          {/* Mode Switch Tabs */}
          <div
            style={{
              display: 'flex',
              background: 'var(--n100)',
              borderRadius: '10px',
              padding: '4px',
              marginBottom: '24px',
            }}
          >
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setErrorMessage('');
              }}
              style={{
                flex: 1,
                padding: '9px 12px',
                borderRadius: '8px',
                border: 'none',
                cursor: 'pointer',
                fontWeight: '600',
                fontSize: '13px',
                background: mode === 'login' ? '#fff' : 'transparent',
                color: mode === 'login' ? 'var(--t800)' : 'var(--n600)',
                boxShadow: mode === 'login' ? '0 1px 3px rgba(0,0,0,0.08)' : 'none',
              }}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('register');
                setErrorMessage('');
              }}
              style={{
                flex: 1,
                padding: '9px 12px',
                borderRadius: '8px',
                border: 'none',
                cursor: 'pointer',
                fontWeight: '600',
                fontSize: '13px',
                background: mode === 'register' ? '#fff' : 'transparent',
                color: mode === 'register' ? 'var(--t800)' : 'var(--n600)',
                boxShadow: mode === 'register' ? '0 1px 3px rgba(0,0,0,0.08)' : 'none',
              }}
            >
              Register with PMDC
            </button>
          </div>

          <div style={{ fontSize: '22px', fontWeight: '700', color: 'var(--n900)', marginBottom: '4px' }}>
            {mode === 'login' ? 'Welcome back, Doctor' : 'Create Physician Account'}
          </div>
          <div style={{ fontSize: '13px', color: 'var(--n500)', marginBottom: '22px' }}>
            {mode === 'login'
              ? 'Sign in with your registered email or PMDC license number'
              : 'Verify your PMDC credentials to generate patient linking QR codes'}
          </div>

          {errorMessage && (
            <div
              style={{
                padding: '12px 14px',
                background: errorKind === 'pending' ? '#fffbeb' : 'var(--e100)',
                color: errorKind === 'pending' ? '#92400e' : 'var(--e700)',
                borderRadius: 'var(--rmd)',
                fontSize: '12.5px',
                lineHeight: '1.5',
                marginBottom: '16px',
                border: errorKind === 'pending' ? '1px solid #fcd34d' : '1px solid #fca5a5',
              }}
            >
              {errorKind === 'pending' && (
                <div style={{ fontWeight: '700', marginBottom: '3px', fontSize: '13px' }}>
                  ⏳ Verification Pending
                </div>
              )}
              {errorMessage}
            </div>
          )}

          {mode === 'login' ? (
            <form onSubmit={handleLogin}>
              <div className="form-group">
                <label className="form-label">Email or PMDC License ID</label>
                <input
                  type="text"
                  className="fi"
                  required
                  placeholder="dr.ahmed@hospital.pk or PMDC-74921-S"
                  value={emailOrPmdc}
                  onChange={(e) => setEmailOrPmdc(e.target.value)}
                  style={{ height: '44px', fontSize: '14px' }}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Password</label>
                <div style={{ position: 'relative' }}>
                  <input
                    type={showPassword ? 'text' : 'password'}
                    className="fi"
                    required
                    placeholder="Enter your password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    style={{ height: '44px', fontSize: '14px', paddingRight: '44px' }}
                  />
                  <div
                    onClick={() => setShowPassword(!showPassword)}
                    style={{
                      position: 'absolute',
                      right: '12px',
                      top: '50%',
                      transform: 'translateY(-50%)',
                      cursor: 'pointer',
                      color: 'var(--n500)',
                    }}
                    title={showPassword ? 'Hide password' : 'Show password'}
                  >
                    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                      <circle cx="12" cy="12" r="3" />
                    </svg>
                  </div>
                </div>
              </div>

              <button type="submit" className="btn bp btn-lg" disabled={isLoading} style={{ width: '100%', marginTop: '6px' }}>
                {isLoading ? 'Verifying Credentials…' : 'Sign In to Portal →'}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegister}>
              <div className="form-group">
                <label className="form-label">Full Name *</label>
                <input
                  type="text"
                  className="fi"
                  required
                  placeholder="e.g. Dr. Ahmed Raza"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>

              <div className="login-grid-2">
                <div className="form-group">
                  <label className="form-label">Email Address *</label>
                  <input
                    type="email"
                    className="fi"
                    required
                    placeholder="doctor@hospital.pk"
                    value={regEmail}
                    onChange={(e) => setRegEmail(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">PMDC Number *</label>
                  <input
                    type="text"
                    className="fi"
                    required
                    placeholder="PMDC-74921-S"
                    value={pmdcNumber}
                    onChange={(e) => setPmdcNumber(e.target.value)}
                  />
                </div>
              </div>

              <div className="login-grid-2">
                <div className="form-group">
                  <label className="form-label">Specialization *</label>
                  <select
                    className="fi"
                    value={specialization}
                    onChange={(e) => setSpecialization(e.target.value)}
                  >
                    {specialties.map((sp) => (
                      <option key={sp} value={sp}>
                        {sp}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Clinic / Hospital</label>
                  <input
                    type="text"
                    className="fi"
                    placeholder="e.g. Aga Khan Hospital"
                    value={clinicName}
                    onChange={(e) => setClinicName(e.target.value)}
                  />
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Password * (min 6 chars)</label>
                <input
                  type="password"
                  className="fi"
                  required
                  minLength={6}
                  placeholder="Create a secure password"
                  value={regPassword}
                  onChange={(e) => setRegPassword(e.target.value)}
                />
              </div>

              <button type="submit" className="btn bp btn-lg" disabled={isLoading} style={{ width: '100%', marginTop: '6px' }}>
                {isLoading ? 'Submitting Credentials…' : 'Submit for PMDC Verification →'}
              </button>
            </form>
          )}

          <div className="divider" />

          <div style={{ background: 'var(--n50)', border: '1px solid var(--n200)', borderRadius: 'var(--rlg)', padding: '12px 14px' }}>
            <div style={{ fontSize: '11px', fontWeight: '700', color: 'var(--n500)', textTransform: 'uppercase', letterSpacing: '.05em', marginBottom: '4px' }}>
              PMDC Verification &amp; 24h Consent Enforcement
            </div>
            <div style={{ fontSize: '12px', color: 'var(--n600)', lineHeight: '1.5' }}>
              New physician accounts are verified by our clinical team before portal access is activated. Patient records sync only via live QR consent and auto-expire after 24 hours.
            </div>
          </div>
        </div>
      </div>

      {/* Registration Submitted — Pending Verification Popup Modal */}
      {pendingPopup && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(10, 29, 36, 0.65)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '18px',
            zIndex: 1200,
          }}
        >
          <div
            style={{
              width: '100%',
              maxWidth: '460px',
              background: '#ffffff',
              borderRadius: '20px',
              padding: '28px 26px',
              boxShadow: '0 24px 64px rgba(0, 0, 0, 0.30)',
              textAlign: 'center',
            }}
          >
            <div
              style={{
                width: '60px',
                height: '60px',
                borderRadius: '18px',
                background: '#e6f7f4',
                border: '1px solid #b2e8de',
                margin: '0 auto 16px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: '28px',
              }}
            >
              🩺
            </div>
            <div
              style={{
                display: 'inline-block',
                fontSize: '11px',
                fontWeight: '700',
                letterSpacing: '0.8px',
                textTransform: 'uppercase',
                color: '#b45309',
                background: '#fffbeb',
                border: '1px solid #fde68a',
                borderRadius: '999px',
                padding: '4px 11px',
                marginBottom: '10px',
              }}
            >
              Pending Verification
            </div>
            <h2 style={{ margin: '0 0 8px 0', fontSize: '20px', fontWeight: '700', color: '#0f2730' }}>
              Registration Request Received
            </h2>
            <p style={{ margin: '0 0 18px 0', fontSize: '13.5px', color: '#4d646b', lineHeight: 1.6 }}>
              {pendingPopup.message}
            </p>

            <div
              style={{
                textAlign: 'left',
                background: '#f5fafa',
                border: '1px solid #d9eaec',
                borderRadius: '12px',
                padding: '12px 14px',
                fontSize: '12.5px',
                color: '#253f47',
                marginBottom: '20px',
                display: 'flex',
                flexDirection: 'column',
                gap: '5px',
              }}
            >
              <div><strong>Physician:</strong> {pendingPopup.full_name}</div>
              <div><strong>Email:</strong> {pendingPopup.email}</div>
              <div><strong>PMDC License:</strong> <span style={{ fontFamily: 'DM Mono, monospace', fontWeight: '700' }}>{pendingPopup.pmdc_number}</span></div>
              <div><strong>Specialty:</strong> {pendingPopup.specialization}</div>
              {pendingPopup.clinic_name && <div><strong>Clinic:</strong> {pendingPopup.clinic_name}</div>}
            </div>

            <button
              type="button"
              className="btn bp btn-lg"
              onClick={() => {
                setPendingPopup(null);
                setMode('login');
                setErrorMessage('');
                setErrorKind('error');
              }}
              style={{ width: '100%', justifyContent: 'center' }}
            >
              Got It — Return to Sign In
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
