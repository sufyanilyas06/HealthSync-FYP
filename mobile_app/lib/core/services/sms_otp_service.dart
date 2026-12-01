import 'dart:math';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// Service for dispatching real SIM SMS OTPs via Android's native SmsManager
/// and managing local verification codes if offline.
class SmsOtpService {
  static const MethodChannel _channel = MethodChannel('com.healthsync.mobile/sms');

  static String? _lastDispatchedOtp;
  static String? _lastTargetPhone;

  static String? get lastDispatchedOtp => _lastDispatchedOtp;
  static String? get lastTargetPhone => _lastTargetPhone;

  /// Requests SEND_SMS and POST_NOTIFICATIONS runtime permissions on Android.
  static Future<bool> requestPermissions() async {
    try {
      final bool granted = await _channel.invokeMethod('requestSmsPermissions');
      return granted;
    } catch (e) {
      debugPrint('SMS Permission request note: $e');
      return false;
    }
  }

  /// Generates a 6-digit random OTP code locally (used if backend is unreachable).
  static String generateSixDigitOtp() {
    final rng = Random.secure();
    final code = 100000 + rng.nextInt(900000);
    return code.toString();
  }

  /// Normalizes any Pakistani mobile input into +923XXXXXXXXX format.
  static String normalizePhone(String raw) {
    String digits = raw.replaceAll(RegExp(r'[^\d]'), '');
    if (digits.startsWith('0092')) {
      digits = digits.substring(4);
    } else if (digits.startsWith('92') && digits.length >= 12) {
      digits = digits.substring(2);
    } else if (digits.startsWith('0')) {
      digits = digits.substring(1);
    }
    return '+92$digits';
  }

  /// Sends the 6-digit OTP via the phone's active SIM card (SmsManager) + Android Heads-Up Notification.
  static Future<Map<String, dynamic>> dispatchOtpToSim({
    required String phoneNumber,
    required String otpCode,
    String? customMessage,
  }) async {
    final normalized = normalizePhone(phoneNumber);
    _lastDispatchedOtp = otpCode;
    _lastTargetPhone = normalized;

    final message = customMessage ??
        'HealthSync: Your verification OTP is $otpCode. Valid for 5 minutes. Do not share this code.';

    try {
      final result = await _channel.invokeMethod('sendOtpSms', {
        'phone': normalized,
        'otp': otpCode,
        'message': message,
      });
      if (result is Map) {
        return Map<String, dynamic>.from(result);
      }
    } catch (e) {
      debugPrint('SIM SMS dispatch note: $e');
    }

    return {
      'sim_sent': false,
      'notification_sent': false,
    };
  }
}
