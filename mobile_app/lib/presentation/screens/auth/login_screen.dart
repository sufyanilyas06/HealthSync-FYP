import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../widgets/action_button.dart';
import '../dashboard/patient_dashboard_screen.dart';
import 'forgot_pin_screen.dart';
import 'otp_screen.dart';
import 'onboarding_screen.dart';

/// HealthSync Unified Patient Authentication Screen
/// Clearly separates:
///   1. Sign In (Returning patients: Phone/Email + 4-Digit PIN + Forgot PIN)
///   2. Sign Up (New patients: Phone + Email -> Real Server-Side Email OTP -> Profile -> 4-Digit PIN)
/// Prevents duplicate/overwrite conflicts and removes developer UI clutter.
class LoginScreen extends StatefulWidget {
  final bool startOnSignUp;

  const LoginScreen({
    super.key,
    this.startOnSignUp = false,
  });

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  late bool _isSignUpMode;

  // Sign In controllers
  final TextEditingController _signInIdentifierController = TextEditingController();
  final TextEditingController _signInPinController = TextEditingController();
  bool _obscurePin = true;

  // Sign Up controllers
  final TextEditingController _signUpPhoneController = TextEditingController();
  final TextEditingController _signUpEmailController = TextEditingController();

  bool _isLoading = false;
  String? _errorMessage;
  bool _suggestSwitchMode = false;

  // Hidden developer server-config easter egg (5 taps on logo)
  int _logoTapCount = 0;

  @override
  void initState() {
    super.initState();
    _isSignUpMode = widget.startOnSignUp;
    ApiClient.instance.markOnboardingSeen();
  }

  @override
  void dispose() {
    _signInIdentifierController.dispose();
    _signInPinController.dispose();
    _signUpPhoneController.dispose();
    _signUpEmailController.dispose();
    super.dispose();
  }

  void _onLogoTapped() {
    _logoTapCount++;
    if (_logoTapCount >= 5) {
      _logoTapCount = 0;
      _showServerConfigDialog();
    }
  }

