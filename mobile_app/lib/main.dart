import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import 'core/theme/app_colors.dart';
import 'core/theme/app_theme.dart';
import 'core/database/sqlite_manager.dart';
import 'core/services/api_client.dart';
import 'core/services/notification_monitor_service.dart';
import 'presentation/screens/auth/onboarding_screen.dart';
import 'presentation/screens/auth/login_screen.dart';
import 'presentation/screens/auth/pin_lock_screen.dart';
import 'presentation/screens/advice/doctor_recommendations_screen.dart';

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
/// Includes an Instagram-style floating top notification banner overlay whenever
/// a doctor publishes a new clinical recommendation with immediate notification enabled.
class HealthSyncMobileApp extends StatefulWidget {
  final bool hasPinSession;
  final bool seenOnboarding;

  const HealthSyncMobileApp({
    super.key,
    this.hasPinSession = false,
    this.seenOnboarding = false,
  });

  @override
  State<HealthSyncMobileApp> createState() => _HealthSyncMobileAppState();
}

class _HealthSyncMobileAppState extends State<HealthSyncMobileApp> {
  final GlobalKey<NavigatorState> _navigatorKey = GlobalKey<NavigatorState>();
  StreamSubscription<IncomingRecommendationAlert>? _alertSub;
  IncomingRecommendationAlert? _activeBanner;
  Timer? _bannerDismissTimer;

  @override
  void initState() {
    super.initState();
    _alertSub = NotificationMonitorService.instance.onNewRecommendation.listen((alert) {
      if (!mounted) return;
      _bannerDismissTimer?.cancel();
      setState(() => _activeBanner = alert);
      _bannerDismissTimer = Timer(const Duration(seconds: 6), () {
        if (mounted) {
          setState(() => _activeBanner = null);
        }
      });
    });
  }

  @override
  void dispose() {
    _alertSub?.cancel();
    _bannerDismissTimer?.cancel();
    super.dispose();
  }

  void _openRecommendationsFromBanner() {
    _bannerDismissTimer?.cancel();
    setState(() => _activeBanner = null);
    _navigatorKey.currentState?.push(
      MaterialPageRoute(builder: (_) => const DoctorRecommendationsScreen()),
    );
  }

  @override
  Widget build(BuildContext context) {
    Widget homeScreen;
    if (widget.hasPinSession) {
      homeScreen = const PinLockScreen();
    } else if (widget.seenOnboarding) {
      homeScreen = const LoginScreen();
    } else {
      homeScreen = const OnboardingScreen();
    }

    return MaterialApp(
      navigatorKey: _navigatorKey,
      title: 'HealthSync',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme,
      home: homeScreen,
      builder: (context, child) {
        return Stack(
          children: [
            if (child != null) child,
            if (_activeBanner != null)
              Positioned(
                top: 0,
                left: 0,
                right: 0,
                child: SafeArea(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                    child: Material(
                      elevation: 10,
                      borderRadius: BorderRadius.circular(16),
                      color: AppColors.t900,
                      child: InkWell(
                        borderRadius: BorderRadius.circular(16),
                        onTap: _openRecommendationsFromBanner,
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(16),
                            border: Border.all(color: AppColors.t400.withValues(alpha: 0.45)),
                          ),
                          child: Row(
                            children: [
                              Container(
                                width: 38,
                                height: 38,
                                decoration: BoxDecoration(
                                  color: _activeBanner!.urgency == 'HIGH'
                                      ? AppColors.e500
                                      : (_activeBanner!.urgency == 'MEDIUM'
                                          ? AppColors.w500
                                          : AppColors.t600),
                                  shape: BoxShape.circle,
                                ),
                                child: const Icon(
                                  Icons.notifications_active_rounded,
                                  color: Colors.white,
                                  size: 20,
                                ),
                              ),
                              const SizedBox(width: 12),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Row(
                                      children: [
                                        Expanded(
                                          child: Text(
                                            '${_activeBanner!.doctorName} · ${_activeBanner!.recType}',
                                            maxLines: 1,
                                            overflow: TextOverflow.ellipsis,
                                            style: GoogleFonts.dmSans(
                                              fontSize: 12.5,
                                              fontWeight: FontWeight.w700,
                                              color: Colors.white,
                                            ),
                                          ),
                                        ),
                                        const SizedBox(width: 6),
                                        Container(
                                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1.5),
                                          decoration: BoxDecoration(
                                            color: _activeBanner!.urgency == 'HIGH'
                                                ? AppColors.e500
                                                : (_activeBanner!.urgency == 'MEDIUM'
                                                    ? AppColors.w500
                                                    : AppColors.s500),
                                            borderRadius: BorderRadius.circular(20),
                                          ),
                                          child: Text(
                                            _activeBanner!.urgency,
                                            style: GoogleFonts.dmSans(
                                              fontSize: 9,
                                              fontWeight: FontWeight.w700,
                                              color: Colors.white,
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 3),
                                    Text(
                                      _activeBanner!.clinicalNotes,
                                      maxLines: 2,
                                      overflow: TextOverflow.ellipsis,
                                      style: GoogleFonts.dmSans(
                                        fontSize: 11.5,
                                        color: Colors.white.withValues(alpha: 0.85),
                                        height: 1.35,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                              const SizedBox(width: 6),
                              IconButton(
                                padding: EdgeInsets.zero,
                                constraints: const BoxConstraints(),
                                icon: const Icon(Icons.close_rounded, color: Colors.white60, size: 18),
                                onPressed: () {
                                  _bannerDismissTimer?.cancel();
                                  setState(() => _activeBanner = null);
                                },
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
          ],
        );
      },
    );
  }
}
