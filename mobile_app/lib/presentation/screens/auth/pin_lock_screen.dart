import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../../core/services/biometric_service.dart';
import '../dashboard/patient_dashboard_screen.dart';
import 'forgot_pin_screen.dart';
import 'login_screen.dart';

/// HealthSync Persistent 4-Digit PIN & Biometric (Fingerprint) Lock Screen
/// Shown on app launch while the user remains signed in.
/// Features:
///   - Instant 4-digit PIN unlock (with backend brute-force lockout messaging)
///   - Native Fingerprint / Biometric unlock (auto-prompts if enabled + keypad icon)
///   - Dedicated "Forgot PIN?" recovery via real Email OTP without wiping records
///   - Explicit "Log Out" option in top bar
class PinLockScreen extends StatefulWidget {
  const PinLockScreen({super.key});

  @override
  State<PinLockScreen> createState() => _PinLockScreenState();
}

class _PinLockScreenState extends State<PinLockScreen> {
  String _enteredPin = '';
  bool _isVerifying = false;
  bool _biometricReady = false;
  String? _errorMessage;
  String _userName = 'Patient';
  String _userPhone = '';
  String _userEmail = '';

  @override
  void initState() {
    super.initState();
    _loadSavedIdentityAndBiometrics();
  }

  Future<void> _loadSavedIdentityAndBiometrics() async {
    final name = await ApiClient.instance.getUserName();
    final phone = await ApiClient.instance.getUserPhone();
    final email = await ApiClient.instance.getUserEmail();
    final bioEnabled = await BiometricService.instance.isBiometricEnabledForUser();

    if (!mounted) return;
    setState(() {
      if (name != null && name.isNotEmpty) _userName = name;
      if (phone != null && phone.isNotEmpty) _userPhone = phone;
      if (email != null && email.isNotEmpty) _userEmail = email;
      _biometricReady = bioEnabled;
    });

    // Auto-prompt fingerprint on startup if user enabled biometric unlock
    if (bioEnabled) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) {
          _handleBiometricUnlock();
        }
      });
    }
  }

  String get _userInitials {
    final parts = _userName.trim().split(RegExp(r'\s+'));
    if (parts.length >= 2 && parts[0].isNotEmpty && parts[1].isNotEmpty) {
      return '${parts[0][0]}${parts[1][0]}'.toUpperCase();
    }
    return _userName.isNotEmpty ? _userName[0].toUpperCase() : 'HS';
  }

  void _onDigitPressed(String digit) {
    if (_isVerifying || _enteredPin.length >= 4) return;
    setState(() {
      _errorMessage = null;
      _enteredPin += digit;
    });
    if (_enteredPin.length == 4) {
      _handleVerifyPin();
    }
  }

  void _onBackspace() {
    if (_isVerifying || _enteredPin.isEmpty) return;
    setState(() {
      _errorMessage = null;
      _enteredPin = _enteredPin.substring(0, _enteredPin.length - 1);
    });
  }

  Future<void> _handleBiometricUnlock() async {
    if (_isVerifying || !_biometricReady) return;
    final authenticated = await BiometricService.instance.authenticate(
      reason: 'Use your fingerprint to unlock HealthSync',
    );
    if (!authenticated || !mounted) return;

    setState(() {
      _isVerifying = true;
      _errorMessage = null;
    });

    // Silently refresh JWT using saved PIN in secure storage so cloud APIs stay fresh
    final savedPin = await ApiClient.instance.getUserPin();
    if (savedPin != null && savedPin.length >= 4) {
      await _refreshCloudSessionSilently(savedPin);
    }

    if (!mounted) return;
    setState(() => _isVerifying = false);
    Navigator.pushAndRemoveUntil(
      context,
      MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
      (route) => false,
    );
  }

  Future<void> _refreshCloudSessionSilently(String pin) async {
    try {
      final userId = await ApiClient.instance.getUserId();
      final response = await ApiClient.instance
          .post(
            '/api/auth/pin-login',
            data: {
              if (userId != null && !userId.startsWith('local_')) 'user_id': userId,
              if (_userPhone.isNotEmpty) 'phone_number': _userPhone,
              if (_userEmail.isNotEmpty) 'email': _userEmail,
              'pin': pin,
            },
          )
          .timeout(const Duration(seconds: 12));
      if (response.statusCode == 200 && response.data is Map) {
        final data = Map<String, dynamic>.from(response.data as Map);
        await ApiClient.instance.saveAuthSession(
          accessToken: data['jwt']?.toString() ?? '',
          refreshToken: data['refresh_token']?.toString() ?? '',
          userId: data['user_id']?.toString() ?? userId ?? '',
          role: 'patient',
          fullName: data['full_name']?.toString() ?? _userName,
          phoneNumber: _userPhone,
          email: _userEmail,
          pin: pin,
          profile: data['profile'] is Map ? Map<String, dynamic>.from(data['profile'] as Map) : null,
        );
      }
    } catch (_) {
      // Offline mode: local session remains usable
    }
  }

  Future<void> _handleVerifyPin() async {
    setState(() {
      _isVerifying = true;
      _errorMessage = null;
    });

    final pin = _enteredPin;
    final userId = await ApiClient.instance.getUserId();

    // 1. Validate with live backend first (enforces brute-force lockout & remote PIN resets)
    try {
      final response = await ApiClient.instance
          .post(
            '/api/auth/pin-login',
            data: {
              if (userId != null && !userId.startsWith('local_')) 'user_id': userId,
              if (_userPhone.isNotEmpty) 'phone_number': _userPhone,
              if (_userEmail.isNotEmpty) 'email': _userEmail,
              'pin': pin,
            },
          )
          .timeout(const Duration(seconds: 15));

      if (response.statusCode == 200 && response.data is Map) {
        final data = Map<String, dynamic>.from(response.data as Map);
        await ApiClient.instance.saveAuthSession(
          accessToken: data['jwt']?.toString() ?? '',
          refreshToken: data['refresh_token']?.toString() ?? '',
          userId: data['user_id']?.toString() ?? userId ?? '',
          role: 'patient',
          fullName: data['full_name']?.toString() ?? _userName,
          phoneNumber: _userPhone,
          email: _userEmail,
          pin: pin,
          profile: data['profile'] is Map ? Map<String, dynamic>.from(data['profile'] as Map) : null,
        );
        if (!mounted) return;
        Navigator.pushAndRemoveUntil(
          context,
          MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
          (route) => false,
        );
        return;
      }
    } on DioException catch (e) {
      final status = e.response?.statusCode;
      if (status == 401 || status == 423) {
        final detail = (e.response?.data is Map && e.response?.data['detail'] != null)
            ? e.response!.data['detail'].toString()
            : 'Incorrect 4-digit PIN. Please try again.';
        if (mounted) {
          setState(() {
            _isVerifying = false;
            _enteredPin = '';
            _errorMessage = detail;
          });
        }
        return;
      }
      // Network unreachable / timeout -> fall through to offline local PIN check
    } catch (_) {}

    // 2. Offline local PIN fallback (when device has no internet)
    final localMatch = await ApiClient.instance.verifyLocalPin(pin);
    if (!mounted) return;
    if (localMatch) {
      setState(() => _isVerifying = false);
      Navigator.pushAndRemoveUntil(
        context,
        MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
        (route) => false,
      );
      return;
    }

    setState(() {
      _isVerifying = false;
      _enteredPin = '';
      _errorMessage = 'Incorrect 4-digit PIN. Tap "Forgot PIN?" to reset via Email OTP.';
    });
  }

  void _openForgotPin() {
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => ForgotPinScreen(
          initialIdentifier: _userPhone.isNotEmpty ? _userPhone : _userEmail,
        ),
      ),
    );
  }

  Future<void> _handleLogout() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        title: Text(
          'Log Out of HealthSync?',
          style: GoogleFonts.dmSans(fontWeight: FontWeight.w700, color: AppColors.n900),
        ),
        content: Text(
          'You can sign back in anytime using your Phone Number and 4-Digit PIN. All your cloud records stay safely backed up.',
          style: GoogleFonts.dmSans(fontSize: 13, color: AppColors.n700, height: 1.5),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: Text('Cancel', style: GoogleFonts.dmSans(color: AppColors.n600)),
          ),
          TextButton(
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(
              'Log Out',
              style: GoogleFonts.dmSans(fontWeight: FontWeight.w700, color: AppColors.e500),
            ),
          ),
        ],
      ),
    );

    if (confirmed == true) {
      await ApiClient.instance.clearAuth();
      if (!mounted) return;
      Navigator.pushAndRemoveUntil(
        context,
        MaterialPageRoute(builder: (_) => const LoginScreen()),
        (route) => false,
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.t900,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            return SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 16.0),
              child: ConstrainedBox(
                constraints: BoxConstraints(minHeight: (constraints.maxHeight - 32).clamp(0.0, double.infinity)),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    // Top bar
                    Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Row(
                    children: [
                      Container(
                        width: 28,
                        height: 28,
                        padding: const EdgeInsets.all(3),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Image.asset(
                          'assets/images/healthsync_mark.png',
                          fit: BoxFit.contain,
                        ),
                      ),
                      const SizedBox(width: 8),
                      Text(
                        'HealthSync',
                        style: GoogleFonts.dmSans(
                          color: Colors.white,
                          fontWeight: FontWeight.w700,
                          fontSize: 15,
                        ),
                      ),
                    ],
                  ),
                  TextButton.icon(
                    onPressed: _handleLogout,
                    icon: const Icon(Icons.logout_rounded, color: Colors.white70, size: 15),
                    label: Text(
                      'Log Out',
                      style: GoogleFonts.dmSans(color: Colors.white70, fontSize: 12),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              // User Avatar Initials
              Container(
                width: 66,
                height: 66,
                decoration: BoxDecoration(
                  color: AppColors.t600.withValues(alpha: 0.45),
                  shape: BoxShape.circle,
                  border: Border.all(color: AppColors.t400.withValues(alpha: 0.6), width: 2),
                ),
                child: Center(
                  child: Text(
                    _userInitials,
                    style: GoogleFonts.dmSans(
                      fontSize: 22,
                      fontWeight: FontWeight.w700,
                      color: Colors.white,
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 14),

              Text(
                'Welcome back, $_userName',
                textAlign: TextAlign.center,
                style: GoogleFonts.dmSans(
                  fontSize: 20,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                ),
              ),
              const SizedBox(height: 4),
              Text(
                _userPhone.isNotEmpty
                    ? '$_userPhone · Enter PIN${_biometricReady ? ' or use Fingerprint' : ''}'
                    : 'Enter your 4-digit PIN to unlock',
                textAlign: TextAlign.center,
                style: GoogleFonts.dmSans(
                  fontSize: 12.5,
                  color: Colors.white.withValues(alpha: 0.58),
                ),
              ),
              const SizedBox(height: 26),

              // 4 PIN Dots
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: List.generate(4, (index) {
                  final isFilled = index < _enteredPin.length;
                  return AnimatedContainer(
                    duration: const Duration(milliseconds: 160),
                    margin: const EdgeInsets.symmetric(horizontal: 10),
                    width: 18,
                    height: 18,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: isFilled ? AppColors.t400 : Colors.white.withValues(alpha: 0.15),
                      border: Border.all(
                        color: isFilled ? AppColors.t300 : Colors.white.withValues(alpha: 0.35),
                        width: 1.5,
                      ),
                    ),
                  );
                }),
              ),

              if (_errorMessage != null) ...[
                const SizedBox(height: 14),
                Text(
                  _errorMessage!,
                  textAlign: TextAlign.center,
                  style: GoogleFonts.dmSans(
                    fontSize: 12.5,
                    color: AppColors.e500,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ],

              if (_isVerifying) ...[
                const SizedBox(height: 16),
                const SizedBox(
                  width: 24,
                  height: 24,
                  child: CircularProgressIndicator(
                    strokeWidth: 2.5,
                    valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                  ),
                ),
              ],

              const SizedBox(height: 14),
              TextButton(
                onPressed: _openForgotPin,
                child: Text(
                  'Forgot PIN? Reset via Email OTP',
                  style: GoogleFonts.dmSans(
                    fontSize: 12.5,
                    fontWeight: FontWeight.w600,
                    color: AppColors.t300,
                  ),
                ),
              ),

              const SizedBox(height: 16),

              // Numeric Keypad (with Fingerprint key in bottom-left when enabled)
              _buildKeypad(),
              const SizedBox(height: 8),
            ],
          ),
        ),
            );
          },
        ),
      ),
    );
  }

  Widget _buildKeypad() {
    final rows = [
      ['1', '2', '3'],
      ['4', '5', '6'],
      ['7', '8', '9'],
      [_biometricReady ? 'BIO' : '', '0', '⌫'],
    ];

    return Column(
      children: rows.map((row) {
        return Padding(
          padding: const EdgeInsets.only(bottom: 12.0),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
            children: row.map((key) {
              if (key.isEmpty) {
                return const SizedBox(width: 72, height: 60);
              }
              final isBack = key == '⌫';
              final isBio = key == 'BIO';
              return Material(
                color: isBio
                    ? AppColors.t600.withValues(alpha: 0.35)
                    : Colors.white.withValues(alpha: isBack ? 0.04 : 0.08),
                borderRadius: BorderRadius.circular(16),
                child: InkWell(
                  borderRadius: BorderRadius.circular(16),
                  onTap: () {
                    if (isBio) {
                      _handleBiometricUnlock();
                    } else if (isBack) {
                      _onBackspace();
                    } else {
                      _onDigitPressed(key);
                    }
                  },
                  child: SizedBox(
                    width: 72,
                    height: 60,
                    child: Center(
                      child: isBio
                          ? const Icon(Icons.fingerprint_rounded, color: AppColors.t200, size: 28)
                          : (isBack
                              ? const Icon(Icons.backspace_outlined, color: Colors.white70, size: 22)
                              : Text(
                                  key,
                                  style: GoogleFonts.dmMono(
                                    fontSize: 22,
                                    fontWeight: FontWeight.w600,
                                    color: Colors.white,
                                  ),
                                )),
                    ),
                  ),
                ),
              );
            }).toList(),
          ),
        );
      }).toList(),
    );
  }
}
