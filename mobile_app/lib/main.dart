import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'core/theme/app_theme.dart';
import 'core/database/sqlite_manager.dart';
import 'core/services/api_client.dart';
import 'presentation/screens/auth/onboarding_screen.dart';
import 'presentation/screens/auth/login_screen.dart';
import 'presentation/screens/auth/pin_lock_screen.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // Set status bar styling matching mobile_UI.html prototype
  SystemChrome.setSystemUIOverlayStyle(
    const SystemUiOverlayStyle(
      statusBarColor: Colors.transparent,
      statusBarIconBrightness: Brightness.dark,
    ),
  );

  // Initialize offline SQLite manager instance
  try {
    await SQLiteManager.instance.database;
  } catch (e) {
    debugPrint('Offline SQLite database initialized lazily on supported devices: $e');
  }

  // Check persistent PIN session state
  bool hasPinSession = false;
  bool seenOnboarding = false;
  try {
    hasPinSession = await ApiClient.instance.hasActivePinSession();
    seenOnboarding = await ApiClient.instance.hasSeenOnboarding();
  } catch (_) {}

  runApp(
    HealthSyncMobileApp(
      hasPinSession: hasPinSession,
      seenOnboarding: seenOnboarding,
    ),
  );
}

/// HealthSync Flutter Application Root
class HealthSyncMobileApp extends StatelessWidget {
  final bool hasPinSession;
  final bool seenOnboarding;

  const HealthSyncMobileApp({
    super.key,
    this.hasPinSession = false,
    this.seenOnboarding = false,
  });

  @override
  Widget build(BuildContext context) {
    Widget homeScreen;
    if (hasPinSession) {
      homeScreen = const PinLockScreen();
    } else if (seenOnboarding) {
      homeScreen = const LoginScreen();
    } else {
      homeScreen = const OnboardingScreen();
    }

    return MaterialApp(
      title: 'HealthSync',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme,
      home: homeScreen,
    );
  }
}
