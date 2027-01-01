import React, { useState } from 'react';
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

    try {
      await DoctorApi.login(emailOrPmdc, password);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      const detail = err.response?.data?.detail;
      setErrorMessage(
        typeof detail === 'string'
          ? detail
          : 'Unable to sign in. Verify your email/PMDC ID and password, or register a new physician account.'
      );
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

    try {
      await DoctorApi.register({
        full_name: fullName,
        email: regEmail,
        password: regPassword,
        pmdc_number: pmdcNumber,
        specialization,
        clinic_name: clinicName,
      });
      navigate('/dashboard', { replace: true });
    } catch (err) {
      const detail = err.response?.data?.detail;
      setErrorMessage(
        typeof detail === 'string'
          ? detail
          : 'Registration failed. Ensure your PMDC number and email are unique.'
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
                padding: '10px 12px',
                background: 'var(--e100)',
                color: 'var(--e700)',
                borderRadius: 'var(--rmd)',
                fontSize: '12.5px',
                marginBottom: '16px',
                border: '1px solid #fca5a5',
              }}
            >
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
                {isLoading ? 'Creating Physician Account…' : 'Register & Enter Portal →'}
              </button>
            </form>
          )}

          <div className="divider" />

          <div style={{ background: 'var(--n50)', border: '1px solid var(--n200)', borderRadius: 'var(--rlg)', padding: '12px 14px' }}>
            <div style={{ fontSize: '11px', fontWeight: '700', color: 'var(--n500)', textTransform: 'uppercase', letterSpacing: '.05em', marginBottom: '4px' }}>
              RBAC & Consent Enforcement
            </div>
            <div style={{ fontSize: '12px', color: 'var(--n600)', lineHeight: '1.5' }}>
              Physicians can only access records of patients who scan their live QR code. Sessions auto-expire after 24 hours.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
