import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../dashboard/patient_dashboard_screen.dart';
import 'login_screen.dart';

/// HealthSync Persistent 4-Digit PIN Lock Screen
/// Displayed automatically on app startup after first-time SIM OTP setup.
/// Allows the user to log in instantly using their 4-digit PIN until they explicitly log out.
class PinLockScreen extends StatefulWidget {
  const PinLockScreen({super.key});

  @override
  State<PinLockScreen> createState() => _PinLockScreenState();
}

class _PinLockScreenState extends State<PinLockScreen> {
  String _enteredPin = '';
  bool _isVerifying = false;
  String? _errorMessage;
  String _userName = 'Patient';
  String _userPhone = '';

  @override
  void initState() {
    super.initState();
    _loadSavedIdentity();
  }

  Future<void> _loadSavedIdentity() async {
    final name = await ApiClient.instance.getUserName();
    final phone = await ApiClient.instance.getUserPhone();
    if (mounted) {
      setState(() {
        if (name != null && name.isNotEmpty) _userName = name;
        if (phone != null && phone.isNotEmpty) _userPhone = phone;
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

  Future<void> _handleVerifyPin() async {
    setState(() {
      _isVerifying = true;
      _errorMessage = null;
    });

    final pin = _enteredPin;
    final localMatch = await ApiClient.instance.verifyLocalPin(pin);

    if (!localMatch) {
      // Also check against backend in case PIN was updated remotely
      try {
        final userId = await ApiClient.instance.getUserId();
        final response = await ApiClient.instance.post(
          '/api/auth/pin-login',
          data: {
            'user_id': userId,
            'phone_number': _userPhone,
            'pin': pin,
          },
        );
        if (response.statusCode == 200 && response.data != null) {
          final data = response.data;
          await ApiClient.instance.saveAuthSession(
            accessToken: data['jwt'] ?? '',
            refreshToken: data['refresh_token'] ?? '',
            userId: data['user_id'] ?? userId ?? '',
            role: 'patient',
            fullName: data['full_name'] ?? _userName,
            phoneNumber: _userPhone,
            pin: pin,
            profile: data['profile'] is Map ? Map<String, dynamic>.from(data['profile']) : null,
          );
          if (!mounted) return;
          Navigator.pushAndRemoveUntil(
            context,
            MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
            (route) => false,
          );
          return;
        }
      } catch (_) {}

      if (!mounted) return;
      setState(() {
        _isVerifying = false;
        _enteredPin = '';
        _errorMessage = 'Incorrect 4-digit PIN. Please try again.';
      });
      return;
    }

    // Local PIN verified! Refresh backend JWT session in the background if reachable
    try {
      final userId = await ApiClient.instance.getUserId();
      final response = await ApiClient.instance.post(
        '/api/auth/pin-login',
        data: {
          'user_id': userId,
          'phone_number': _userPhone,
          'pin': pin,
        },
      );
      if (response.statusCode == 200 && response.data != null) {
        final data = response.data;
        await ApiClient.instance.saveAuthSession(
          accessToken: data['jwt'] ?? '',
          refreshToken: data['refresh_token'] ?? '',
          userId: data['user_id'] ?? userId ?? '',
          role: 'patient',
          fullName: data['full_name'] ?? _userName,
          phoneNumber: _userPhone,
          pin: pin,
          profile: data['profile'] is Map ? Map<String, dynamic>.from(data['profile']) : null,
        );
      }
    } catch (_) {
      // Offline mode: local PIN is already verified, proceed to dashboard
    }

    if (!mounted) return;
    setState(() {
      _isVerifying = false;
    });

    Navigator.pushAndRemoveUntil(
      context,
      MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
      (route) => false,
    );
  }

  Future<void> _handleSwitchAccountOrLogout() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        title: Text(
          'Log Out / Forgot PIN?',
          style: GoogleFonts.dmSans(fontWeight: FontWeight.w700, color: AppColors.n900),
        ),
        content: Text(
          'Logging out will require verifying your phone number with a SIM OTP code again.',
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
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 20.0),
          child: Column(
            children: [
              // Top bar with Switch Account / Log Out
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.favorite_outline_rounded, color: AppColors.t400, size: 18),
                      const SizedBox(width: 6),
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
                    onPressed: _handleSwitchAccountOrLogout,
                    icon: const Icon(Icons.logout_rounded, color: Colors.white70, size: 15),
                    label: Text(
                      'Log Out',
                      style: GoogleFonts.dmSans(color: Colors.white70, fontSize: 12),
                    ),
                  ),
                ],
              ),
              const Spacer(),

              // User Avatar Initials
              Container(
                width: 68,
                height: 68,
                decoration: BoxDecoration(
                  color: AppColors.t600.withOpacity(0.45),
                  shape: BoxShape.circle,
                  border: Border.all(color: AppColors.t400.withOpacity(0.6), width: 2),
                ),
                child: Center(
                  child: Text(
                    _userInitials,
                    style: GoogleFonts.dmSans(
                      fontSize: 24,
                      fontWeight: FontWeight.w700,
                      color: Colors.white,
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 16),

              Text(
                'Welcome back, $_userName',
                textAlign: TextAlign.center,
                style: GoogleFonts.dmSans(
                  fontSize: 21,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                ),
              ),
              if (_userPhone.isNotEmpty) ...[
                const SizedBox(height: 4),
                Text(
                  _userPhone,
                  style: GoogleFonts.dmMono(
                    fontSize: 12.5,
                    color: AppColors.t300,
                  ),
                ),
              ],
              const SizedBox(height: 6),
              Text(
                'Enter your 4-digit security PIN to unlock',
                style: GoogleFonts.dmSans(
                  fontSize: 13,
                  color: Colors.white.withOpacity(0.55),
                ),
              ),
              const SizedBox(height: 28),

              // 4 PIN Dots
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: List.generate(4, (index) {
                  final isFilled = index < _enteredPin.length;
                  return AnimatedContainer(
                    duration: const Duration(milliseconds: 150),
                    margin: const EdgeInsets.symmetric(horizontal: 10),
                    width: 18,
                    height: 18,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: isFilled ? AppColors.t400 : Colors.white.withOpacity(0.15),
                      border: Border.all(
                        color: isFilled ? AppColors.t300 : Colors.white.withOpacity(0.35),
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
                  style: GoogleFonts.dmSans(
                    fontSize: 12.5,
                    color: AppColors.e500,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],

              if (_isVerifying) ...[
                const SizedBox(height: 16),
                const SizedBox(
                  width: 22,
                  height: 22,
                  child: CircularProgressIndicator(
                    strokeWidth: 2.5,
                    valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                  ),
                ),
              ],

              const Spacer(),

              // Numeric Keypad
              _buildKeypad(),
              const SizedBox(height: 8),

              GestureDetector(
                onTap: _handleSwitchAccountOrLogout,
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 6.0),
                  child: Text(
                    'Forgot PIN or want to switch number? Verify with SIM OTP →',
                    style: GoogleFonts.dmSans(
                      fontSize: 12,
                      color: Colors.white.withOpacity(0.50),
                      decoration: TextDecoration.underline,
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildKeypad() {
    final rows = [
      ['1', '2', '3'],
      ['4', '5', '6'],
      ['7', '8', '9'],
      ['', '0', '⌫'],
    ];

    return Column(
      children: rows.map((row) {
        return Padding(
          padding: const EdgeInsets.only(bottom: 12.0),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
            children: row.map((key) {
              if (key.isEmpty) {
                return const SizedBox(width: 72, height: 58);
              }
              final isBack = key == '⌫';
              return Material(
                color: Colors.white.withOpacity(isBack ? 0.04 : 0.08),
                borderRadius: BorderRadius.circular(16),
                child: InkWell(
                  borderRadius: BorderRadius.circular(16),
                  onTap: () => isBack ? _onBackspace() : _onDigitPressed(key),
                  child: SizedBox(
                    width: 72,
                    height: 58,
                    child: Center(
                      child: isBack
                          ? const Icon(Icons.backspace_outlined, color: Colors.white70, size: 22)
                          : Text(
                              key,
                              style: GoogleFonts.dmMono(
                                fontSize: 22,
                                fontWeight: FontWeight.w600,
                                color: Colors.white,
                              ),
                            ),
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
