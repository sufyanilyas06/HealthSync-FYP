import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Topbar from '../components/Topbar';
import { DoctorApi } from '../api/client';

export default function AddRecommendation() {
  const { id } = useParams();
  const navigate = useNavigate();
  const patientId = id || 'p-fk-001';

  const [recType, setRecType] = useState('Follow-up Test');
  const [clinicalNotes, setClinicalNotes] = useState(
    'Repeat fasting glucose and HbA1c in 2 weeks. Patient should continue Metformin 750mg BID and maintain low-carbohydrate diet. Consider referral to dietician if glucose remains above 150 mg/dL.'
  );
  const [followUpDate, setFollowUpDate] = useState('2025-12-29');
  const [urgencyLevel, setUrgencyLevel] = useState('Medium'); // 'Low', 'Medium', 'High'
  const [notifyPatient, setNotifyPatient] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successNotice, setSuccessNotice] = useState(false);

  const recTypes = [
    'Follow-up Test',
    'Medication Adj.',
    'Lifestyle Advice',
    'Referral',
    'General Note',
  ];

  const quickTemplates = [
    { label: 'Recheck in 1 month', text: 'Recheck blood glucose and lipid panel in 1 month. Continue current medication regimen.' },
    { label: 'Continue medication', text: 'Diagnostic indicators are stable. Continue current prescriptions without adjustment. Re-evaluate in 3 months.' },
    { label: 'Lifestyle modification', text: 'Initiate 30-minute daily moderate cardiovascular exercise and strictly restrict simple sugars and high-glycemic carbohydrates.' },
    { label: 'Urgent referral', text: 'Immediate consultation with Nephrology/Endocrinology recommended due to acute biomarker elevation.' },
  ];

  const applyTemplate = (templateText) => {
    setClinicalNotes((prev) => (prev ? `${prev}\n\n${templateText}` : templateText));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSubmitting(true);

    const payload = {
      patient_id: patientId,
      doctor_id: 'd-ahmed-001',
      doctor_name: 'Dr. Ahmed Raza',
      doctor_specialty: 'Endocrinologist',
      clinical_notes: clinicalNotes,
      follow_up_date: followUpDate || null,
      urgency_level: urgencyLevel,
      notify_patient_fcm: notifyPatient,
    };

    try {
      await DoctorApi.createRecommendation(payload);
      setSuccessNotice(true);
      setTimeout(() => {
        navigate(`/summary/${patientId}`);
      }, 1500);
    } catch (err) {
      alert('Error saving recommendation: ' + (err.response?.data?.detail || err.message));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <Topbar
        title="Add Recommendation — Fatima Khan"
        showBack
        backTo={`/summary/${patientId}`}
      />

      <div className="page-content" style={{ maxWidth: '760px', margin: '0 auto' }}>
        {successNotice && (
          <div
            style={{
              padding: '14px 18px',
              backgroundColor: 'var(--s100)',
              color: 'var(--s700)',
              borderRadius: 'var(--rmd)',
              border: '1px solid #a7f3d0',
              fontSize: '14px',
              fontWeight: '600',
              display: 'flex',
              alignItems: 'center',
              gap: '10px',
            }}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
              <path d="M20 6L9 17l-5-5" />
            </svg>
            Recommendation saved and dispatched to patient mobile device via FCM!
          </div>
        )}

        <div className="card">
          <form onSubmit={handleSubmit}>
            <div className="sec-title" style={{ fontSize: '15px', marginBottom: '10px' }}>
              Recommendation Type
            </div>

            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(5, 1fr)',
                gap: '8px',
                marginBottom: '20px',
              }}
            >
              {recTypes.map((type) => {
                const isActive = recType === type;
                return (
                  <div
                    key={type}
                    onClick={() => setRecType(type)}
                    style={{
                      border: isActive ? '2px solid var(--t400)' : '1px solid var(--n200)',
                      background: isActive ? 'var(--t50)' : 'var(--wh)',
                      borderRadius: '8px',
                      padding: '10px 6px',
                      textAlign: 'center',
                      cursor: 'pointer',
                      fontSize: '12px',
                      fontWeight: isActive ? '600' : '400',
                      color: isActive ? 'var(--t800)' : 'var(--n600)',
                      transition: 'all 0.15s',
                    }}
                  >
                    {type}
                  </div>
                );
              })}
            </div>

            <div className="form-group">
              <label className="form-label">
                Clinical Recommendation & Instructions <span style={{ color: 'var(--e500)' }}>*</span>
              </label>
              <textarea
                className="fta"
                rows={5}
                required
                maxLength={2000}
                value={clinicalNotes}
                onChange={(e) => setClinicalNotes(e.target.value)}
                style={{ minHeight: '130px', lineHeight: '1.6' }}
              />
              <div className="form-helper">
                2000 characters max · Current: {clinicalNotes.length}
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Quick Clinical Templates</label>
              <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                {quickTemplates.map((tmpl, idx) => (
                  <button
                    key={idx}
                    type="button"
                    className="btn bs btn-sm"
                    onClick={() => applyTemplate(tmpl.text)}
                  >
                    {tmpl.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="g2">
              <div className="form-group">
                <label className="form-label">Follow-up Clinic Date</label>
                <input
                  type="date"
                  className="fi"
                  value={followUpDate}
                  onChange={(e) => setFollowUpDate(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label className="form-label">
                  Urgency Level <span style={{ color: 'var(--e500)' }}>*</span>
                </label>
                <div style={{ display: 'flex', gap: '8px' }}>
                  <div
                    className={`urg-opt ${urgencyLevel === 'Low' ? 'ul' : ''}`}
                    onClick={() => setUrgencyLevel('Low')}
                  >
                    Low
                  </div>
                  <div
                    className={`urg-opt ${urgencyLevel === 'Medium' ? 'um' : ''}`}
                    onClick={() => setUrgencyLevel('Medium')}
                  >
                    Medium
                  </div>
                  <div
                    className={`urg-opt ${urgencyLevel === 'High' ? 'uh' : ''}`}
                    onClick={() => setUrgencyLevel('High')}
                  >
                    High
                  </div>
                </div>
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Referenced Lab Reports</label>
              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
                <span className="tag tag-t">Dec 5, 2025 — Blood Sugar</span>
                <span className="tag tag-t">Nov 12, 2025 — Lipid Panel</span>
                <button
                  type="button"
                  className="btn bs btn-sm"
                  onClick={() => alert('Referenced diagnostic report linked.')}
                >
                  + Add Reference
                </button>
              </div>
            </div>

            <div
              style={{
                padding: '12px 14px',
                background: 'var(--n50)',
                borderRadius: '8px',
                marginBottom: '20px',
                border: '1px solid var(--n200)',
              }}
            >
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '10px',
                  cursor: 'pointer',
                  fontSize: '13.5px',
                  color: 'var(--n800)',
                }}
              >
                <input
                  type="checkbox"
                  checked={notifyPatient}
                  onChange={(e) => setNotifyPatient(e.target.checked)}
                  style={{ width: '16px', height: '16px', accentColor: 'var(--t600)' }}
                />
                Notify patient immediately via Firebase Cloud Messaging (FCM) push notification
              </label>
            </div>

            <div style={{ display: 'flex', gap: '10px', justifyContent: 'flex-end' }}>
              <button
                type="button"
                className="btn bs"
                onClick={() => navigate(`/summary/${patientId}`)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn bs"
                onClick={() => alert('Recommendation saved as local draft.')}
              >
                Save as Draft
              </button>
              <button
                type="submit"
                className="btn bp btn-lg"
                disabled={isSubmitting}
                style={{ minWidth: '160px' }}
              >
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
                </svg>
                {isSubmitting ? 'Transmitting…' : 'Save & Send'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </>
  );
}
