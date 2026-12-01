import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../../core/services/sms_otp_service.dart';
import '../../widgets/action_button.dart';
import 'complete_profile_screen.dart';
import 'pin_setup_screen.dart';

/// HealthSync 6-Digit SIM OTP Verification Screen
/// Verifies the 6-digit OTP code dispatched to the user's SIM card.
/// First-time users proceed to CompleteProfileScreen -> PinSetupScreen.
/// Returning users proceed to PinSetupScreen to lock in their 4-digit PIN.
class OtpScreen extends StatefulWidget {
  final String phoneNumber;
  final String? expectedOtp;
  final bool simDispatched;

  const OtpScreen({
    super.key,
    required this.phoneNumber,
    this.expectedOtp,
    this.simDispatched = false,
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
  String? _errorMessage;
  late String _activeExpectedOtp;
  late bool _simSent;

  @override
  void initState() {
    super.initState();
    _activeExpectedOtp = widget.expectedOtp ?? SmsOtpService.lastDispatchedOtp ?? '';
    _simSent = widget.simDispatched;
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
      if (_resendSeconds > 0) {
        setState(() {
          _resendSeconds--;
        });
      } else {
        timer.cancel();
      }
    });
  }

  Future<void> _handleResendOtp() async {
    _startCountdown();
    setState(() {
      _errorMessage = null;
      for (final c in _controllers) {
        c.clear();
      }
    });

    String newOtp = SmsOtpService.generateSixDigitOtp();
    String? customSms;
    try {
      final response = await ApiClient.instance.post(
        '/api/auth/send-otp',
        data: {'phone_number': widget.phoneNumber},
      );
      if (response.statusCode == 200 && response.data != null) {
        newOtp = response.data['otp_code']?.toString() ?? newOtp;
        customSms = response.data['sms_message']?.toString();
      }
    } catch (_) {}

    final res = await SmsOtpService.dispatchOtpToSim(
      phoneNumber: widget.phoneNumber,
      otpCode: newOtp,
      customMessage: customSms,
    );

    if (mounted) {
      setState(() {
        _activeExpectedOtp = newOtp;
        _simSent = res['sim_sent'] == true;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          backgroundColor: AppColors.t600,
          content: Text('New 6-digit OTP dispatched to ${widget.phoneNumber}'),
        ),
      );
    }
  }

  void _autoFillOtp() {
    if (_activeExpectedOtp.length == 6) {
      for (int i = 0; i < 6; i++) {
        _controllers[i].text = _activeExpectedOtp[i];
      }
      setState(() {});
      _handleVerify();
    }
  }

  String get _currentOtp => _controllers.map((c) => c.text).join();