  void _showServerConfigDialog() {
    final ipCtrl = TextEditingController(text: ApiClient.instance.currentBaseUrl);
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: AppColors.t900,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: Colors.white.withValues(alpha: 0.15)),
        ),
        title: Row(
          children: [
            const Icon(Icons.dns_rounded, color: AppColors.t400, size: 20),
            const SizedBox(width: 8),
            Text(
              'Developer Server URL',
              style: GoogleFonts.dmSans(
                color: Colors.white,
                fontWeight: FontWeight.w600,
                fontSize: 15,
              ),
            ),
          ],
        ),
        content: TextField(
          controller: ipCtrl,
          cursorColor: Colors.white,
          style: GoogleFonts.dmMono(color: Colors.white, fontSize: 13),
          decoration: InputDecoration(
            hintText: ApiClient.defaultBaseUrl,
            hintStyle: GoogleFonts.dmMono(color: Colors.white38),
            filled: true,
            fillColor: Colors.white.withValues(alpha: 0.08),
            contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            border: OutlineInputBorder(
              borderRadius: BorderRadius.circular(10),
              borderSide: BorderSide(color: Colors.white.withValues(alpha: 0.2)),
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: Text('Cancel', style: GoogleFonts.dmSans(color: Colors.white60)),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: AppColors.t600),
            onPressed: () async {
              final newUrl = ipCtrl.text.trim();
              if (newUrl.isNotEmpty) {
                await ApiClient.instance.updateBaseUrl(newUrl);
              }
              if (ctx.mounted) Navigator.pop(ctx);
            },
            child: Text('Save', style: GoogleFonts.dmSans(color: Colors.white)),
          ),
        ],
      ),
    );
  }

  String _parseApiError(Object e, {required String fallback}) {
    if (e is DioException) {
      final data = e.response?.data;
      if (data is Map && data['detail'] != null) {
        return data['detail'].toString();
      }
      if (e.type == DioExceptionType.connectionTimeout ||
          e.type == DioExceptionType.receiveTimeout) {
        return 'Server is waking up (cloud cold start). Please wait a few seconds and tap again.';
      }
      if (e.type == DioExceptionType.connectionError) {
        return 'Unable to reach HealthSync server. Please check your internet connection.';
      }
    }
    return fallback;
  }

  /// Returning Patient Sign In: Phone/Email + 4-Digit PIN (no OTP required!)
  Future<void> _handleSignIn() async {
    final identifier = _signInIdentifierController.text.trim();
    final pin = _signInPinController.text.trim();

    if (identifier.isEmpty) {
      setState(() {
        _errorMessage = 'Please enter your registered mobile number or email.';
        _suggestSwitchMode = false;
      });
      return;
    }
    if (pin.length < 4) {
      setState(() {
        _errorMessage = 'Please enter your 4-digit security PIN.';
        _suggestSwitchMode = false;
      });
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMessage = null;
      _suggestSwitchMode = false;
    });

    try {
      final response = await ApiClient.instance.post(
        '/api/auth/pin-login',
        data: {
          'identifier': identifier,
          'pin': pin,
        },
      );

      if (response.statusCode == 200 && response.data is Map) {
        final data = Map<String, dynamic>.from(response.data as Map);
        final profile = data['profile'] is Map
            ? Map<String, dynamic>.from(data['profile'] as Map)
            : null;
        final phone = profile?['contact_number']?.toString() ??
            (identifier.contains('@') ? '' : identifier);
        final email = profile?['email_address']?.toString() ??
            (identifier.contains('@') ? identifier : '');

        await ApiClient.instance.saveAuthSession(
          accessToken: data['jwt']?.toString() ?? '',
          refreshToken: data['refresh_token']?.toString() ?? '',
          userId: data['user_id']?.toString() ?? '',
          role: 'patient',
          fullName: data['full_name']?.toString() ?? 'Patient',
          phoneNumber: phone,
          email: email,
          pin: pin,
          profile: profile,
        );

        if (!mounted) return;
        setState(() => _isLoading = false);

        Navigator.pushAndRemoveUntil(
          context,
          MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
          (route) => false,
        );
        return;
      }
    } catch (e) {
      final isNotFound = e is DioException && e.response?.statusCode == 404;
      final msg = _parseApiError(
        e,
        fallback: 'Sign in failed. Please verify your credentials and try again.',
      );
      if (mounted) {
        setState(() {
          _isLoading = false;
          _errorMessage = msg;
          _suggestSwitchMode = isNotFound;
        });
      }
      return;
    }

    if (mounted) {
      setState(() {
        _isLoading = false;
        _errorMessage = 'Unexpected server response. Please try again.';
      });
    }
  }

  /// New Patient Sign Up: Validates Phone + Email -> Server sends Real Email OTP
  Future<void> _handleSignUpSendOtp() async {
    String rawDigits = _signUpPhoneController.text.replaceAll(RegExp(r'[^\d]'), '');
    if (rawDigits.startsWith('0')) {
      rawDigits = rawDigits.substring(1);
    } else if (rawDigits.startsWith('92') && rawDigits.length >= 12) {
      rawDigits = rawDigits.substring(2);
    }

    if (rawDigits.length != 10 || !rawDigits.startsWith('3')) {
      setState(() {
        _errorMessage = 'Please enter a valid 10-digit Pakistani mobile number (3XX XXX XXXX).';
        _suggestSwitchMode = false;
      });
      return;
    }

    final email = _signUpEmailController.text.trim().toLowerCase();
    final emailRegex = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');
    if (!emailRegex.hasMatch(email)) {
      setState(() {
        _errorMessage = 'Please enter a valid email address (e.g. name@gmail.com) to receive your OTP.';
        _suggestSwitchMode = false;
      });
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMessage = null;
      _suggestSwitchMode = false;
    });

    final normalizedPhone = '+92$rawDigits';

    try {
      final response = await ApiClient.instance.post(
        '/api/auth/send-otp',
        data: {
          'phone_number': normalizedPhone,
          'email': email,
          'purpose': 'signup',
        },
      );

      if (response.statusCode == 200 && response.data is Map) {
        final data = Map<String, dynamic>.from(response.data as Map);
        final maskedEmail = data['masked_email']?.toString() ?? email;

        if (!mounted) return;
        setState(() => _isLoading = false);

        Navigator.push(
          context,
          MaterialPageRoute(
            builder: (_) => OtpScreen(
              phoneNumber: normalizedPhone,
              email: email,
              maskedEmail: maskedEmail,
              purpose: 'signup',
            ),
          ),
        );
        return;
      }
    } catch (e) {
      final isConflict = e is DioException && e.response?.statusCode == 409;
      final msg = _parseApiError(
        e,
        fallback: 'Unable to send verification email right now. Please try again.',
      );
      if (mounted) {
        setState(() {
          _isLoading = false;
          _errorMessage = msg;
          _suggestSwitchMode = isConflict;
        });
      }
      return;
    }

    if (mounted) {
      setState(() {
        _isLoading = false;
        _errorMessage = 'Could not send verification code. Please try again.';
      });
    }
  }

  void _switchMode(bool toSignUp) {
    setState(() {
      if (!toSignUp && _signUpPhoneController.text.trim().isNotEmpty &&
          _signInIdentifierController.text.trim().isEmpty) {
        _signInIdentifierController.text = '+92${_signUpPhoneController.text.replaceAll(RegExp(r'[^\d]'), '').replaceFirst(RegExp(r'^0'), '')}';
      }
      _isSignUpMode = toSignUp;
      _errorMessage = null;
      _suggestSwitchMode = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.t900,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 28.0),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                // Official HealthSync Brand Logo (5-tap opens hidden dev server URL config)
                GestureDetector(
                  onTap: _onLogoTapped,
                  child: Container(
                    width: 82,
                    height: 82,
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(22),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withValues(alpha: 0.22),
                          blurRadius: 16,
                          offset: const Offset(0, 6),
                        ),
                      ],
                    ),
                    child: Image.asset(
                      'assets/images/healthsync_mark.png',
                      fit: BoxFit.contain,
                    ),
                  ),
                ),
                const SizedBox(height: 16),

                Text(
                  'HealthSync',
                  style: GoogleFonts.dmSans(
                    fontSize: 26,
                    fontWeight: FontWeight.w700,
                    color: Colors.white,
                    letterSpacing: -0.5,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'Your personal health record, secured',
                  style: GoogleFonts.dmSans(
                    fontSize: 13,
                    color: Colors.white.withValues(alpha: 0.58),
                  ),
                ),
                const SizedBox(height: 24),

                // Sign In / Sign Up Mode Switcher
                Container(
                  padding: const EdgeInsets.all(4),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.08),
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: Colors.white.withValues(alpha: 0.12)),
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        child: GestureDetector(
                          onTap: () => _switchMode(false),
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 180),
                            padding: const EdgeInsets.symmetric(vertical: 11),
                            decoration: BoxDecoration(
                              color: !_isSignUpMode ? AppColors.t600 : Colors.transparent,
                              borderRadius: BorderRadius.circular(10),
                            ),
                            child: Text(
                              'Sign In',
                              textAlign: TextAlign.center,
                              style: GoogleFonts.dmSans(
                                fontSize: 13.5,
                                fontWeight: FontWeight.w700,
                                color: !_isSignUpMode ? Colors.white : Colors.white60,
                              ),
                            ),
                          ),
                        ),
                      ),
                      Expanded(
                        child: GestureDetector(
                          onTap: () => _switchMode(true),
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 180),
                            padding: const EdgeInsets.symmetric(vertical: 11),
                            decoration: BoxDecoration(
                              color: _isSignUpMode ? AppColors.t600 : Colors.transparent,
                              borderRadius: BorderRadius.circular(10),
                            ),
                            child: Text(
                              'Sign Up',
                              textAlign: TextAlign.center,
                              style: GoogleFonts.dmSans(
                                fontSize: 13.5,
                                fontWeight: FontWeight.w700,
                                color: _isSignUpMode ? Colors.white : Colors.white60,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 18),

                // Main Auth Card
                Container(
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.06),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: Colors.white.withValues(alpha: 0.12)),
                  ),
                  child: _isSignUpMode ? _buildSignUpForm() : _buildSignInForm(),
                ),
                const SizedBox(height: 16),

                // Security Notice Card
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.05),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: Colors.white.withValues(alpha: 0.08)),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.verified_user_outlined, color: AppColors.t300, size: 18),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          'End-to-end protected · Real email OTP verification, 4-digit PIN lock & biometric unlock.',
                          style: GoogleFonts.dmSans(
                            fontSize: 11.5,
                            color: Colors.white.withValues(alpha: 0.65),
                            height: 1.4,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 14),

                TextButton(
                  onPressed: () {
                    Navigator.pushReplacement(
                      context,
                      MaterialPageRoute(builder: (_) => const OnboardingScreen()),
                    );
                  },
                  child: Text(
                    'View app overview',
                    style: GoogleFonts.dmSans(
                      fontSize: 12,
                      color: Colors.white.withValues(alpha: 0.45),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildSignInForm() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'Welcome back',
          style: GoogleFonts.dmSans(
            fontSize: 17,
            fontWeight: FontWeight.w700,
            color: Colors.white,
          ),
        ),
        const SizedBox(height: 4),
        Text(
          'Sign in with your registered mobile number or email and your 4-digit PIN.',
          style: GoogleFonts.dmSans(
            fontSize: 12,
            color: Colors.white.withValues(alpha: 0.6),
            height: 1.4,
          ),
        ),
        const SizedBox(height: 18),

        _buildFieldLabel('Mobile Number or Email'),
        const SizedBox(height: 6),
        Container(
          height: 48,
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.08),
            borderRadius: BorderRadius.circular(10),
            border: Border.all(color: Colors.white.withValues(alpha: 0.22)),
          ),
          child: TextField(
            controller: _signInIdentifierController,
            keyboardType: TextInputType.emailAddress,
            cursorColor: Colors.white,
            style: GoogleFonts.dmSans(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w500),
            decoration: InputDecoration(
              filled: false,
              fillColor: Colors.transparent,
              prefixIcon: const Icon(Icons.phone_android_rounded, color: Colors.white70, size: 18),
              hintText: '03XX XXXXXXX or you@gmail.com',
              hintStyle: GoogleFonts.dmSans(color: Colors.white54, fontSize: 13),
              border: InputBorder.none,
              enabledBorder: InputBorder.none,
              focusedBorder: InputBorder.none,
              errorBorder: InputBorder.none,
              focusedErrorBorder: InputBorder.none,
              contentPadding: const EdgeInsets.symmetric(vertical: 13),
            ),
          ),
        ),
        const SizedBox(height: 14),

        _buildFieldLabel('4-Digit Security PIN'),
        const SizedBox(height: 6),
        Container(
          height: 48,
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.08),
            borderRadius: BorderRadius.circular(10),
            border: Border.all(color: Colors.white.withValues(alpha: 0.22)),
          ),
          child: TextField(
            controller: _signInPinController,
            keyboardType: TextInputType.number,
            obscureText: _obscurePin,
            maxLength: 6,
            inputFormatters: [FilteringTextInputFormatter.digitsOnly],
            cursorColor: Colors.white,
            style: GoogleFonts.dmMono(
              color: Colors.white,
              fontSize: 16,
              fontWeight: FontWeight.w600,
              letterSpacing: 4,
            ),
            decoration: InputDecoration(
              filled: false,
              fillColor: Colors.transparent,
              counterText: '',
              prefixIcon: const Icon(Icons.lock_outline_rounded, color: Colors.white70, size: 18),
              suffixIcon: IconButton(
                icon: Icon(
                  _obscurePin ? Icons.visibility_off_outlined : Icons.visibility_outlined,
                  color: Colors.white70,
                  size: 18,
                ),
                onPressed: () => setState(() => _obscurePin = !_obscurePin),
              ),
              hintText: '••••',
              hintStyle: GoogleFonts.dmMono(color: Colors.white54, fontSize: 16),
              border: InputBorder.none,
              enabledBorder: InputBorder.none,
              focusedBorder: InputBorder.none,
              errorBorder: InputBorder.none,
              focusedErrorBorder: InputBorder.none,
              contentPadding: const EdgeInsets.symmetric(vertical: 13),
            ),
          ),
        ),
        const SizedBox(height: 6),

        Align(
          alignment: Alignment.centerRight,
          child: TextButton(
            onPressed: () {
              Navigator.push(
                context,
                MaterialPageRoute(
                  builder: (_) => ForgotPinScreen(
                    initialIdentifier: _signInIdentifierController.text.trim(),
                  ),
                ),
              );
            },
            style: TextButton.styleFrom(
              padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
              minimumSize: Size.zero,
              tapTargetSize: MaterialTapTargetSize.shrinkWrap,
            ),
            child: Text(
              'Forgot PIN? Reset via Email OTP',
              style: GoogleFonts.dmSans(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: AppColors.t300,
              ),
            ),
          ),
        ),

        if (_errorMessage != null) ...[
          const SizedBox(height: 10),
          _buildErrorBox(
            _errorMessage!,
            actionLabel: _suggestSwitchMode ? 'Switch to Sign Up →' : null,
            onAction: _suggestSwitchMode ? () => _switchMode(true) : null,
          ),
        ],
        const SizedBox(height: 16),

        ActionButton(
          label: 'Sign In →',
          isLoading: _isLoading,
          onPressed: _handleSignIn,
        ),
      ],
    );
  }

  Widget _buildSignUpForm() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'Create your patient account',
          style: GoogleFonts.dmSans(
            fontSize: 17,
            fontWeight: FontWeight.w700,
            color: Colors.white,
          ),
        ),
        const SizedBox(height: 4),
        Text(
          'Enter your Pakistani mobile number and email address. We will send a real 6-digit verification code to your email.',
          style: GoogleFonts.dmSans(
            fontSize: 12,
            color: Colors.white.withValues(alpha: 0.6),
            height: 1.4,
          ),
        ),
        const SizedBox(height: 18),

        _buildFieldLabel('Pakistani Mobile Number *'),
        const SizedBox(height: 6),
        Container(
          height: 48,
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.08),
            borderRadius: BorderRadius.circular(10),
            border: Border.all(color: Colors.white.withValues(alpha: 0.22)),
          ),
          child: Row(
            children: [
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12),
                decoration: BoxDecoration(
                  border: Border(
                    right: BorderSide(color: Colors.white.withValues(alpha: 0.16)),
                  ),
                ),
                child: Text(
                  '+92',
                  style: GoogleFonts.dmMono(
                    color: AppColors.t200,
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
              Expanded(
                child: TextField(
                  controller: _signUpPhoneController,
                  keyboardType: TextInputType.phone,
                  cursorColor: Colors.white,
                  style: GoogleFonts.dmMono(color: Colors.white, fontSize: 14.5, fontWeight: FontWeight.w500),
                  decoration: InputDecoration(
                    filled: false,
                    fillColor: Colors.transparent,
                    hintText: '300 1234567',
                    hintStyle: GoogleFonts.dmMono(color: Colors.white54, fontSize: 14),
                    border: InputBorder.none,
                    enabledBorder: InputBorder.none,
                    focusedBorder: InputBorder.none,
                    errorBorder: InputBorder.none,
                    focusedErrorBorder: InputBorder.none,
                    contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 13),
                  ),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 14),

        _buildFieldLabel('Email Address (for real OTP & PIN recovery) *'),
        const SizedBox(height: 6),
        Container(
          height: 48,
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.08),
            borderRadius: BorderRadius.circular(10),
            border: Border.all(color: Colors.white.withValues(alpha: 0.22)),
          ),
          child: TextField(
            controller: _signUpEmailController,
            keyboardType: TextInputType.emailAddress,
            cursorColor: Colors.white,
            style: GoogleFonts.dmSans(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w500),
            decoration: InputDecoration(
              filled: false,
              fillColor: Colors.transparent,
              prefixIcon: const Icon(Icons.email_outlined, color: Colors.white70, size: 18),
              hintText: 'you@gmail.com',
              hintStyle: GoogleFonts.dmSans(color: Colors.white54, fontSize: 13.5),
              border: InputBorder.none,
              enabledBorder: InputBorder.none,
              focusedBorder: InputBorder.none,
              errorBorder: InputBorder.none,
              focusedErrorBorder: InputBorder.none,
              contentPadding: const EdgeInsets.symmetric(vertical: 13),
            ),
          ),
        ),

        if (_errorMessage != null) ...[
          const SizedBox(height: 12),
          _buildErrorBox(
            _errorMessage!,
            actionLabel: _suggestSwitchMode ? 'Switch to Sign In →' : null,
            onAction: _suggestSwitchMode ? () => _switchMode(false) : null,
          ),
        ],
        const SizedBox(height: 18),

        ActionButton(
          label: 'Send Email Verification Code →',
          isLoading: _isLoading,
          onPressed: _handleSignUpSendOtp,
        ),
      ],
    );
  }

  Widget _buildFieldLabel(String text) {
    return Text(
      text,
      style: GoogleFonts.dmSans(
        fontSize: 12,
        fontWeight: FontWeight.w500,
        color: Colors.white.withValues(alpha: 0.78),
      ),
    );
  }

  Widget _buildErrorBox(String message, {String? actionLabel, VoidCallback? onAction}) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: AppColors.e500.withValues(alpha: 0.18),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: AppColors.e500.withValues(alpha: 0.45)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            message,
            style: GoogleFonts.dmSans(
              fontSize: 12,
              color: Colors.white,
              height: 1.4,
            ),
          ),
          if (actionLabel != null && onAction != null) ...[
            const SizedBox(height: 8),
            GestureDetector(
              onTap: onAction,
              child: Text(
                actionLabel,
                style: GoogleFonts.dmSans(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w700,
                  color: AppColors.t200,
                  decoration: TextDecoration.underline,
                  decorationColor: AppColors.t200,
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
