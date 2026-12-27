import 'package:flutter/services.dart';
import 'package:local_auth/local_auth.dart';
import 'api_client.dart';

/// HealthSync Biometric (Fingerprint / Face) Unlock Service
/// Wraps Android BiometricPrompt / iOS LocalAuthentication safely so unsupported
/// devices or emulators degrade gracefully to 4-digit PIN unlock with zero crashes.
class BiometricService {
  static final BiometricService instance = BiometricService._internal();
  BiometricService._internal();

  final LocalAuthentication _auth = LocalAuthentication();

  /// Returns true if the device has biometric hardware AND at least one enrolled fingerprint/face.
  Future<bool> isBiometricAvailable() async {
    try {
      final supported = await _auth.isDeviceSupported();
      if (!supported) return false;
      final canCheck = await _auth.canCheckBiometrics;
      if (!canCheck) return false;
      final available = await _auth.getAvailableBiometrics();
      return available.isNotEmpty;
    } catch (_) {
      return false;
    }
  }

  /// Returns true if the user enabled Fingerprint Unlock in HealthSync AND device supports it.
  Future<bool> isBiometricEnabledForUser() async {
    try {
      final enabled = await ApiClient.instance.isBiometricEnabled();
      if (!enabled) return false;
      return await isBiometricAvailable();
    } catch (_) {
      return false;
    }
  }

  /// Triggers the native OS Fingerprint / Biometric authentication sheet.
  Future<bool> authenticate({
    String reason = 'Verify your fingerprint to unlock HealthSync',
  }) async {
    try {
      final available = await isBiometricAvailable();
      if (!available) return false;
      return await _auth.authenticate(
        localizedReason: reason,
        options: const AuthenticationOptions(
          stickyAuth: true,
          biometricOnly: true,
          useErrorDialogs: true,
        ),
      );
    } on PlatformException {
      return false;
    } catch (_) {
      return false;
    }
  }
}
