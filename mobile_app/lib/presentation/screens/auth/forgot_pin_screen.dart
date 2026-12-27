import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../widgets/action_button.dart';
import 'otp_screen.dart';

/// HealthSync Forgot PIN Recovery Screen
/// Accessible from both PinLockScreen and LoginScreen (Sign In tab).
/// Sends a real 6-digit Email OTP to the user's registered email so they can
/// set a new 4-digit PIN without losing any reports or medical history.
class ForgotPinScreen extends StatefulWidget {
  final String? initialIdentifier;

  const ForgotPinScreen({
    super.key,
    this.initialIdentifier,
  });

  @override
  State<ForgotPinScreen> createState() => _ForgotPinScreenState();
}

class _ForgotPinScreenState extends State<ForgotPinScreen> {
  late final TextEditingController _identifierController;
  final TextEditingController _recoveryEmailController = TextEditingController();
  bool _needsLegacyEmail = false;
  bool _isLoading = false;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    _identifierController = TextEditingController(text: widget.initialIdentifier ?? '');
  }

  @override
  void dispose() {
    _identifierController.dispose();
    _recoveryEmailController.dispose();
    super.dispose();
  }

  String _extractErrorMessage(Object e) {
    if (e is DioException) {
      final data = e.response?.data;
      if (data is Map && data['detail'] != null) {
        return data['detail'].toString();
      }
      if (e.type == DioExceptionType.connectionTimeout ||
          e.type == DioExceptionType.receiveTimeout) {
        return 'Server is waking up. Please tap Send Reset Code again in a few seconds.';
      }
      if (e.type == DioExceptionType.connectionError) {
        return 'No internet connection. Please check your Wi-Fi or mobile data.';
      }
    }
    return 'Unable to send PIN reset code right now. Please try again.';
  }

  Future<void> _handleSendResetOtp() async {
    final identifier = _identifierController.text.trim();
    if (identifier.isEmpty) {
      setState(() {
        _errorMessage = 'Please enter your registered mobile number or email address.';
      });
      return;
    }

    final recoveryEmail = _recoveryEmailController.text.trim();
    if (_needsLegacyEmail && (!recoveryEmail.contains('@') || !recoveryEmail.contains('.'))) {
      setState(() {
        _errorMessage = 'Please enter a valid email address to receive your reset code.';
      });
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      final payload = <String, dynamic>{
        'identifier': identifier,
        'purpose': 'reset_pin',
        if (recoveryEmail.isNotEmpty) 'email': recoveryEmail,
      };

      final response = await ApiClient.instance.post(
        '/api/auth/send-otp',
        data: payload,
      );

      if (response.statusCode == 200 && response.data is Map) {
        final data = Map<String, dynamic>.from(response.data as Map);
        final phone = data['phone_number']?.toString() ?? identifier;
        final maskedEmail = data['masked_email']?.toString() ?? 'your registered email';

        if (!mounted) return;
        setState(() => _isLoading = false);

        Navigator.push(
          context,
          MaterialPageRoute(
            builder: (_) => OtpScreen(
              phoneNumber: phone,
              email: recoveryEmail.isNotEmpty ? recoveryEmail : null,
              maskedEmail: maskedEmail,
              purpose: 'reset_pin',
            ),
          ),
        );
        return;
      }
    } catch (e) {
      final msg = _extractErrorMessage(e);
      if (mounted) {
        setState(() {
          _isLoading = false;
          if (msg.toLowerCase().contains('legacy account')) {
            _needsLegacyEmail = true;
          }
          _errorMessage = msg;
        });
      }
      return;
    }

    if (mounted) {
      setState(() {
        _isLoading = false;
        _errorMessage = 'Could not send reset code. Please try again.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.t900,
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 24.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              GestureDetector(
                onTap: () => Navigator.pop(context),
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 8.0),
                  child: Text(
                    '← Back',
                    style: GoogleFonts.dmSans(
                      fontSize: 13.5,
                      fontWeight: FontWeight.w500,
                      color: Colors.white.withValues(alpha: 0.7),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 24),

              Container(
                width: 60,
                height: 60,
                decoration: BoxDecoration(
                  color: AppColors.t600.withValues(alpha: 0.35),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: AppColors.t400.withValues(alpha: 0.4)),
                ),
                child: const Icon(Icons.lock_reset_rounded, color: Colors.white, size: 30),
              ),
              const SizedBox(height: 20),

              Text(
                'Forgot your 4-digit PIN?',
                style: GoogleFonts.dmSans(
                  fontSize: 23,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                  letterSpacing: -0.3,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                'Enter your registered phone number or email. We will send a real 6-digit reset code to your verified email — your medical history and reports stay completely safe.',
                style: GoogleFonts.dmSans(
                  fontSize: 13,
                  color: Colors.white.withValues(alpha: 0.65),
                  height: 1.5,
                ),
              ),
              const SizedBox(height: 26),

              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.06),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: Colors.white.withValues(alpha: 0.12)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Registered Phone Number or Email',
                      style: GoogleFonts.dmSans(
                        fontSize: 12,
                        fontWeight: FontWeight.w500,
                        color: Colors.white.withValues(alpha: 0.78),
                      ),
                    ),
                    const SizedBox(height: 8),
                    Container(
                      height: 48,
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.08),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: Colors.white.withValues(alpha: 0.22)),
                      ),
                      child: TextField(
                        controller: _identifierController,
                        keyboardType: TextInputType.emailAddress,
                        cursorColor: Colors.white,
                        style: GoogleFonts.dmSans(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w500),
                        decoration: InputDecoration(
                          filled: false,
                          fillColor: Colors.transparent,
                          prefixIcon: const Icon(Icons.person_search_outlined, color: Colors.white70, size: 19),
                          hintText: '+92 300 1234567 or you@gmail.com',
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

                    if (_needsLegacyEmail) ...[
                      const SizedBox(height: 16),
                      Text(
                        'Your Email Address (for receiving OTP)',
                        style: GoogleFonts.dmSans(
                          fontSize: 12,
                          fontWeight: FontWeight.w500,
                          color: AppColors.t200,
                        ),
                      ),
                      const SizedBox(height: 8),
                      Container(
                        height: 48,
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.08),
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: AppColors.t400.withValues(alpha: 0.6)),
                        ),
                        child: TextField(
                          controller: _recoveryEmailController,
                          keyboardType: TextInputType.emailAddress,
                          cursorColor: Colors.white,
                          style: GoogleFonts.dmSans(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w500),
                          decoration: InputDecoration(
                            filled: false,
                            fillColor: Colors.transparent,
                            prefixIcon: const Icon(Icons.email_outlined, color: Colors.white70, size: 19),
                            hintText: 'you@gmail.com',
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
                    ],

                    if (_errorMessage != null) ...[
                      const SizedBox(height: 12),
                      Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: AppColors.e500.withValues(alpha: 0.16),
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(color: AppColors.e500.withValues(alpha: 0.4)),
                        ),
                        child: Text(
                          _errorMessage!,
                          style: GoogleFonts.dmSans(
                            fontSize: 12,
                            color: Colors.white,
                            height: 1.4,
                          ),
                        ),
                      ),
                    ],
                    const SizedBox(height: 18),

                    ActionButton(
                      label: 'Send 6-Digit Reset Code →',
                      isLoading: _isLoading,
                      onPressed: _handleSendResetOtp,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
