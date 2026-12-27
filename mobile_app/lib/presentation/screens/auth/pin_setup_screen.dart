import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../../core/services/biometric_service.dart';
import '../dashboard/patient_dashboard_screen.dart';

/// HealthSync 4-Digit Security PIN Setup / Reset / Change Screen
/// Supports 3 verified modes:
///   1. New Registration (`isNewRegistration: true`): calls /api/auth/complete-profile with signup_token
///   2. Forgot PIN Recovery (`isResettingPin: true`): calls /api/auth/reset-pin with reset_token
///   3. In-App Change PIN (`isChangingPin: true`): verifies Current PIN first, then calls /api/auth/change-pin
class PinSetupScreen extends StatefulWidget {
  final String phoneNumber;
  final String email;
  final bool isNewRegistration;
  final Map<String, dynamic>? registrationPayload;
  final Map<String, dynamic>? existingAuthData;
  final bool isChangingPin;
  final bool isResettingPin;
  final String resetToken;

  const PinSetupScreen({
    super.key,
    required this.phoneNumber,
    this.email = '',
    this.isNewRegistration = false,
    this.registrationPayload,
    this.existingAuthData,
    this.isChangingPin = false,
    this.isResettingPin = false,
    this.resetToken = '',
  });

  @override
  State<PinSetupScreen> createState() => _PinSetupScreenState();
}

enum _PinStep { currentPin, enterNewPin, confirmNewPin }

