import axios from 'axios';

// Uses VITE_API_BASE_URL in production (Vercel -> Render Backend), falls back to live Render URL in prod build, or '/api' proxy in local Vite dev
const DEFAULT_PROD_BACKEND = 'https://healthsync-backend-2i2a.onrender.com';
const API_BASE = import.meta.env.VITE_API_BASE_URL
  ? `${import.meta.env.VITE_API_BASE_URL.replace(/\/$/, '')}/api`
  : import.meta.env.PROD
  ? `${DEFAULT_PROD_BACKEND}/api`
  : '/api';

const api = axios.create({
  baseURL: API_BASE,
  timeout: 45000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Attach Doctor JWT access token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('healthsync_doctor_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auto-redirect to /login if Doctor session JWT expires (401)
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const reqUrl = error.config?.url || '';
    const isAdminReq = reqUrl.includes('/admin/');
    if (error.response?.status === 401 && !reqUrl.includes('/auth/') && !isAdminReq) {
      localStorage.removeItem('healthsync_doctor_token');
      localStorage.removeItem('healthsync_doctor_refresh');
      localStorage.removeItem('healthsync_doctor_profile');
      if (window.location.pathname !== '/login') {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

export function getStoredDoctorProfile() {
  try {
    const raw = localStorage.getItem('healthsync_doctor_profile');
    if (raw) return JSON.parse(raw);
  } catch (_) {}
  return null;
}

export function isDoctorAuthenticated() {
  const token = localStorage.getItem('healthsync_doctor_token');
  const profile = getStoredDoctorProfile();
  return Boolean(token && profile && profile.doctor_id);
}

export function clearDoctorSession() {
  localStorage.removeItem('healthsync_doctor_token');
  localStorage.removeItem('healthsync_doctor_refresh');
  localStorage.removeItem('healthsync_doctor_profile');
}

function persistDoctorSession(data) {
  const jwt = data?.jwt || data?.access_token;
  const profile = data?.profile || {
    doctor_id: data?.user_id,
    full_name: data?.full_name || 'Physician',
    role: 'doctor',
  };
  if (jwt) {
    localStorage.setItem('healthsync_doctor_token', jwt);
  }
  if (data?.refresh_token) {
    localStorage.setItem('healthsync_doctor_refresh', data.refresh_token);
  }
  localStorage.setItem('healthsync_doctor_profile', JSON.stringify(profile));
  return { jwt, profile };
}

export const DoctorApi = {
  // Real Doctor Login (Email or PMDC + Password)
  async login(emailOrPmdc, password) {
    const response = await api.post('/auth/login', {
      email: emailOrPmdc.trim(),
      password,
      role: 'doctor',
    });
    return persistDoctorSession(response.data);
  },

  // Real Doctor Registration with PMDC (enters 'pending' verification queue — no immediate login)
  async register({ full_name, email, password, pmdc_number, specialization, clinic_name }) {
    const response = await api.post('/auth/register', {
      role: 'doctor',
      full_name: full_name.trim(),
      email: email.trim(),
      password,
      pmdc_number: pmdc_number.trim(),
      specialization: specialization.trim(),
      clinic_name: clinic_name ? clinic_name.trim() : null,
    });
    const data = response.data || {};
    if (!data.requires_verification && data.jwt) {
      return { ...persistDoctorSession(data), ...data };
    }
    return data;
  },

  // Generate 5-minute rotating Doctor Pairing QR code & 6-digit fallback code
  async generatePairingQr() {
    const response = await api.post('/linking/doctor/qr');
    return response.data;
  },

  // Fetch ONLY actively linked (24h consented) patients for this doctor
  async getLinkedPatients() {
    const response = await api.get('/doctor/patients');
    return response.data;
  },

  // 1-Page Compact Clinical Summary (NFR-P-03 < 5s) — enforces active 24h link
  async getClinicalSummary(patientId) {
    const response = await api.get(`/doctor/patients/${patientId}/summary`);
    return response.data;
  },

  // Doctor Clinical Recommendations
  async getRecommendations(patientId) {
    const response = await api.get(`/recommendations/${patientId}`);
    return response.data;
  },

  async createRecommendation(payload) {
    const response = await api.post('/recommendations', payload);
    return response.data;
  },
};

// Dedicated Super Admin HTTP client (isolated token storage so Doctor & Admin sessions never mix)
const adminApi = axios.create({
  baseURL: API_BASE,
  timeout: 45000,
  headers: {
    'Content-Type': 'application/json',
  },
});

adminApi.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('healthsync_super_admin_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const SuperAdminApi = {
  isAuthenticated() {
    return Boolean(sessionStorage.getItem('healthsync_super_admin_token'));
  },
  getStoredEmail() {
    return sessionStorage.getItem('healthsync_super_admin_email') || '';
  },
  clearSession() {
    sessionStorage.removeItem('healthsync_super_admin_token');
    sessionStorage.removeItem('healthsync_super_admin_email');
  },
  async getConfig() {
    const response = await adminApi.get('/admin/auth/config');
    return response.data;
  },
  async sendOtp() {
    const response = await adminApi.post('/admin/auth/send-otp', {});
    return response.data;
  },
  async verifyOtp(otpCode) {
    const response = await adminApi.post('/admin/auth/verify-otp', {
      otp_code: otpCode.trim(),
    });
    const data = response.data || {};
    if (data.jwt) {
      sessionStorage.setItem('healthsync_super_admin_token', data.jwt);
      sessionStorage.setItem('healthsync_super_admin_email', data.email || '');
    }
    return data;
  },
  async getDoctors(statusFilter = 'all') {
    const response = await adminApi.get('/admin/doctors', {
      params: { status: statusFilter },
    });
    return response.data;
  },
  async approveDoctor(doctorId) {
    const response = await adminApi.post(`/admin/doctors/${doctorId}/approve`, {});
    return response.data;
  },
  async rejectDoctor(doctorId, reason = '') {
    const response = await adminApi.post(`/admin/doctors/${doctorId}/reject`, {
      reason: reason.trim(),
    });
    return response.data;
  },
};

export default api;
