import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Topbar from '../components/Topbar';
import { DoctorApi, getStoredDoctorProfile } from '../api/client';

const TYPE_CONFIG = {
  'Follow-up Test': {
    label: 'Follow-up Lab & Diagnostic Instructions',
    placeholder:
      'Specify which lab tests to repeat, fasting requirements, and target date (e.g., Repeat HbA1c & Fasting Glucose in 4 weeks)...',
    defaultUrgency: 'Medium',
    templates: [
      {
        label: 'Recheck in 1 month',
        text: 'Recheck fasting blood glucose and HbA1c in 1 month (8–10 hours overnight fasting required).',
      },
      {
        label: 'Repeat Lipid Profile',
        text: 'Repeat complete fasting Lipid Profile (Total Cholesterol, HDL, LDL, Triglycerides) after 6 weeks.',
      },
      {
        label: 'Repeat Renal & CBC',
        text: 'Repeat Serum Creatinine, Urea, and Complete Blood Count (CBC) prior to your next clinic visit.',
      },
      {
        label: 'Thyroid Panel Follow-up',
        text: 'Repeat TSH and Free T4 panel in 6–8 weeks to evaluate thyroid stability.',
      },
    ],
  },
  'Medication Adj.': {
    label: 'Medication & Dosage Instructions',
    placeholder:
      'Enter exact medication name, dosage strength, timing (before/after meals), and any side effects to monitor...',
    defaultUrgency: 'High',
    templates: [
      {
        label: 'Continue current medication',
        text: 'Diagnostic indicators are stable. Continue current prescribed medications without dosage changes.',
      },
      {
        label: 'Adjust evening dose',
        text: 'Take prescribed dose after dinner with a full glass of water. Monitor morning readings for 2 weeks.',
      },
      {
        label: 'Start Vitamin D / Iron',
        text: 'Start Vitamin D3 / Iron supplementation as discussed; re-evaluate serum levels after 8 weeks.',
      },
      {
        label: 'Avoid NSAIDs / OTC',
        text: 'Avoid over-the-counter NSAID painkillers until renal markers return fully within reference limits.',
      },
    ],
  },
  'Lifestyle Advice': {
    label: 'Diet, Exercise & Lifestyle Guidance',
    placeholder:
      'Describe daily activity targets, dietary adjustments, hydration, sleep, or blood pressure / glucose tracking...',
    defaultUrgency: 'Low',
    templates: [
      {
        label: '30-min daily walk',
        text: 'Walk briskly for 30 minutes at least 5 days per week and limit prolonged sitting.',
      },
      {
        label: 'Low sugar & refined carbs',
        text: 'Reduce sugary drinks, white bread, and fried foods; prioritize high-fiber vegetables and lean protein.',
      },
      {
        label: 'Low sodium & hydration',
        text: 'Keep daily sodium intake low (<2g/day) and drink 8–10 glasses of water daily.',
      },
      {
        label: 'Home monitoring log',
        text: 'Maintain a weekly morning fasting glucose and blood pressure log to bring to your next visit.',
      },
    ],
  },
  Referral: {
    label: 'Specialist Referral Details',
    placeholder:
      'Specify the specialist department, reason for referral, and which recent reports the patient should bring...',
    defaultUrgency: 'High',
    templates: [
      {
        label: 'Endocrinology referral',
        text: 'Referred to Endocrinology for glycemic and thyroid optimization. Please share your HealthSync record at the visit.',
      },
      {
        label: 'Nephrology referral',
        text: 'Referred to Nephrology for renal function evaluation based on recent creatinine trends.',
      },
      {
        label: 'Cardiology referral',
        text: 'Referred to Cardiology for lipid risk stratification and preventive cardiovascular assessment.',
      },
      {
        label: 'Internal Medicine review',
        text: 'Referred to Internal Medicine specialist for comprehensive multi-system review.',
      },
    ],
  },
  'General Note': {
    label: 'General Clinical Note & Remarks',
    placeholder:
      'Write a clear clinical summary, reassurance, or general guidance for the patient...',
    defaultUrgency: 'Low',
    templates: [
      {
        label: 'All results reassuring',
        text: 'Your recent lab panel looks overall reassuring. Maintain your routine and schedule an annual check-up.',
      },
      {
        label: 'Bring previous records',
        text: 'Please upload any older diagnostic reports from the past year so we can track your long-term trends.',
      },
      {
        label: 'Red-flag symptoms',
        text: 'If you experience severe dizziness, chest pain, or shortness of breath, visit the nearest emergency clinic immediately.',
      },
    ],
  },
};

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

  const recTypes = Object.keys(TYPE_CONFIG);
  const activeTypeConfig = TYPE_CONFIG[recType] || TYPE_CONFIG['Follow-up Test'];

  const handleSelectRecType = (type) => {
    setRecType(type);
    const cfg = TYPE_CONFIG[type];
    if (cfg?.defaultUrgency) {
      setUrgencyLevel(cfg.defaultUrgency);
    }
  };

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
      notify_immediately: notifyPatient,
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

  const urgencyBadgeStyle =
    urgencyLevel === 'High'
      ? { background: 'var(--e100)', color: 'var(--e700)' }
      : urgencyLevel === 'Medium'
      ? { background: 'var(--w100)', color: 'var(--w700)' }
      : { background: 'var(--s100)', color: 'var(--s700)' };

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
            ✓ {recType} ({urgencyLevel} priority) saved{notifyPatient ? ` & instant alert sent to ${patientName}'s phone!` : ` and synced to ${patientName}'s HealthSync App!`}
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
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
              <div className="sec-title" style={{ fontSize: '15px', marginBottom: 0 }}>
                Recommendation Type
              </div>
              <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
                <span className="tag tag-t" style={{ fontSize: '11px' }}>{recType}</span>
                <span
                  style={{
                    ...urgencyBadgeStyle,
                    fontSize: '11px',
                    fontWeight: '700',
                    padding: '3px 9px',
                    borderRadius: '999px',
                  }}
                >
                  {urgencyLevel.toUpperCase()}
                </span>
              </div>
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
                  <button
                    key={type}
                    type="button"
                    onClick={() => handleSelectRecType(type)}
                    style={{
                      border: isActive ? '2px solid var(--t500)' : '1px solid var(--n200)',
                      background: isActive ? 'var(--t50)' : 'var(--wh)',
                      borderRadius: '8px',
                      padding: '10px 6px',
                      textAlign: 'center',
                      cursor: 'pointer',
                      fontSize: '12px',
                      fontWeight: isActive ? '700' : '500',
                      color: isActive ? 'var(--t800)' : 'var(--n600)',
                      transition: 'all 0.15s ease',
                    }}
                  >
                    {type}
                  </button>
                );
              })}
            </div>

            <div className="form-group">
              <label className="form-label">
                {activeTypeConfig.label} <span style={{ color: 'var(--e500)' }}>*</span>
              </label>
              <textarea
                className="fta"
                rows={5}
                required
                maxLength={2000}
                placeholder={activeTypeConfig.placeholder}
                value={clinicalNotes}
                onChange={(e) => setClinicalNotes(e.target.value)}
                style={{ minHeight: '130px', lineHeight: '1.6' }}
              />
              <div className="form-helper">
                2000 characters max · Current: {clinicalNotes.length}
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">
                Quick Templates for {recType}
              </label>
              <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                {activeTypeConfig.templates.map((tmpl, idx) => (
                  <button
                    key={`${recType}-${idx}`}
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
                  <button
                    type="button"
                    className={`urg-opt ${urgencyLevel === 'Low' ? 'ul' : ''}`}
                    onClick={() => setUrgencyLevel('Low')}
                  >
                    Low
                  </button>
                  <button
                    type="button"
                    className={`urg-opt ${urgencyLevel === 'Medium' ? 'um' : ''}`}
                    onClick={() => setUrgencyLevel('Medium')}
                  >
                    Medium
                  </button>
                  <button
                    type="button"
                    className={`urg-opt ${urgencyLevel === 'High' ? 'uh' : ''}`}
                    onClick={() => setUrgencyLevel('High')}
                  >
                    High
                  </button>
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
                background: notifyPatient ? 'var(--t50)' : 'var(--n50)',
                borderRadius: '8px',
                marginBottom: '20px',
                border: notifyPatient ? '1px solid var(--t200)' : '1px solid var(--n200)',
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
                  fontWeight: notifyPatient ? '600' : '400',
                }}
              >
                <input
                  type="checkbox"
                  checked={notifyPatient}
                  onChange={(e) => setNotifyPatient(e.target.checked)}
                  style={{ width: '16px', height: '16px', accentColor: 'var(--t600)' }}
                />
                Notify patient immediately (instant push alert on patient's HealthSync Mobile App)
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
