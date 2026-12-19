import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Topbar from '../components/Topbar';
import { DoctorApi, getStoredDoctorProfile } from '../api/client';

export default function AddRecommendation() {
  const { id } = useParams();
  const navigate = useNavigate();
  const doctor = getStoredDoctorProfile() || {};

  const [patientName, setPatientName] = useState('Patient');
  const [recentReports, setRecentReports] = useState([]);
  const [recType, setRecType] = useState('Follow-up Test');
  const [clinicalNotes, setClinicalNotes] = useState('');
  const [followUpDate, setFollowUpDate] = useState('');
  const [urgencyLevel, setUrgencyLevel] = useState('Medium');
  const [notifyPatient, setNotifyPatient] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successNotice, setSuccessNotice] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    if (!id) return;
    DoctorApi.getClinicalSummary(id)
      .then((res) => {
        if (res?.patient?.full_name) setPatientName(res.patient.full_name);
        if (Array.isArray(res?.recent_reports)) setRecentReports(res.recent_reports);
      })
      .catch((err) => {
        setErrorMsg(err.response?.data?.detail || 'Unable to verify active consent for this patient.');
      });
  }, [id]);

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
    { label: 'Lifestyle modification', text: 'Initiate 30-minute daily moderate cardiovascular exercise and reduce refined sugars and saturated fats.' },
    { label: 'Specialist referral', text: 'Consultation with Endocrinology/Nephrology recommended based on recent biomarker elevations.' },
  ];

  const applyTemplate = (templateText) => {
    setClinicalNotes((prev) => (prev ? `${prev}\n\n${templateText}` : templateText));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (clinicalNotes.trim().length < 5) {
      setErrorMsg('Please enter at least 5 characters of clinical instructions.');
      return;
    }

    setIsSubmitting(true);
    setErrorMsg('');

    const payload = {
      patient_id: id,
      doctor_id: doctor.doctor_id,
      clinical_notes: clinicalNotes.trim(),
      follow_up_date: followUpDate || null,
      urgency_level: urgencyLevel,
      rec_type: recType,
      patient_fcm_token: notifyPatient ? 'patient_mobile_device' : null,
    };

    try {
      await DoctorApi.createRecommendation(payload);
      setSuccessNotice(true);
      setTimeout(() => {
        navigate(`/summary/${id}`);
      }, 1300);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || err.message || 'Error publishing recommendation.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <Topbar
        title={`Add Recommendation — ${patientName}`}
        showBack
        backTo={`/summary/${id}`}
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
              marginBottom: '14px',
            }}
          >
            ✓ Recommendation saved and synced to {patientName}'s HealthSync Mobile App!
          </div>
        )}

        {errorMsg && (
          <div
            style={{
              padding: '12px 16px',
              backgroundColor: 'var(--e100)',
              color: 'var(--e700)',
              borderRadius: 'var(--rmd)',
              border: '1px solid #fca5a5',
              fontSize: '13px',
              marginBottom: '14px',
            }}
          >
            {errorMsg}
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
                placeholder="Write clear follow-up instructions, dosage guidance, or lifestyle modifications for the patient…"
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
                    + {tmpl.label}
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

            {recentReports.length > 0 && (
              <div className="form-group">
                <label className="form-label">Patient's Recent Verified Lab Reports</label>
                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
                  {recentReports.slice(0, 3).map((rep) => (
                    <span key={rep.report_id} className="tag tag-t">
                      {rep.upload_date} — {rep.report_type || 'Lab Panel'}
                    </span>
                  ))}
                </div>
              </div>
            )}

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
                Notify patient immediately via Firebase Cloud Messaging (FCM)
              </label>
            </div>

            <div style={{ display: 'flex', gap: '10px', justifyContent: 'flex-end' }}>
              <button
                type="button"
                className="btn bs"
                onClick={() => navigate(`/summary/${id}`)}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="btn bp btn-lg"
                disabled={isSubmitting}
                style={{ minWidth: '160px' }}
              >
                {isSubmitting ? 'Publishing…' : 'Publish & Sync →'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </>
  );
}
