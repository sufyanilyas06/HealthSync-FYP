import 'dart:async';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../widgets/action_button.dart';
import 'complete_profile_screen.dart';
import 'pin_setup_screen.dart';

/// HealthSync Real Server-Side Email OTP Verification Screen
/// Verifies the 6-digit code dispatched by the HealthSync backend to the user's email.
/// Supports both:
///   - purpose == 'signup' -> routes to CompleteProfileScreen with signed signup_token
///   - purpose == 'reset_pin' -> routes to PinSetupScreen with signed reset_token
class OtpScreen extends StatefulWidget {
  final String phoneNumber;
  final String? email;
  final String maskedEmail;
  final String purpose; // 'signup' | 'reset_pin'

  const OtpScreen({
    super.key,
    required this.phoneNumber,
    this.email,
    required this.maskedEmail,
    this.purpose = 'signup',
  });

  @override
  State<OtpScreen> createState() => _OtpScreenState();
}

class _OtpScreenState extends State<OtpScreen> {
  static const int _otpLength = 6;
  final List<TextEditingController> _controllers = List.generate(
    _otpLength,
    (_) => TextEditingController(),
  );
  final List<FocusNode> _focusNodes = List.generate(
    _otpLength,
    (_) => FocusNode(),
  );

  int _resendSeconds = 45;
  Timer? _countdownTimer;
  bool _isVerifying = false;
  bool _isResending = false;
  String? _errorMessage;
  late String _displayMaskedEmail;