  Future<void> _handleVerify() async {
    final code = _currentOtp.trim();
    if (code.length < _otpLength) {
      setState(() {
        _errorMessage = 'Please enter all 6 digits of the OTP sent to your SIM.';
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
        },
      );

      if (response.statusCode == 200 && response.data != null) {
        final data = response.data;
        final isNewUser = data['is_new_user'] == true;

        if (!mounted) return;
        setState(() => _isVerifying = false);

        if (isNewUser) {
          Navigator.pushReplacement(
            context,
            MaterialPageRoute(
              builder: (_) => CompleteProfileScreen(phoneNumber: widget.phoneNumber),
            ),
          );
        } else {
          Navigator.pushReplacement(
            context,
            MaterialPageRoute(
              builder: (_) => PinSetupScreen(
                phoneNumber: widget.phoneNumber,
                isNewRegistration: false,
                existingAuthData: Map<String, dynamic>.from(data),
              ),
            ),
          );
        }
        return;
      }
    } catch (e) {
      final errStr = e.toString();
      if (errStr.contains('401') || errStr.contains('Invalid OTP')) {
        if (mounted) {
          setState(() {
            _isVerifying = false;
            _errorMessage = 'Invalid OTP code. Please check the SMS on your SIM and try again.';
          });
        }
        return;
      }

      // Offline fallback: validate against locally dispatched SIM OTP
      if (_activeExpectedOtp.isNotEmpty && code != _activeExpectedOtp) {
        if (mounted) {
          setState(() {
            _isVerifying = false;
            _errorMessage = 'Invalid OTP code. Please enter the 6-digit code sent to your SIM.';
          });
        }
        return;
      }

      if (!mounted) return;
      setState(() => _isVerifying = false);

      // Navigate to CompleteProfileScreen in offline mode
      Navigator.pushReplacement(
        context,
        MaterialPageRoute(
          builder: (_) => CompleteProfileScreen(phoneNumber: widget.phoneNumber),
        ),
      );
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
    return Scaffold(
      backgroundColor: AppColors.t900,
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 28.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Back Button
              GestureDetector(
                onTap: () => Navigator.pop(context),
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 8.0),
                  child: Text(
                    '← Change Phone Number',
                    style: GoogleFonts.dmSans(
                      fontSize: 13,
                      fontWeight: FontWeight.w500,
                      color: Colors.white.withOpacity(0.65),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 18),

              // SIM Dispatch Status Pill
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                decoration: BoxDecoration(
                  color: AppColors.t600.withOpacity(0.28),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: AppColors.t400.withOpacity(0.4)),
                ),
                child: Row(
                  children: [
                    Icon(
                      _simSent ? Icons.sim_card_download_outlined : Icons.sms_outlined,
                      size: 16,
                      color: AppColors.t200,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        _simSent
                            ? 'SMS transmitted via device SIM to ${widget.phoneNumber}'
                            : '6-digit verification code generated for ${widget.phoneNumber}',
                        style: GoogleFonts.dmSans(
                          fontSize: 11.5,
                          color: Colors.white.withOpacity(0.85),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 20),

              // Title
              Text(
                'Verify your SIM number',
                style: GoogleFonts.dmSans(
                  fontSize: 22,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                  letterSpacing: -0.3,
                ),
              ),
              const SizedBox(height: 6),

              // Target phone display
              RichText(
                text: TextSpan(
                  text: 'Enter the 6-digit OTP sent to ',
                  style: GoogleFonts.dmSans(
                    fontSize: 13,
                    color: Colors.white.withOpacity(0.55),
                    height: 1.5,
                  ),
                  children: [
                    TextSpan(
                      text: widget.phoneNumber,
                      style: GoogleFonts.dmMono(
                        color: Colors.white.withOpacity(0.90),
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const TextSpan(
                      text: '\n(One-time verification · Next logins will use your 4-digit PIN)',
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 28),

              // 6-digit OTP Box Row (.otp-row, .otp-box)
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: List.generate(_otpLength, (index) {
                  return SizedBox(
                    width: 46,
                    height: 54,
                    child: TextField(
                      controller: _controllers[index],
                      focusNode: _focusNodes[index],
                      cursorColor: Colors.white,
                      textAlign: TextAlign.center,
                      keyboardType: TextInputType.number,
                      inputFormatters: [
                        LengthLimitingTextInputFormatter(1),
                        FilteringTextInputFormatter.digitsOnly,
                      ],
                      style: GoogleFonts.dmMono(
                        fontSize: 22,
                        fontWeight: FontWeight.w700,
                        color: Colors.white,
                      ),
                      decoration: InputDecoration(
                        contentPadding: EdgeInsets.zero,
                        filled: true,
                        fillColor: _controllers[index].text.isNotEmpty
                            ? Colors.white.withOpacity(0.14)
                            : Colors.white.withOpacity(0.08),
                        enabledBorder: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(10),
                          borderSide: BorderSide(
                            color: Colors.white.withOpacity(0.22),
                            width: 1.5,
                          ),
                        ),
                        focusedBorder: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(10),
                          borderSide: const BorderSide(
                            color: AppColors.t400,
                            width: 2.0,
                          ),
                        ),
                      ),
                      onChanged: (val) {
                        setState(() => _errorMessage = null);
                        if (val.isNotEmpty && index < _otpLength - 1) {
                          _focusNodes[index + 1].requestFocus();
                        } else if (val.isEmpty && index > 0) {
                          _focusNodes[index - 1].requestFocus();
                        }
                        if (_currentOtp.length == _otpLength) {
                          _handleVerify();
                        }
                      },
                    ),
                  );
                }),
              ),

              if (_errorMessage != null) ...[
                const SizedBox(height: 12),
                Text(
                  _errorMessage!,
                  style: GoogleFonts.dmSans(
                    fontSize: 12,
                    color: AppColors.e500,
                  ),
                ),
              ],
              const SizedBox(height: 22),

              // Resend countdown timer
              Row(
                children: [
                  Text(
                    'Resend SMS in ',
                    style: GoogleFonts.dmSans(
                      fontSize: 12.5,
                      color: Colors.white.withOpacity(0.45),
                    ),
                  ),
                  Text(
                    '00:${_resendSeconds.toString().padLeft(2, '0')}',
                    style: GoogleFonts.dmMono(
                      fontSize: 12.5,
                      fontWeight: FontWeight.w600,
                      color: _resendSeconds > 0 ? AppColors.t300 : AppColors.t400,
                    ),
                  ),
                  const Spacer(),
                  if (_resendSeconds == 0)
                    GestureDetector(
                      onTap: _handleResendOtp,
                      child: Text(
                        'Resend OTP Now',
                        style: GoogleFonts.dmSans(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w600,
                          color: AppColors.t300,
                        ),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 28),

              // Verify Button
              ActionButton(
                label: 'Verify OTP & Continue →',
                isLoading: _isVerifying,
                onPressed: _handleVerify,
              ),

              if (_activeExpectedOtp.isNotEmpty) ...[
                const SizedBox(height: 20),
                GestureDetector(
                  onTap: _autoFillOtp,
                  child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                    decoration: BoxDecoration(
                      color: Colors.white.withOpacity(0.06),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: Colors.white.withOpacity(0.12)),
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.bolt_rounded, color: AppColors.t300, size: 16),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            'SIM package unavailable or delayed? Tap to auto-fill code ($_activeExpectedOtp)',
                            style: GoogleFonts.dmSans(
                              fontSize: 11.5,
                              color: Colors.white.withOpacity(0.65),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
