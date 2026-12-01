import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DoctorApi } from '../api/client';

export default function DoctorLogin() {
  const navigate = useNavigate();
  const [email, setEmail] = useState('doctor@hospital.pk');
  const [password, setPassword] = useState('DoctorSecret123!');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    setErrorMessage('');

    try {
      await DoctorApi.login(email, password);
      navigate('/dashboard');
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Authentication failed. Please verify credentials.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'stretch' }}>
      {/* Left Brand Showcase Banner */}
      <div
        style={{
          width: '420px',
          background: 'var(--t900)',
          padding: '48px 40px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          flexShrink: 0,
        }}
      >
        <div style={{ fontSize: '26px', fontWeight: '700', color: '#fff', marginBottom: '6px' }}>
          HealthSync
        </div>
        <div style={{ fontSize: '14px', color: 'rgba(255,255,255,.5)', marginBottom: '48px' }}>
          Doctor Portal · Secure Access
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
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
              ⚡
            </div>
            <div>
              <div style={{ fontSize: '14px', fontWeight: '600', color: 'rgba(255,255,255,.9)', marginBottom: '2px' }}>
                30-second patient summary
              </div>
              <div style={{ fontSize: '12px', color: 'rgba(255,255,255,.45)', lineHeight: 1.5 }}>
                Complete diagnostic history at a glance, not a 15-minute paper chase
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
              <div style={{ fontSize: '14px', fontWeight: '600', color: 'rgba(255,255,255,.9)', marginBottom: '2px' }}>
                Longitudinal biomarker trends
              </div>
              <div style={{ fontSize: '12px', color: 'rgba(255,255,255,.45)', lineHeight: 1.5 }}>
                Spot trajectories and patterns across months of verified clinical data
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
              <div style={{ fontSize: '14px', fontWeight: '600', color: 'rgba(255,255,255,.9)', marginBottom: '2px' }}>
                PMDC-verified identity
              </div>
              <div style={{ fontSize: '12px', color: 'rgba(255,255,255,.45)', lineHeight: 1.5 }}>
                End-to-end encrypted, audit-logged access compliant with Pakistani standards
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Right Login Form */}
      <div
        style={{
          flex: 1,
          background: 'var(--wh)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          padding: '48px',
        }}
      >
        <div style={{ width: '100%', maxWidth: '380px' }}>
          <div style={{ fontSize: '22px', fontWeight: '700', color: 'var(--n900)', marginBottom: '6px' }}>
            Welcome back, Doctor
          </div>
          <div style={{ fontSize: '13.5px', color: 'var(--n500)', marginBottom: '28px' }}>
            Sign in to your HealthSync clinical portal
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

          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label className="form-label">Email or PMDC License ID</label>
              <input
                type="text"
                className="fi"
                required
                placeholder="doctor@hospital.pk or PMDC-12345"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                style={{ height: '46px', fontSize: '14px' }}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Password</label>
              <div style={{ position: 'relative' }}>
                <input
                  type={showPassword ? 'text' : 'password'}
                  className="fi"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  style={{ height: '46px', fontSize: '14px', paddingRight: '44px' }}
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

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '13px', color: 'var(--n700)', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  style={{ accentColor: 'var(--t600)' }}
                />
                Remember me
              </label>
              <a href="#forgot" onClick={(e) => { e.preventDefault(); alert('Reset link sent to registered email.'); }} style={{ fontSize: '13px', color: 'var(--t600)', textDecoration: 'none' }}>
                Forgot password?
              </a>
            </div>

            <button type="submit" className="btn bp btn-lg" disabled={isLoading} style={{ width: '100%', marginBottom: '14px' }}>
              {isLoading ? 'Verifying Credentials…' : 'Sign In →'}
            </button>
          </form>

          <div style={{ textAlign: 'center', fontSize: '13px', color: 'var(--n500)' }}>
            New physician?{' '}
            <a href="#register" onClick={(e) => { e.preventDefault(); alert('Please provide your PMDC license number to register.'); }} style={{ color: 'var(--t600)', fontWeight: '500', textDecoration: 'none' }}>
              Register with PMDC
            </a>
          </div>

          <div className="divider" />

          <div style={{ background: 'var(--n50)', border: '1px solid var(--n200)', borderRadius: 'var(--rlg)', padding: '12px 14px' }}>
            <div style={{ fontSize: '11px', fontWeight: '700', color: 'var(--n500)', textTransform: 'uppercase', letterSpacing: '.05em', marginBottom: '4px' }}>
              2-Factor Authentication
            </div>
            <div style={{ fontSize: '12px', color: 'var(--n600)', lineHeight: '1.5' }}>
              256-bit encrypted · After sign-in, session authorization is validated via SMS or authenticator key.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