  @override
  void initState() {
    super.initState();
    _displayMaskedEmail = widget.maskedEmail;
    _startCountdown();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        _focusNodes[0].requestFocus();
      }
    });
  }

  void _startCountdown() {
    _countdownTimer?.cancel();
    setState(() {
      _resendSeconds = 45;
    });

    _countdownTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      if (_resendSeconds > 0) {
        setState(() => _resendSeconds--);
      } else {
        timer.cancel();
      }
    });
  }

  String _extractApiError(Object e, String fallback) {
    if (e is DioException) {
      final data = e.response?.data;
      if (data is Map && data['detail'] != null) {
        return data['detail'].toString();
      }
      if (e.type == DioExceptionType.connectionTimeout ||
          e.type == DioExceptionType.receiveTimeout) {
        return 'Connection timed out. Please try again.';
      }
      if (e.type == DioExceptionType.connectionError) {
        return 'No internet connection. Please check your network.';
      }
    }
    return fallback;
  }

  Future<void> _handleResendOtp() async {
    if (_resendSeconds > 0 || _isResending) return;

    setState(() {
      _isResending = true;
      _errorMessage = null;
      for (final c in _controllers) {
        c.clear();
      }
    });

    try {
      final payload = <String, dynamic>{
        'phone_number': widget.phoneNumber,
        'purpose': widget.purpose,
        if (widget.purpose == 'reset_pin') 'identifier': widget.phoneNumber,
        if (widget.email != null && widget.email!.isNotEmpty) 'email': widget.email,
      };
      final response = await ApiClient.instance.post('/api/auth/send-otp', data: payload);
      if (response.statusCode == 200 && response.data is Map) {
        final data = Map<String, dynamic>.from(response.data as Map);
        if (mounted) {
          setState(() {
            _displayMaskedEmail = data['masked_email']?.toString() ?? _displayMaskedEmail;
            _isResending = false;
          });
          _startCountdown();
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              backgroundColor: AppColors.t600,
              content: Text('New 6-digit code sent to $_displayMaskedEmail'),
            ),
          );
        }
        return;
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _isResending = false;
          _errorMessage = _extractApiError(e, 'Unable to resend verification code.');
        });
      }
      return;
    }

    if (mounted) {
      setState(() => _isResending = false);
    }
  }

  String get _currentOtp => _controllers.map((c) => c.text.trim()).join();

  void _onBoxChanged(int index, String value) {
    final digitsOnly = value.replaceAll(RegExp(r'[^\d]'), '');
    if (digitsOnly.length > 1) {
      // Handle full 6-digit clipboard paste cleanly
      for (int i = 0; i < _otpLength; i++) {
        _controllers[i].text = i < digitsOnly.length ? digitsOnly[i] : '';
      }
      final nextIdx = digitsOnly.length.clamp(0, _otpLength - 1);
      _focusNodes[nextIdx].requestFocus();
      if (digitsOnly.length >= _otpLength) {
        _handleVerify();
      }
      return;
    }

    if (digitsOnly.isNotEmpty) {
      _controllers[index].text = digitsOnly;
      _controllers[index].selection = const TextSelection.collapsed(offset: 1);
      if (index < _otpLength - 1) {
        _focusNodes[index + 1].requestFocus();
      } else {
        _focusNodes[index].unfocus();
        if (_currentOtp.length == _otpLength) {
          _handleVerify();
        }
      }
    } else if (index > 0) {
      _focusNodes[index - 1].requestFocus();
    }
  }

  Future<void> _handleVerify() async {
    final code = _currentOtp;
    if (code.length < _otpLength) {
      setState(() {
        _errorMessage = 'Please enter all 6 digits sent to $_displayMaskedEmail.';
      });
      return;
    }

    setState(() {
      _isVerifying = true;
      _errorMessage = null;
    });

    try {
      final response = await ApiClient.instance.post(
        '/api/auth/verify-otp',
        data: {
          'phone_number': widget.phoneNumber,
          'otp_code': code,
          'purpose': widget.purpose,
        },
      );

      if (response.statusCode == 200 && response.data is Map) {
        final data = Map<String, dynamic>.from(response.data as Map);
        final actionToken = data['action_token']?.toString() ?? '';
        final verifiedEmail = data['email']?.toString() ?? widget.email ?? '';

        if (!mounted) return;
        setState(() => _isVerifying = false);

        if (widget.purpose == 'reset_pin') {
          Navigator.pushReplacement(
            context,
            MaterialPageRoute(
              builder: (_) => PinSetupScreen(
                phoneNumber: widget.phoneNumber,
                email: verifiedEmail,
                isResettingPin: true,
                resetToken: actionToken,
              ),
            ),
          );
        } else {
          Navigator.pushReplacement(
            context,
            MaterialPageRoute(
              builder: (_) => CompleteProfileScreen(
                phoneNumber: widget.phoneNumber,
                email: verifiedEmail,
                signupToken: actionToken,
              ),
            ),
          );
        }
        return;
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _isVerifying = false;
          _errorMessage = _extractApiError(
            e,
            'Invalid or expired code. Please check your email and try again.',
          );
        });
      }
      return;
    }

    if (mounted) {
      setState(() {
        _isVerifying = false;
        _errorMessage = 'Verification failed. Please try again.';
      });
    }
  }

  @override
  void dispose() {
    _countdownTimer?.cancel();
    for (final c in _controllers) {
      c.dispose();
    }
    for (final f in _focusNodes) {
      f.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isReset = widget.purpose == 'reset_pin';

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
              const SizedBox(height: 22),

              Container(
                width: 60,
                height: 60,
                decoration: BoxDecoration(
                  color: AppColors.t600.withValues(alpha: 0.35),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: AppColors.t400.withValues(alpha: 0.4)),
                ),
                child: const Icon(Icons.mark_email_read_outlined, color: Colors.white, size: 30),
              ),
              const SizedBox(height: 18),

              Text(
                isReset ? 'Verify PIN Reset Code' : 'Check your email',
                style: GoogleFonts.dmSans(
                  fontSize: 23,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                  letterSpacing: -0.3,
                ),
              ),
              const SizedBox(height: 6),
              RichText(
                text: TextSpan(
                  style: GoogleFonts.dmSans(
                    fontSize: 13,
                    color: Colors.white.withValues(alpha: 0.68),
                    height: 1.5,
                  ),
                  children: [
                    const TextSpan(text: 'We sent a 6-digit verification code to '),
                    TextSpan(
                      text: _displayMaskedEmail,
                      style: const TextStyle(color: AppColors.t200, fontWeight: FontWeight.w700),
                    ),
                    const TextSpan(text: '. Enter it below to continue (valid for 5 minutes).'),
                  ],
                ),
              ),
              const SizedBox(height: 26),

              // 6-Digit OTP Input Boxes
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: List.generate(_otpLength, (i) {
                  return SizedBox(
                    width: 46,
                    height: 54,
                    child: TextField(
                      controller: _controllers[i],
                      focusNode: _focusNodes[i],
                      keyboardType: TextInputType.number,
                      textAlign: TextAlign.center,
                      maxLength: 6,
                      inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                      cursorColor: Colors.white,
                      style: GoogleFonts.dmMono(
                        fontSize: 21,
                        fontWeight: FontWeight.w700,
                        color: Colors.white,
                      ),
                      decoration: InputDecoration(
                        counterText: '',
                        filled: true,
                        fillColor: Colors.white.withValues(alpha: 0.09),
                        contentPadding: const EdgeInsets.symmetric(vertical: 12),
                        enabledBorder: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(12),
                          borderSide: BorderSide(color: Colors.white.withValues(alpha: 0.22)),
                        ),
                        focusedBorder: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(12),
                          borderSide: const BorderSide(color: AppColors.t300, width: 1.8),
                        ),
                      ),
                      onChanged: (v) => _onBoxChanged(i, v),
                    ),
                  );
                }),
              ),
              const SizedBox(height: 16),

              // Spam folder tip
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.05),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: Colors.white.withValues(alpha: 0.1)),
                ),
                child: Row(
                  children: [
                    const Icon(Icons.info_outline_rounded, size: 16, color: AppColors.t300),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Do not see the email? Check your Spam or Junk folder.',
                        style: GoogleFonts.dmSans(
                          fontSize: 11.5,
                          color: Colors.white.withValues(alpha: 0.65),
                        ),
                      ),
                    ),
                  ],
                ),
              ),

              if (_errorMessage != null) ...[
                const SizedBox(height: 14),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: AppColors.e500.withValues(alpha: 0.18),
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: AppColors.e500.withValues(alpha: 0.45)),
                  ),
                  child: Text(
                    _errorMessage!,
                    style: GoogleFonts.dmSans(fontSize: 12, color: Colors.white, height: 1.4),
                  ),
                ),
              ],
              const SizedBox(height: 22),

              ActionButton(
                label: isReset ? 'Verify & Set New PIN →' : 'Verify & Continue →',
                isLoading: _isVerifying,
                onPressed: _handleVerify,
              ),
              const SizedBox(height: 16),

              Center(
                child: _resendSeconds > 0
                    ? Text(
                        'Resend code in 0:${_resendSeconds.toString().padLeft(2, '0')}',
                        style: GoogleFonts.dmMono(
                          fontSize: 12.5,
                          color: Colors.white.withValues(alpha: 0.55),
                        ),
                      )
                    : TextButton(
                        onPressed: _isResending ? null : _handleResendOtp,
                        child: Text(
                          _isResending ? 'Sending new code...' : 'Resend Verification Code',
                          style: GoogleFonts.dmSans(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: AppColors.t300,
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
}