class _PinSetupScreenState extends State<PinSetupScreen> {
  late _PinStep _step;
  String _currentPin = '';
  String _firstPin = '';
  String _confirmPin = '';
  bool _isSaving = false;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    _step = widget.isChangingPin ? _PinStep.currentPin : _PinStep.enterNewPin;
  }

  String get _activePin {
    switch (_step) {
      case _PinStep.currentPin:
        return _currentPin;
      case _PinStep.enterNewPin:
        return _firstPin;
      case _PinStep.confirmNewPin:
        return _confirmPin;
    }
  }

  void _onDigitPressed(String digit) {
    if (_isSaving) return;

    setState(() {
      _errorMessage = null;
      if (_step == _PinStep.currentPin) {
        if (_currentPin.length < 4) {
          _currentPin += digit;
          if (_currentPin.length == 4) {
            _verifyCurrentPinStep();
          }
        }
      } else if (_step == _PinStep.enterNewPin) {
        if (_firstPin.length < 4) {
          _firstPin += digit;
          if (_firstPin.length == 4) {
            Future.delayed(const Duration(milliseconds: 200), () {
              if (mounted) {
                setState(() => _step = _PinStep.confirmNewPin);
              }
            });
          }
        }
      } else {
        if (_confirmPin.length < 4) {
          _confirmPin += digit;
          if (_confirmPin.length == 4) {
            _verifyAndSavePin();
          }
        }
      }
    });
  }

  Future<void> _verifyCurrentPinStep() async {
    final matchesLocal = await ApiClient.instance.verifyLocalPin(_currentPin);
    if (!mounted) return;
    if (!matchesLocal) {
      setState(() {
        _errorMessage = 'Current 4-digit PIN is incorrect. Please try again.';
        _currentPin = '';
      });
      return;
    }
    Future.delayed(const Duration(milliseconds: 180), () {
      if (mounted) {
        setState(() => _step = _PinStep.enterNewPin);
      }
    });
  }

  void _onBackspace() {
    if (_isSaving) return;
    setState(() {
      _errorMessage = null;
      if (_step == _PinStep.currentPin) {
        if (_currentPin.isNotEmpty) {
          _currentPin = _currentPin.substring(0, _currentPin.length - 1);
        }
      } else if (_step == _PinStep.enterNewPin) {
        if (_firstPin.isNotEmpty) {
          _firstPin = _firstPin.substring(0, _firstPin.length - 1);
        } else if (widget.isChangingPin) {
          _step = _PinStep.currentPin;
          _currentPin = '';
        }
      } else {
        if (_confirmPin.isNotEmpty) {
          _confirmPin = _confirmPin.substring(0, _confirmPin.length - 1);
        } else {
          _step = _PinStep.enterNewPin;
          _firstPin = '';
        }
      }
    });
  }

  String _parseApiError(Object e, String fallback) {
    if (e is DioException) {
      final data = e.response?.data;
      if (data is Map && data['detail'] != null) {
        return data['detail'].toString();
      }
      if (e.type == DioExceptionType.connectionTimeout ||
          e.type == DioExceptionType.receiveTimeout) {
        return 'Server took too long to respond. Please try entering your PIN again.';
      }
      if (e.type == DioExceptionType.connectionError) {
        return 'No internet connection. Please connect to save your security PIN.';
      }
    }
    return fallback;
  }

  Future<void> _offerBiometricOptIn() async {
    final canUseBiometrics = await BiometricService.instance.isBiometricAvailable();
    if (!canUseBiometrics || !mounted) return;

    final enable = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
        title: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: AppColors.t50,
                borderRadius: BorderRadius.circular(10),
              ),
              child: const Icon(Icons.fingerprint_rounded, color: AppColors.t600, size: 24),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                'Enable Fingerprint Unlock?',
                style: GoogleFonts.dmSans(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: AppColors.n900,
                ),
              ),
            ),
          ],
        ),
        content: Text(
          'Unlock HealthSync instantly with your fingerprint next time. Your 4-digit PIN will always remain available as backup.',
          style: GoogleFonts.dmSans(fontSize: 13, color: AppColors.n700, height: 1.5),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: Text('Not Now', style: GoogleFonts.dmSans(color: AppColors.n600)),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.t600,
              foregroundColor: Colors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
            ),
            onPressed: () => Navigator.pop(ctx, true),
            child: Text('Enable Fingerprint', style: GoogleFonts.dmSans(fontWeight: FontWeight.w600)),
          ),
        ],
      ),
    );

    if (enable == true) {
      final verified = await BiometricService.instance.authenticate(
        reason: 'Confirm your fingerprint to enable instant unlock',
      );
      if (verified) {
        await ApiClient.instance.setBiometricEnabled(true);
      }
    }
  }

  Future<void> _verifyAndSavePin() async {
    if (_firstPin != _confirmPin) {
      setState(() {
        _errorMessage = 'PIN codes did not match. Please try again.';
        _firstPin = '';
        _confirmPin = '';
        _step = _PinStep.enterNewPin;
      });
      return;
    }

    setState(() {
      _isSaving = true;
      _errorMessage = null;
    });

    final pin = _firstPin;

    try {
      if (widget.isNewRegistration && widget.registrationPayload != null) {
        final payload = Map<String, dynamic>.from(widget.registrationPayload!);
        payload['pin'] = pin;

        final response = await ApiClient.instance.post(
          '/api/auth/complete-profile',
          data: payload,
        );

        if ((response.statusCode == 200 || response.statusCode == 201) && response.data is Map) {
          final data = Map<String, dynamic>.from(response.data as Map);
          final profile = data['profile'] is Map
              ? Map<String, dynamic>.from(data['profile'] as Map)
              : payload;

          await ApiClient.instance.saveAuthSession(
            accessToken: data['jwt']?.toString() ?? '',
            refreshToken: data['refresh_token']?.toString() ?? '',
            userId: data['user_id']?.toString() ?? '',
            role: 'patient',
            fullName: data['full_name']?.toString() ?? payload['full_name']?.toString(),
            phoneNumber: widget.phoneNumber,
            email: profile['email_address']?.toString() ?? widget.email,
            pin: pin,
            profile: profile,
          );

          if (!mounted) return;
          setState(() => _isSaving = false);
          await _offerBiometricOptIn();
          if (!mounted) return;

          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              backgroundColor: AppColors.s500,
              content: Text('Account created! Use your 4-digit PIN or fingerprint for instant login.'),
            ),
          );
          Navigator.pushAndRemoveUntil(
            context,
            MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
            (route) => false,
          );
          return;
        }
      } else if (widget.isResettingPin) {
        final response = await ApiClient.instance.post(
          '/api/auth/reset-pin',
          data: {
            'phone_number': widget.phoneNumber,
            'reset_token': widget.resetToken,
            'new_pin': pin,
            if (widget.email.isNotEmpty) 'email': widget.email,
          },
        );

        if (response.statusCode == 200 && response.data is Map) {
          final data = Map<String, dynamic>.from(response.data as Map);
          final profile = data['profile'] is Map
              ? Map<String, dynamic>.from(data['profile'] as Map)
              : null;

          await ApiClient.instance.saveAuthSession(
            accessToken: data['jwt']?.toString() ?? '',
            refreshToken: data['refresh_token']?.toString() ?? '',
            userId: data['user_id']?.toString() ?? '',
            role: 'patient',
            fullName: data['full_name']?.toString() ?? 'Patient',
            phoneNumber: profile?['contact_number']?.toString() ?? widget.phoneNumber,
            email: profile?['email_address']?.toString() ?? widget.email,
            pin: pin,
            profile: profile,
          );

          if (!mounted) return;
          setState(() => _isSaving = false);

          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              backgroundColor: AppColors.s500,
              content: Text('4-Digit PIN reset successfully! All your records are intact.'),
            ),
          );
          Navigator.pushAndRemoveUntil(
            context,
            MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
            (route) => false,
          );
          return;
        }
      } else if (widget.isChangingPin) {
        final response = await ApiClient.instance.post(
          '/api/auth/change-pin',
          data: {
            'current_pin': _currentPin,
            'new_pin': pin,
          },
        );

        if (response.statusCode == 200 && response.data is Map) {
          final data = Map<String, dynamic>.from(response.data as Map);
          final profile = data['profile'] is Map
              ? Map<String, dynamic>.from(data['profile'] as Map)
              : null;
          await ApiClient.instance.saveAuthSession(
            accessToken: data['jwt']?.toString() ?? (await ApiClient.instance.getAccessToken() ?? ''),
            refreshToken: data['refresh_token']?.toString() ?? '',
            userId: data['user_id']?.toString() ?? (await ApiClient.instance.getUserId() ?? ''),
            role: 'patient',
            fullName: data['full_name']?.toString(),
            phoneNumber: widget.phoneNumber,
            email: profile?['email_address']?.toString(),
            pin: pin,
            profile: profile,
          );

          if (!mounted) return;
          setState(() => _isSaving = false);
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              backgroundColor: AppColors.s500,
              content: Text('4-Digit Security PIN updated successfully!'),
            ),
          );
          Navigator.pop(context, true);
          return;
        }
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _isSaving = false;
          _firstPin = '';
          _confirmPin = '';
          if (widget.isChangingPin && e is DioException && e.response?.statusCode == 401) {
            _currentPin = '';
            _step = _PinStep.currentPin;
          } else {
            _step = _PinStep.enterNewPin;
          }
          _errorMessage = _parseApiError(
            e,
            'Could not save your PIN. Please check your connection and try again.',
          );
        });
      }
      return;
    }

    if (mounted) {
      setState(() {
        _isSaving = false;
        _firstPin = '';
        _confirmPin = '';
        _step = _PinStep.enterNewPin;
        _errorMessage = 'Unable to save PIN right now. Please try again.';
      });
    }
  }

  String get _badgeText {
    switch (_step) {
      case _PinStep.currentPin:
        return 'VERIFY CURRENT PIN';
      case _PinStep.enterNewPin:
        return widget.isResettingPin
            ? 'RESET 4-DIGIT PIN'
            : (widget.isChangingPin ? 'NEW 4-DIGIT PIN' : 'STEP 2 OF 2 · SET PIN');
      case _PinStep.confirmNewPin:
        return 'CONFIRM 4-DIGIT PIN';
    }
  }

  String get _titleText {
    switch (_step) {
      case _PinStep.currentPin:
        return 'Enter your current PIN';
      case _PinStep.enterNewPin:
        return widget.isResettingPin || widget.isChangingPin
            ? 'Choose a new 4-digit PIN'
            : 'Create a 4-digit PIN';
      case _PinStep.confirmNewPin:
        return 'Confirm your 4-digit PIN';
    }
  }

  String get _subtitleText {
    switch (_step) {
      case _PinStep.currentPin:
        return 'Confirm your existing PIN before changing it.';
      case _PinStep.enterNewPin:
        return 'Use this PIN to sign in anytime without needing an OTP again.';
      case _PinStep.confirmNewPin:
        return 'Re-enter your 4-digit PIN to activate instant login.';
    }
  }

  @override
  Widget build(BuildContext context) {
    final activePin = _activePin;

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
                    Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  GestureDetector(
                    onTap: () {
                      if (_step == _PinStep.confirmNewPin) {
                        setState(() {
                          _step = _PinStep.enterNewPin;
                          _confirmPin = '';
                          _firstPin = '';
                        });
                      } else if (_step == _PinStep.enterNewPin && widget.isChangingPin) {
                        setState(() {
                          _step = _PinStep.currentPin;
                          _firstPin = '';
                          _currentPin = '';
                        });
                      } else {
                        Navigator.pop(context);
                      }
                    },
                    child: Text(
                      '← Back',
                      style: GoogleFonts.dmSans(
                        fontSize: 13,
                        fontWeight: FontWeight.w500,
                        color: Colors.white.withValues(alpha: 0.65),
                      ),
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: AppColors.t600.withValues(alpha: 0.35),
                      borderRadius: BorderRadius.circular(20),
                    ),
                    child: Text(
                      _badgeText,
                      style: GoogleFonts.dmMono(
                        fontSize: 10.5,
                        fontWeight: FontWeight.w600,
                        color: AppColors.t200,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              Container(
                width: 64,
                height: 64,
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.10),
                  borderRadius: BorderRadius.circular(18),
                ),
                child: Icon(
                  widget.isResettingPin ? Icons.lock_reset_rounded : Icons.lock_person_outlined,
                  color: Colors.white,
                  size: 30,
                ),
              ),
              const SizedBox(height: 18),

              Text(
                _titleText,
                style: GoogleFonts.dmSans(
                  fontSize: 22,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                _subtitleText,
                textAlign: TextAlign.center,
                style: GoogleFonts.dmSans(
                  fontSize: 13,
                  color: Colors.white.withValues(alpha: 0.58),
                  height: 1.4,
                ),
              ),
              const SizedBox(height: 28),

              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: List.generate(4, (index) {
                  final isFilled = index < activePin.length;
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

              if (_isSaving) ...[
                const SizedBox(height: 18),
                const SizedBox(
                  width: 24,
                  height: 24,
                  child: CircularProgressIndicator(
                    strokeWidth: 2.5,
                    valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                  ),
                ),
              ],

              const SizedBox(height: 16),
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
                return const SizedBox(width: 72, height: 60);
              }
              final isBack = key == '⌫';
              return Material(
                color: Colors.white.withValues(alpha: isBack ? 0.04 : 0.08),
                borderRadius: BorderRadius.circular(16),
                child: InkWell(
                  borderRadius: BorderRadius.circular(16),
                  onTap: () => isBack ? _onBackspace() : _onDigitPressed(key),
                  child: SizedBox(
                    width: 72,
                    height: 60,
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
