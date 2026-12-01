import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../../core/services/sms_otp_service.dart';
import '../../widgets/action_button.dart';
import 'otp_screen.dart';
import 'onboarding_screen.dart';

/// HealthSync Mobile Login Screen
/// Implements s-login from ui_templates/mobile_UI.html with primary deep teal (#0d3b44)
/// background, real SIM OTP dispatch via Android SmsManager, and 256-bit encryption card.
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final TextEditingController _phoneController = TextEditingController();
  bool _isLoading = false;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    ApiClient.instance.markOnboardingSeen();
    // Request Android SEND_SMS & POST_NOTIFICATIONS runtime permissions for SIM OTP delivery
    WidgetsBinding.instance.addPostFrameCallback((_) {
      SmsOtpService.requestPermissions();
    });
  }

  void _showServerConfigDialog() {
    final ipCtrl = TextEditingController(text: ApiClient.instance.currentBaseUrl);
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: AppColors.t900,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: Colors.white.withOpacity(0.15)),
        ),
        title: Row(
          children: [
            const Icon(Icons.wifi, color: AppColors.t500, size: 22),
            const SizedBox(width: 8),
            Text(
              'Backend Server URL',
              style: GoogleFonts.dmSans(
                color: Colors.white,
                fontWeight: FontWeight.w600,
                fontSize: 16,
              ),
            ),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Active laptop server address on Wi-Fi:',
              style: GoogleFonts.dmSans(color: Colors.white70, fontSize: 13),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: ipCtrl,
              cursorColor: Colors.white,
              style: GoogleFonts.dmMono(color: Colors.white, fontSize: 14),
              decoration: InputDecoration(
                hintText: 'http://192.168.100.51:8000',
                hintStyle: GoogleFonts.dmMono(color: Colors.white38),
                filled: true,
                fillColor: Colors.white.withOpacity(0.08),
                contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(10),
                  borderSide: BorderSide(color: Colors.white.withOpacity(0.2)),
                ),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: Text('Cancel', style: GoogleFonts.dmSans(color: Colors.white60)),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.t600,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
            ),
            onPressed: () async {
              final newUrl = ipCtrl.text.trim();
              if (newUrl.isNotEmpty) {
                await ApiClient.instance.updateBaseUrl(newUrl);
                if (mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(content: Text('Server updated to $newUrl')),
                  );
                }
              }
              if (mounted) Navigator.pop(ctx);
            },
            child: Text('Save', style: GoogleFonts.dmSans(color: Colors.white)),
          ),
        ],
      ),
    );
  }

  Future<void> _handleSendOtp() async {
    String rawDigits = _phoneController.text.replaceAll(RegExp(r'[^\d]'), '');
    if (rawDigits.startsWith('0')) {
      rawDigits = rawDigits.substring(1);
    } else if (rawDigits.startsWith('92') && rawDigits.length >= 12) {
      rawDigits = rawDigits.substring(2);
    }

    if (rawDigits.length != 10 || !rawDigits.startsWith('3')) {
      setState(() {
        _errorMessage = 'Please enter a valid 10-digit Pakistani mobile number (3XX XXX XXXX)';
      });
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    final formattedPhone = '+92 ${rawDigits.substring(0, 3)} ${rawDigits.substring(3, 6)} ${rawDigits.substring(6)}';
    final normalizedPhone = '+92$rawDigits';

    String otpCode = SmsOtpService.generateSixDigitOtp();
    String? customSmsMessage;

    try {
      final response = await ApiClient.instance.post(
        '/api/auth/send-otp',
        data: {'phone_number': normalizedPhone},
      );
      if (response.statusCode == 200 && response.data != null) {
        otpCode = response.data['otp_code']?.toString() ?? otpCode;
        customSmsMessage = response.data['sms_message']?.toString();
      }
    } catch (_) {
      // Offline mode: uses locally generated 6-digit OTP for SIM SMS
    }

    // Dispatch real SMS via SIM card SmsManager + System Notification
    final dispatchResult = await SmsOtpService.dispatchOtpToSim(
      phoneNumber: normalizedPhone,
      otpCode: otpCode,
      customMessage: customSmsMessage,
    );

    if (!mounted) return;
    setState(() {
      _isLoading = false;
    });

    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => OtpScreen(
          phoneNumber: formattedPhone,
          expectedOtp: otpCode,
          simDispatched: dispatchResult['sim_sent'] == true,
        ),
      ),
    );
  }

  @override
  void dispose() {
    _phoneController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.t900,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 32.0),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                // Server IP Indicator / Config Button
                Align(
                  alignment: Alignment.topRight,
                  child: TextButton.icon(
                    onPressed: _showServerConfigDialog,
                    icon: const Icon(Icons.wifi, color: AppColors.t500, size: 16),
                    label: Text(
                      'Server IP',
                      style: GoogleFonts.dmSans(
                        color: Colors.white70,
                        fontSize: 12,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                    style: TextButton.styleFrom(
                      backgroundColor: Colors.white.withOpacity(0.08),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                    ),
                  ),
                ),
                const SizedBox(height: 12),

                // Heart Pulse Logo Icon (72x72, radius 20, bg rgba 10%)
                Container(
                  width: 72,
                  height: 72,
                  decoration: BoxDecoration(
                    color: Colors.white.withOpacity(0.10),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: const Icon(
                    Icons.favorite_outline_rounded,
                    color: Colors.white,
                    size: 32,
                  ),
                ),
                const SizedBox(height: 20),

                // App Title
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

                // Tagline
                Text(
                  'Your health, organized',
                  style: GoogleFonts.dmSans(
                    fontSize: 13,
                    color: Colors.white.withOpacity(0.50),
                  ),
                ),
                const SizedBox(height: 36),

                // Glassmorphic Login Card
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(24),
                  decoration: BoxDecoration(
                    color: Colors.white.withOpacity(0.05),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(
                      color: Colors.white.withOpacity(0.10),
                      width: 1,
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Mobile Number (First-time SIM OTP)',
                        style: GoogleFonts.dmSans(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w500,
                          color: Colors.white.withOpacity(0.75),
                        ),
                      ),
                      const SizedBox(height: 6),

                      // Input Box with +92 prefix
                      Container(
                        height: 48,
                        decoration: BoxDecoration(
                          color: Colors.white.withOpacity(0.08),
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(
                            color: _errorMessage != null
                                ? AppColors.e500
                                : Colors.white.withOpacity(0.20),
                            width: 1.5,
                          ),
                        ),
                        child: Row(
                          children: [
                            Padding(
                              padding: const EdgeInsets.symmetric(horizontal: 14.0),
                              child: Text(
                                '+92',
                                style: GoogleFonts.dmMono(
                                  fontSize: 14.5,
                                  fontWeight: FontWeight.w600,
                                  color: Colors.white.withOpacity(0.85),
                                ),
                              ),
                            ),
                            Container(
                              width: 1,
                              height: 24,
                              color: Colors.white.withOpacity(0.20),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: TextField(
                                controller: _phoneController,
                                keyboardType: TextInputType.phone,
                                cursorColor: Colors.white,
                                textAlignVertical: TextAlignVertical.center,
                                style: GoogleFonts.dmMono(
                                  fontSize: 15,
                                  color: Colors.white,
                                  fontWeight: FontWeight.w500,
                                ),
                                decoration: InputDecoration(
                                  isDense: true,
                                  filled: false,
                                  fillColor: Colors.transparent,
                                  border: InputBorder.none,
                                  enabledBorder: InputBorder.none,
                                  focusedBorder: InputBorder.none,
                                  hintText: '3XX XXX XXXX',
                                  hintStyle: GoogleFonts.dmMono(
                                    fontSize: 15,
                                    color: Colors.white.withOpacity(0.30),
                                    fontWeight: FontWeight.w500,
                                  ),
                                  contentPadding: const EdgeInsets.symmetric(vertical: 12),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),

                      if (_errorMessage != null) ...[
                        const SizedBox(height: 6),
                        Text(
                          _errorMessage!,
                          style: GoogleFonts.dmSans(
                            fontSize: 11.5,
                            color: AppColors.e500,
                          ),
                        ),
                      ],
                      const SizedBox(height: 16),

                      // Send OTP Action Button
                      ActionButton(
                        label: 'Send OTP to SIM',
                        isLoading: _isLoading,
                        onPressed: _handleSendOtp,
                      ),
                      const SizedBox(height: 12),

                      Center(
                        child: Text(
                          'One-time SIM verification · Next logins use your 4-digit PIN',
                          textAlign: TextAlign.center,
                          style: GoogleFonts.dmSans(
                            fontSize: 11,
                            color: Colors.white.withOpacity(0.45),
                          ),
                        ),
                      ),
                      const SizedBox(height: 10),

                      // Tutorial link
                      Center(
                        child: GestureDetector(
                          onTap: () {
                            Navigator.pushReplacement(
                              context,
                              MaterialPageRoute(builder: (_) => const OnboardingScreen()),
                            );
                          },
                          child: RichText(
                            text: TextSpan(
                              text: 'Want a quick tour? ',
                              style: GoogleFonts.dmSans(
                                fontSize: 12,
                                color: Colors.white.withOpacity(0.40),
                              ),
                              children: [
                                TextSpan(
                                  text: 'View Features',
                                  style: GoogleFonts.dmSans(
                                    color: Colors.white.withOpacity(0.85),
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),

                // 256-bit encryption disclaimer card
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                  decoration: BoxDecoration(
                    color: Colors.white.withOpacity(0.05),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Row(
                    children: [
                      Icon(
                        Icons.lock_outline_rounded,
                        size: 14,
                        color: Colors.white.withOpacity(0.50),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          '256-bit encrypted · Data stored securely in Pakistan',
                          style: GoogleFonts.dmSans(
                            fontSize: 11.5,
                            color: Colors.white.withOpacity(0.40),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
