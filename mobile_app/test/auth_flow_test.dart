import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:healthsync_mobile/core/theme/app_theme.dart';
import 'package:healthsync_mobile/presentation/screens/auth/login_screen.dart';
import 'package:healthsync_mobile/presentation/screens/auth/pin_lock_screen.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const MethodChannel secureStorageChannel =
      MethodChannel('plugins.it_nomads.com/flutter_secure_storage');
  const MethodChannel localAuthChannel =
      MethodChannel('plugins.flutter.io/local_auth');

  setUp(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(secureStorageChannel, (MethodCall call) async {
      return null;
    });
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(localAuthChannel, (MethodCall call) async {
      if (call.method == 'isDeviceSupported') return false;
      if (call.method == 'getAvailableBiometrics') return <String>[];
      return false;
    });
  });

  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(secureStorageChannel, null);
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(localAuthChannel, null);
  });

  testWidgets('LoginScreen separates Sign In & Sign Up cleanly and hides Server IP', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: const LoginScreen(),
      ),
    );
    await tester.pumpAndSettle();

    // Default Sign In mode
    expect(find.text('Sign In'), findsOneWidget);
    expect(find.text('Sign Up'), findsOneWidget);
    expect(find.text('Welcome back'), findsOneWidget);
    expect(find.text('Forgot PIN? Reset via Email OTP'), findsOneWidget);
    expect(find.text('Server IP'), findsNothing);

    // Verify dark-theme TextFields do NOT inherit AppTheme's white fillColor (prevents invisible white-on-white text)
    for (final tf in tester.widgetList<TextField>(find.byType(TextField))) {
      expect(tf.decoration?.filled, isFalse);
    }

    // Switch to Sign Up mode
    await tester.tap(find.text('Sign Up'));
    await tester.pumpAndSettle();
    expect(find.text('Create your patient account'), findsOneWidget);
    expect(find.text('Send Email Verification Code →'), findsOneWidget);
    for (final tf in tester.widgetList<TextField>(find.byType(TextField))) {
      expect(tf.decoration?.filled, isFalse);
    }

    // Switch back to Sign In and open Forgot PIN
    await tester.tap(find.text('Sign In'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Forgot PIN? Reset via Email OTP'));
    await tester.pumpAndSettle();
    expect(find.text('Forgot your 4-digit PIN?'), findsOneWidget);
  });

  testWidgets('PinLockScreen displays dedicated Forgot PIN recovery button', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: const PinLockScreen(),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Forgot PIN? Reset via Email OTP'), findsOneWidget);
    expect(find.text('Log Out'), findsOneWidget);
  });
}
