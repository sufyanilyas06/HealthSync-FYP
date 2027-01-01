import React, { useEffect, useState } from 'react';

const DISMISS_KEY = 'hs_doctor_mobile_notice_dismissed';

/**
 * Displays a polite English recommendation modal whenever the Doctor Portal is opened
 * on a small mobile screen (< 768px), advising physicians to use a laptop/desktop
 * for the best clinical experience while still allowing full responsive mobile access.
 */
export default function MobileLaptopNotice() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const checkViewport = () => {
      const dismissed = sessionStorage.getItem(DISMISS_KEY) === 'true';
      if (!dismissed && window.innerWidth < 768) {
        setVisible(true);
      } else if (window.innerWidth >= 768) {
        setVisible(false);
      }
    };

    checkViewport();
    window.addEventListener('resize', checkViewport);
    return () => window.removeEventListener('resize', checkViewport);
  }, []);

  const handleDismiss = () => {
    sessionStorage.setItem(DISMISS_KEY, 'true');
    setVisible(false);
  };

  if (!visible) return null;

  return (
    <div className="mobile-alert-backdrop" role="dialog" aria-modal="true" aria-labelledby="hs-laptop-rec-title">
      <div className="mobile-alert-card">
        <div className="mobile-alert-icon" aria-hidden="true">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <rect x="2" y="4" width="20" height="13" rx="2" />
            <path d="M2 20h20" />
          </svg>
        </div>

        <h3 id="hs-laptop-rec-title" className="mobile-alert-title">
          Laptop Recommended for Best Experience
        </h3>

        <p className="mobile-alert-body">
          I recommend using a <strong>laptop or desktop computer</strong> for the HealthSync Doctor Portal.
          Your experience reviewing detailed lab charts, patient histories, and displaying your Clinic QR code
          for patients to scan may not be as comfortable on a small mobile screen.
        </p>

        <button type="button" className="btn bp mobile-alert-btn" onClick={handleDismiss}>
          Got It · Continue on Mobile
        </button>
      </div>
    </div>
  );
}
