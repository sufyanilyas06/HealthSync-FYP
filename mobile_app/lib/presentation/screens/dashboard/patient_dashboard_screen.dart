import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/database/sqlite_manager.dart';
import '../../../core/utils/unit_formatter.dart';
import '../../widgets/custom_card.dart';
import '../../widgets/status_badge.dart';
import '../../widgets/action_button.dart';
import '../report/upload_source_screen.dart';
import '../trends/health_trends_screen.dart';
import '../timeline/health_timeline_screen.dart';
import '../sharing/qr_share_screen.dart';
import '../advice/doctor_recommendations_screen.dart';
import '../profile/patient_profile_screen.dart';
import '../../../core/services/network_service.dart';
import '../../../core/services/api_client.dart';
import '../../../core/services/notification_monitor_service.dart';

/// HealthSync Mobile Patient Dashboard Screen
/// Fully dynamic, database-driven implementation of s-dashboard.
/// Displays real patient identity, live Health Score, abnormal biomarker alerts,
/// latest verified report, AI longitudinal summary, sparkline trends, and doctor advice.
class PatientDashboardScreen extends StatefulWidget {
  const PatientDashboardScreen({super.key});

  @override
  State<PatientDashboardScreen> createState() => _PatientDashboardScreenState();
}

class _PatientDashboardScreenState extends State<PatientDashboardScreen> {
  int _currentNavIndex = 0;
  bool _isLoading = true;

  String _fullName = 'Patient';
  String? _userId;
  int? _healthScore;
  String _healthStatus = 'No Reports Yet';
  String _healthSubtitle = 'Upload your first lab report to calculate your Health Score';
  int _totalReports = 0;

  List<Map<String, dynamic>> _abnormalAlerts = [];
  Map<String, dynamic>? _latestReport;
  String _aiSummary =
      'Welcome to HealthSync! Scan or upload your first diagnostic lab report to unlock AI biomarker extraction, risk flagging, and longitudinal trend tracking.';
  List<Map<String, dynamic>> _sparklines = [];
  List<Map<String, dynamic>> _recommendations = [];

  @override
  void initState() {
    super.initState();
    _loadDashboardData();
    NotificationMonitorService.instance.start();
  }

  String get _greeting {
    final hour = DateTime.now().hour;
    final firstName = _fullName.trim().split(' ').first;
    if (hour < 12) return 'Good morning, $firstName';
    if (hour < 17) return 'Good afternoon, $firstName';
    return 'Good evening, $firstName';
  }

  String get _initials {
    final parts = _fullName.trim().split(RegExp(r'\s+'));
    if (parts.length >= 2 && parts[0].isNotEmpty && parts[1].isNotEmpty) {
      return '${parts[0][0]}${parts[1][0]}'.toUpperCase();
    }
    return _fullName.isNotEmpty ? _fullName[0].toUpperCase() : 'HS';
  }

  Future<void> _loadDashboardData() async {
    setState(() => _isLoading = true);

    final storedName = await ApiClient.instance.getUserName();
    final storedId = await ApiClient.instance.getUserId();
    final storedProfile = await ApiClient.instance.getProfileMap();

    if (mounted) {
      setState(() {
        _userId = storedId;
        if (storedName != null && storedName.isNotEmpty) {
          _fullName = storedName;
        } else if (storedProfile != null && storedProfile['full_name'] != null) {
          _fullName = storedProfile['full_name'].toString();
        }
      });
    }

    if (storedId != null && storedId.isNotEmpty && !storedId.startsWith('local_')) {
      try {
        final response = await ApiClient.instance.get('/api/patients/$storedId/dashboard');
        if (response.statusCode == 200 && response.data != null) {
          final data = response.data;
          final patientMap = data['patient'] is Map
              ? Map<String, dynamic>.from(data['patient'])
              : <String, dynamic>{};

          if (patientMap.isNotEmpty) {
            await ApiClient.instance.saveProfileMap(patientMap);
          }

          if (mounted) {
            setState(() {
              if (patientMap['full_name'] != null) {
                _fullName = patientMap['full_name'].toString();
              }
              _healthScore = data['health_score'] as int?;
              _healthStatus = data['health_status']?.toString() ?? 'No Reports Yet';
              _healthSubtitle = data['health_subtitle']?.toString() ?? '';
              _totalReports = (data['total_reports'] as int?) ?? 0;

              _abnormalAlerts = (data['abnormal_alerts'] as List<dynamic>? ?? [])
                  .map((e) => Map<String, dynamic>.from(e))
                  .toList();

              _latestReport = data['latest_report'] is Map
                  ? Map<String, dynamic>.from(data['latest_report'])
                  : null;

              _aiSummary = data['ai_summary']?.toString() ?? _aiSummary;

              _sparklines = (data['sparklines'] as List<dynamic>? ?? [])
                  .map((e) => Map<String, dynamic>.from(e))
                  .toList();

              _recommendations = (data['recommendations'] as List<dynamic>? ?? [])
                  .map((e) => Map<String, dynamic>.from(e))
                  .toList();

              _isLoading = false;
            });
          }
          return;
        }
      } catch (_) {
        // Fallback to local SQLite cache for this user when offline
      }
    }

    // Offline / Local SQLite Fallback for current patient
    await _loadFromLocalSqlite(storedId);
  }

  Future<void> _loadFromLocalSqlite(String? currentPatientId) async {
    try {
      final allCached = await SQLiteManager.instance.getCachedReports();
      final userCached = currentPatientId != null
          ? allCached.where((r) => r['patient_id'] == currentPatientId).toList()
          : allCached;

      if (userCached.isNotEmpty) {
        final latest = userCached.first;
        final bms = (latest['biomarkers'] as List<dynamic>? ?? [])
            .map((e) => Map<String, dynamic>.from(e))
            .toList();

        final alerts = <Map<String, dynamic>>[];
        final sparks = <Map<String, dynamic>>[];
        int abnCount = 0;
        int normCount = 0;

        for (final b in bms) {
          final flag = b['risk_flag']?.toString() ?? 'normal';
          final val = (b['extracted_value'] as num?)?.toDouble() ?? 0.0;
          final unit = b['unit']?.toString() ?? '';
          final name = b['marker_name']?.toString() ?? 'Biomarker';

          if (flag != 'normal') {
            abnCount++;
            alerts.add({
              'marker_name': name,
              'value': '$val $unit',
              'reference_range': 'Ref range',
              'risk_flag': flag,
            });
          } else {
            normCount++;
          }

          sparks.add({
            'marker_name': name,
            'display_value': '$val ${flag == 'normal' ? '✓' : '↑'}',
            'risk_flag': flag,
            'points': [val, val],
          });
        }

        final penalty = ((abnCount / math.max(bms.length, 1)) * 45).round();
        final score = math.max(40, math.min(98, 96 - penalty));

        if (mounted) {
          setState(() {
            _totalReports = userCached.length;
            _healthScore = score;
            _healthStatus = score >= 85 ? '● Optimal' : (score >= 70 ? '● Fair' : '● Needs Attention');
            _healthSubtitle = 'Based on ${bms.length} biomarkers · Cached locally';
            _abnormalAlerts = alerts;
            _latestReport = {
              'report_id': latest['report_id'],
              'date': (latest['upload_timestamp']?.toString() ?? '').split('T').first,
              'lab_name': (latest['summary']?.toString() ?? 'Diagnostic Laboratory').split(' · ').first,
              'report_type': 'Verified Lab Report',
              'total_count': bms.length,
              'abnormal_count': abnCount,
              'normal_count': normCount,
              'biomarkers': bms,
            };
            _sparklines = sparks;
            _aiSummary = abnCount > 0
                ? 'Your latest report contains $abnCount out-of-range biomarker(s) (${alerts.map((a) => a['marker_name']).join(', ')}). Please consult a physician for clinical evaluation.'
                : 'All ${bms.length} verified biomarkers in your latest report are within standard reference ranges.';
            _isLoading = false;
          });
        }
        return;
      }
    } catch (_) {}

    if (mounted) {
      setState(() {
        _totalReports = 0;
        _healthScore = null;
        _abnormalAlerts = [];
        _latestReport = null;
        _sparklines = [];
        _isLoading = false;
      });
    }
  }

  Future<void> _navigateAndRefresh(Widget screen) async {
    await Navigator.push(
      context,
      MaterialPageRoute(builder: (_) => screen),
    );
    if (mounted) {
      _loadDashboardData();
    }
  }

  void _showServerConfigDialog() {
    final ipCtrl = TextEditingController(text: ApiClient.instance.currentBaseUrl);
    bool isTesting = false;
    String? testResult;
    bool? testSuccess;

    showDialog(
      context: context,
      builder: (dialogCtx) {
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              backgroundColor: AppColors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
              title: Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: AppColors.t50,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: const Icon(Icons.dns_outlined, color: AppColors.t600, size: 20),
                  ),
                  const SizedBox(width: 10),
                  Text(
                    'Server Configuration',
                    style: GoogleFonts.dmSans(
                      fontSize: 16,
                      fontWeight: FontWeight.w600,
                      color: AppColors.n900,
                    ),
                  ),
                ],
              ),
              content: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Enter your laptop or server IP running the HealthSync backend (port 8000):',
                      style: GoogleFonts.dmSans(color: AppColors.n700, fontSize: 13),
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: ipCtrl,
                      style: GoogleFonts.dmMono(fontSize: 13.5, color: AppColors.n900),
                      decoration: InputDecoration(
                        hintText: 'http://192.168.100.51:8000',
                        hintStyle: GoogleFonts.dmMono(color: AppColors.n400, fontSize: 13),
                        contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(10),
                          borderSide: const BorderSide(color: AppColors.n300),
                        ),
                      ),
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        OutlinedButton.icon(
                          onPressed: isTesting
                              ? null
                              : () async {
                                  setDialogState(() {
                                    isTesting = true;
                                    testResult = null;
                                  });
                                  final reachable = await NetworkService.instance.probeServer(
                                    customUrl: ipCtrl.text.trim(),
                                  );
                                  setDialogState(() {
                                    isTesting = false;
                                    testSuccess = reachable;
                                    testResult = reachable
                                        ? 'Server online & responding (OK)'
                                        : 'Connection refused or timeout';
                                  });
                                },
                          icon: isTesting
                              ? const SizedBox(
                                  width: 12,
                                  height: 12,
                                  child: CircularProgressIndicator(strokeWidth: 2),
                                )
                              : const Icon(Icons.network_check_rounded, size: 16),
                          label: Text(
                            isTesting ? 'Testing...' : 'Test Connection',
                            style: GoogleFonts.dmSans(fontSize: 12),
                          ),
                          style: OutlinedButton.styleFrom(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                            minimumSize: const Size(0, 32),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                          ),
                        ),
                      ],
                    ),
                    if (testResult != null) ...[
                      const SizedBox(height: 8),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                        decoration: BoxDecoration(
                          color: testSuccess == true ? AppColors.s100 : AppColors.e100,
                          borderRadius: BorderRadius.circular(6),
                          border: Border.all(
                            color: testSuccess == true ? AppColors.s500 : AppColors.e500,
                          ),
                        ),
                        child: Row(
                          children: [
                            Icon(
                              testSuccess == true ? Icons.check_circle_outline : Icons.error_outline,
                              size: 14,
                              color: testSuccess == true ? AppColors.s700 : AppColors.e700,
                            ),
                            const SizedBox(width: 6),
                            Expanded(
                              child: Text(
                                testResult!,
                                style: GoogleFonts.dmSans(
                                  fontSize: 11.5,
                                  fontWeight: FontWeight.w500,
                                  color: testSuccess == true ? AppColors.s700 : AppColors.e700,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.pop(dialogCtx),
                  child: Text('Cancel', style: GoogleFonts.dmSans(color: AppColors.n600)),
                ),
                ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.t600,
                    foregroundColor: AppColors.white,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                  ),
                  onPressed: () async {
                    final newUrl = ipCtrl.text.trim();
                    if (newUrl.isNotEmpty) {
                      await ApiClient.instance.updateBaseUrl(newUrl);
                      if (context.mounted) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(
                            content: Text('Server URL updated to $newUrl'),
                            backgroundColor: AppColors.t700,
                          ),
                        );
                      }
                    }
                    if (dialogCtx.mounted) Navigator.pop(dialogCtx);
                    _loadDashboardData();
                  },
                  child: Text('Save & Connect', style: GoogleFonts.dmSans(fontWeight: FontWeight.w600)),
                ),
              ],
            );
          },
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.n50,
      body: SafeArea(
        child: Column(
          children: [
            // ── Top Header (.mhdr) ──
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
              decoration: const BoxDecoration(
                color: AppColors.white,
                border: Border(bottom: BorderSide(color: AppColors.n100, width: 1)),
              ),
              child: Row(
                children: [
                  GestureDetector(
                    onTap: () => _navigateAndRefresh(const PatientProfileScreen()),
                    child: Container(
                      width: 36,
                      height: 36,
                      decoration: const BoxDecoration(
                        color: AppColors.t100,
                        shape: BoxShape.circle,
                      ),
                      child: Center(
                        child: Text(
                          _initials,
                          style: GoogleFonts.dmSans(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: AppColors.t800,
                          ),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      _greeting,
                      style: GoogleFonts.dmSans(
                        fontSize: 15.5,
                        fontWeight: FontWeight.w600,
                        color: AppColors.n900,
                        letterSpacing: -0.2,
                      ),
                    ),
                  ),
                  GestureDetector(
                    onTap: _showServerConfigDialog,
                    child: Container(
                      width: 34,
                      height: 34,
                      margin: const EdgeInsets.only(right: 8),
                      decoration: BoxDecoration(
                        color: AppColors.t50,
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(color: AppColors.t200, width: 0.8),
                      ),
                      child: const Icon(
                        Icons.wifi_tethering_rounded,
                        size: 18,
                        color: AppColors.t700,
                      ),
                    ),
                  ),
                  GestureDetector(
                    onTap: () => _navigateAndRefresh(const DoctorRecommendationsScreen()),
                    child: Stack(
                      children: [
                        Container(
                          width: 34,
                          height: 34,
                          decoration: BoxDecoration(
                            color: AppColors.n100,
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: const Icon(
                            Icons.notifications_none_rounded,
                            size: 18,
                            color: AppColors.n600,
                          ),
                        ),
                        if (_recommendations.isNotEmpty)
                          Positioned(
                            top: 5,
                            right: 5,
                            child: Container(
                              width: 8,
                              height: 8,
                              decoration: BoxDecoration(
                                color: AppColors.e500,
                                shape: BoxShape.circle,
                                border: Border.all(color: AppColors.white, width: 1.5),
                              ),
                            ),
                          ),
                      ],
                    ),
                  ),
                ],
              ),
            ),

            // ── Reactive Network / Offline Mode Banner (US-17) ──
            ValueListenableBuilder<ConnectionStatus>(
              valueListenable: NetworkService.instance.statusNotifier,
              builder: (context, status, child) {
                if (status == ConnectionStatus.online || status == ConnectionStatus.checking) {
                  return const SizedBox.shrink();
                }

                final isServerOnly = status == ConnectionStatus.serverUnreachable;

                return Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
                  color: isServerOnly ? const Color(0xFFEFF6FF) : AppColors.w100,
                  child: Row(
                    children: [
                      Icon(
                        isServerOnly ? Icons.cloud_off_rounded : Icons.wifi_off_rounded,
                        size: 15,
                        color: isServerOnly ? const Color(0xFF1D4ED8) : AppColors.w700,
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          isServerOnly
                              ? 'Wi-Fi Connected · Server Unreachable (Local Mode)'
                              : 'No Internet Connection · Showing local cached reports',
                          style: GoogleFonts.dmSans(
                            fontSize: 11.5,
                            fontWeight: FontWeight.w600,
                            color: isServerOnly ? const Color(0xFF1E40AF) : AppColors.w700,
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      GestureDetector(
                        onTap: isServerOnly
                            ? _showServerConfigDialog
                            : () => NetworkService.instance.checkConnectivity(),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: isServerOnly ? const Color(0xFFDBEAFE) : AppColors.w100,
                            borderRadius: BorderRadius.circular(6),
                            border: Border.all(
                              color: isServerOnly ? const Color(0xFF93C5FD) : AppColors.w500,
                              width: 0.8,
                            ),
                          ),
                          child: Text(
                            isServerOnly ? 'Config IP' : 'Retry',
                            style: GoogleFonts.dmSans(
                              fontSize: 10.5,
                              fontWeight: FontWeight.w700,
                              color: isServerOnly ? const Color(0xFF1E40AF) : AppColors.w700,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              },
            ),

            // ── Scrollable Body (.mbody) ──
            Expanded(
              child: RefreshIndicator(
                color: AppColors.t600,
                onRefresh: _loadDashboardData,
                child: ListView(
                  padding: const EdgeInsets.all(12),
                  children: [
                    // 1. Abnormal Values Alert Card (only if latest report has abnormal biomarkers)
                    if (_abnormalAlerts.isNotEmpty) ...[
                      CustomCard(
                        variant: CustomCardVariant.alert,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                const Icon(
                                  Icons.warning_amber_rounded,
                                  size: 16,
                                  color: AppColors.e500,
                                ),
                                const SizedBox(width: 7),
                                Text(
                                  '${_abnormalAlerts.length} abnormal value${_abnormalAlerts.length == 1 ? '' : 's'} in latest report',
                                  style: GoogleFonts.dmSans(
                                    fontSize: 13,
                                    fontWeight: FontWeight.w600,
                                    color: AppColors.e700,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 6),
                            ..._abnormalAlerts.take(4).map((alert) {
                              return _buildAbnormalBullet(
                                alert['marker_name']?.toString() ?? '',
                                alert['value']?.toString() ?? '',
                                alert['reference_range']?.toString() ?? 'Standard',
                              );
                            }),
                            const SizedBox(height: 8),
                            ActionButton(
                              label: 'View in Trends →',
                              isSmall: true,
                              variant: ActionButtonVariant.secondary,
                              onPressed: () => _navigateAndRefresh(const HealthTrendsScreen()),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 10),
                    ],

                    // 2. Health Score Gauge Card
                    CustomCard(
                      title: 'Health Score',
                      child: Row(
                        children: [
                          CustomPaint(
                            size: const Size(64, 64),
                            painter: HealthScoreRingPainter(score: _healthScore ?? 0),
                            child: SizedBox(
                              width: 64,
                              height: 64,
                              child: Center(
                                child: Text(
                                  _healthScore != null ? '$_healthScore' : '--',
                                  style: GoogleFonts.dmSans(
                                    fontSize: 15,
                                    fontWeight: FontWeight.w700,
                                    color: AppColors.n900,
                                  ),
                                ),
                              ),
                            ),
                          ),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                RichText(
                                  text: TextSpan(
                                    text: _healthScore != null ? '$_healthScore' : '--',
                                    style: GoogleFonts.dmSans(
                                      fontSize: 26,
                                      fontWeight: FontWeight.w700,
                                      color: AppColors.n900,
                                      letterSpacing: -0.5,
                                    ),
                                    children: const [
                                      TextSpan(
                                        text: '/100',
                                        style: TextStyle(
                                          fontSize: 13,
                                          color: AppColors.n400,
                                          fontWeight: FontWeight.w400,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                                Text(
                                  _healthStatus,
                                  style: GoogleFonts.dmSans(
                                    fontSize: 11.5,
                                    fontWeight: FontWeight.w600,
                                    color: _healthScore == null
                                        ? AppColors.n500
                                        : (_healthScore! >= 85
                                            ? AppColors.s700
                                            : (_healthScore! >= 70 ? AppColors.w700 : AppColors.e700)),
                                  ),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  _healthSubtitle,
                                  style: GoogleFonts.dmSans(
                                    fontSize: 10.5,
                                    color: AppColors.n500,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 10),

                    // 3. Quick Actions Row (.qact)
                    CustomCard(
                      title: 'Quick Actions',
                      child: Row(
                        children: [
                          Expanded(
                            child: _buildQuickActionButton(
                              label: 'Upload',
                              icon: Icons.upload_file_outlined,
                              isPrimary: true,
                              onTap: () => _navigateAndRefresh(UploadSourceScreen(patientId: _userId)),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: _buildQuickActionButton(
                              label: 'Trends',
                              icon: Icons.show_chart_rounded,
                              isPrimary: false,
                              onTap: () => _navigateAndRefresh(const HealthTrendsScreen()),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: _buildQuickActionButton(
                              label: 'Link Dr.',
                              icon: Icons.qr_code_scanner_rounded,
                              isPrimary: false,
                              onTap: () => _navigateAndRefresh(QrShareScreen(patientId: _userId)),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 10),

                    // 4. Latest Report Overview (Dynamic or Clean Empty State)
                    if (_latestReport != null)
                      CustomCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text(
                                  'LATEST REPORT',
                                  style: GoogleFonts.dmSans(
                                    fontSize: 10.5,
                                    fontWeight: FontWeight.w700,
                                    color: AppColors.n500,
                                    letterSpacing: 0.6,
                                  ),
                                ),
                                Text(
                                  _latestReport!['date']?.toString() ?? '',
                                  style: GoogleFonts.dmSans(fontSize: 10.5, color: AppColors.n500),
                                ),
                              ],
                            ),
                            const SizedBox(height: 6),
                            Text(
                              _latestReport!['report_type']?.toString() ?? 'Diagnostic Panel',
                              style: GoogleFonts.dmSans(
                                fontSize: 14,
                                fontWeight: FontWeight.w600,
                                color: AppColors.n900,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              '${_latestReport!['lab_name'] ?? 'Diagnostic Lab'} · ${_latestReport!['total_count'] ?? 0} biomarkers',
                              style: GoogleFonts.dmSans(fontSize: 11.5, color: AppColors.n500),
                            ),
                            const SizedBox(height: 8),
                            Row(
                              children: [
                                if ((_latestReport!['abnormal_count'] ?? 0) > 0) ...[
                                  StatusBadge(
                                    label: '${_latestReport!['abnormal_count']} Abnormal',
                                    variant: StatusBadgeVariant.alert,
                                  ),
                                  const SizedBox(width: 6),
                                ],
                                StatusBadge(
                                  label: '${_latestReport!['normal_count'] ?? 0} Normal',
                                  variant: StatusBadgeVariant.normal,
                                ),
                              ],
                            ),
                            const Divider(height: 18, color: AppColors.n100),
                            ...((_latestReport!['biomarkers'] as List<dynamic>? ?? []).take(5).map((bm) {
                              final bMap = Map<String, dynamic>.from(bm);
                              return _buildBiomarkerRow(
                                bMap['marker_name']?.toString() ?? '',
                                '${bMap['extracted_value']} ${bMap['unit'] ?? ''}',
                                bMap['risk_flag']?.toString() ?? 'normal',
                              );
                            })),
                            const SizedBox(height: 10),
                            ActionButton(
                              label: 'View Trends & Full History →',
                              variant: ActionButtonVariant.secondary,
                              onPressed: () => _navigateAndRefresh(const HealthTrendsScreen()),
                            ),
                          ],
                        ),
                      )
                    else
                      CustomCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Container(
                                  width: 40,
                                  height: 40,
                                  decoration: BoxDecoration(
                                    color: AppColors.t50,
                                    borderRadius: BorderRadius.circular(10),
                                  ),
                                  child: const Icon(Icons.document_scanner_outlined, color: AppColors.t600, size: 22),
                                ),
                                const SizedBox(width: 12),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        'No Lab Reports Uploaded Yet',
                                        style: GoogleFonts.dmSans(
                                          fontSize: 14,
                                          fontWeight: FontWeight.w700,
                                          color: AppColors.n900,
                                        ),
                                      ),
                                      const SizedBox(height: 2),
                                      Text(
                                        'Scan a paper report or select from gallery to extract biomarkers via AI.',
                                        style: GoogleFonts.dmSans(fontSize: 11.5, color: AppColors.n600),
                                      ),
                                    ],
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 12),
                            ActionButton(
                              label: 'Scan / Upload Your First Report →',
                              onPressed: () => _navigateAndRefresh(UploadSourceScreen(patientId: _userId)),
                            ),
                          ],
                        ),
                      ),
                    const SizedBox(height: 10),

                    // 5. AI Longitudinal Health Summary Card (.mc.info)
                    CustomCard(
                      variant: CustomCardVariant.info,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(
                                'AI HEALTH SUMMARY',
                                style: GoogleFonts.dmSans(
                                  fontSize: 10.5,
                                  fontWeight: FontWeight.w700,
                                  color: AppColors.t700,
                                  letterSpacing: 0.6,
                                ),
                              ),
                              const StatusBadge(label: 'AI MODEL', variant: StatusBadgeVariant.teal),
                            ],
                          ),
                          const SizedBox(height: 8),
                          Text(
                            _aiSummary,
                            style: GoogleFonts.dmSans(
                              fontSize: 12.5,
                              color: AppColors.n800,
                              height: 1.6,
                            ),
                          ),
                          const SizedBox(height: 10),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                            decoration: BoxDecoration(
                              color: AppColors.white.withOpacity(0.7),
                              borderRadius: BorderRadius.circular(6),
                              border: Border.all(color: AppColors.t200),
                            ),
                            child: Text(
                              'AI analysis for informational purposes only. Not a medical diagnosis.',
                              style: GoogleFonts.dmSans(
                                fontSize: 10.5,
                                color: AppColors.n600,
                                fontStyle: FontStyle.italic,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 10),

                    // 6. Sparklines Trends Card (shown when biomarkers exist)
                    if (_sparklines.isNotEmpty) ...[
                      CustomCard(
                        child: Column(
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text(
                                  'TRENDS',
                                  style: GoogleFonts.dmSans(
                                    fontSize: 10.5,
                                    fontWeight: FontWeight.w700,
                                    color: AppColors.n500,
                                    letterSpacing: 0.6,
                                  ),
                                ),
                                GestureDetector(
                                  onTap: () => _navigateAndRefresh(const HealthTrendsScreen()),
                                  child: Text(
                                    'View All →',
                                    style: GoogleFonts.dmSans(
                                      fontSize: 11,
                                      fontWeight: FontWeight.w600,
                                      color: AppColors.t600,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 8),
                            ..._sparklines.take(4).map((sp) {
                              final flag = sp['risk_flag']?.toString() ?? 'normal';
                              final rawPts = (sp['points'] as List<dynamic>? ?? [1.0, 1.0])
                                  .map((n) => (n as num).toDouble())
                                  .toList();
                              final color = flag == 'normal'
                                  ? AppColors.s700
                                  : (flag == 'low' ? AppColors.w700 : AppColors.e500);
                              return _buildSparklineRow(
                                sp['marker_name']?.toString() ?? '',
                                sp['display_value']?.toString() ?? '',
                                color,
                                rawPts,
                              );
                            }),
                          ],
                        ),
                      ),
                      const SizedBox(height: 10),
                    ],

                    // 7. Doctor Recommendation Card (if recommendations exist)
                    if (_recommendations.isNotEmpty) ...[
                      CustomCard(
                        title: 'Doctor Recommendation',
                        onTap: () => _navigateAndRefresh(const DoctorRecommendationsScreen()),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Container(
                              width: 34,
                              height: 34,
                              decoration: const BoxDecoration(
                                color: AppColors.t100,
                                shape: BoxShape.circle,
                              ),
                              child: Center(
                                child: Text(
                                  'DR',
                                  style: GoogleFonts.dmSans(
                                    fontSize: 11,
                                    fontWeight: FontWeight.w700,
                                    color: AppColors.t700,
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    '${_recommendations.first['doctor_name']} · ${_recommendations.first['created_at']}',
                                    style: GoogleFonts.dmSans(
                                      fontSize: 12.5,
                                      fontWeight: FontWeight.w600,
                                      color: AppColors.n800,
                                    ),
                                  ),
                                  const SizedBox(height: 3),
                                  Text(
                                    _recommendations.first['clinical_notes']?.toString() ?? '',
                                    style: GoogleFonts.dmSans(
                                      fontSize: 12,
                                      color: AppColors.n700,
                                      height: 1.5,
                                    ),
                                  ),
                                  const SizedBox(height: 6),
                                  Wrap(
                                    spacing: 6,
                                    runSpacing: 4,
                                    children: [
                                      StatusBadge(
                                        label: (_recommendations.first['rec_type']?.toString() ?? 'CLINICAL ADVICE').toUpperCase(),
                                        variant: StatusBadgeVariant.teal,
                                      ),
                                      Builder(
                                        builder: (_) {
                                          final urg = NotificationMonitorService.normalizeUrgency(
                                            _recommendations.first['urgency_level'] ?? _recommendations.first['urgency'],
                                          );
                                          final variant = urg == 'HIGH'
                                              ? StatusBadgeVariant.alert
                                              : (urg == 'MEDIUM' ? StatusBadgeVariant.borderline : StatusBadgeVariant.normal);
                                          return StatusBadge(label: urg, variant: variant);
                                        },
                                      ),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 10),
                    ],

                    // Footer disclaimer
                    Center(
                      child: Text(
                        'HealthSync is a personal health record tool.\nFor medical emergencies, please consult a qualified physician.',
                        textAlign: TextAlign.center,
                        style: GoogleFonts.dmSans(fontSize: 10.5, color: AppColors.n500, height: 1.5),
                      ),
                    ),
                    const SizedBox(height: 12),
                  ],
                ),
              ),
            ),

            // ── Persistent Bottom Navigation Bar (.mbnav) ──
            Container(
              decoration: const BoxDecoration(
                color: AppColors.white,
                border: Border(top: BorderSide(color: AppColors.n200, width: 1)),
              ),
              padding: const EdgeInsets.only(top: 8, bottom: 12),
              child: Row(
                children: [
                  _buildNavItem(0, Icons.home_rounded, 'Home', () {
                    setState(() => _currentNavIndex = 0);
                    _loadDashboardData();
                  }),
                  _buildNavItem(1, Icons.description_outlined, 'Trends', () {
                    _navigateAndRefresh(const HealthTrendsScreen());
                  }),
                  _buildNavItem(2, Icons.show_chart_rounded, 'Timeline', () {
                    _navigateAndRefresh(const HealthTimelineScreen());
                  }),
                  _buildNavItem(3, Icons.person_outline_rounded, 'Profile', () {
                    _navigateAndRefresh(const PatientProfileScreen());
                  }),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildAbnormalBullet(String marker, String value, String target) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 3.0),
      child: Wrap(
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          Text(
            '$marker: ',
            style: GoogleFonts.dmSans(fontSize: 11.5, color: AppColors.e700),
          ),
          ScientificText(
            value,
            style: GoogleFonts.dmSans(
              fontSize: 11.5,
              fontWeight: FontWeight.w700,
              color: AppColors.e700,
            ),
          ),
          ScientificText(
            ' ($target)',
            style: GoogleFonts.dmSans(
              fontSize: 11.5,
              color: AppColors.e700.withValues(alpha: 0.8),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildBiomarkerRow(String name, String value, String flag) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4.0),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Expanded(
            child: Text(
              name,
              overflow: TextOverflow.ellipsis,
              style: GoogleFonts.dmSans(fontSize: 12.5, color: AppColors.n800),
            ),
          ),
          const SizedBox(width: 8),
          ScientificText(
            value,
            style: GoogleFonts.dmMono(
              fontSize: 13,
              fontWeight: FontWeight.w600,
              color: (flag == 'high' || flag == 'critical')
                  ? AppColors.e500
                  : (flag == 'low' ? AppColors.w700 : AppColors.s700),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildQuickActionButton({
    required String label,
    required IconData icon,
    required bool isPrimary,
    required VoidCallback onTap,
  }) {
    return Material(
      color: isPrimary ? AppColors.t600 : AppColors.white,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(
          color: isPrimary ? AppColors.t600 : AppColors.n200,
          width: 1,
        ),
      ),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
          child: Column(
            children: [
              Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: isPrimary ? Colors.white.withOpacity(0.2) : AppColors.t100,
                ),
                child: Icon(
                  icon,
                  size: 18,
                  color: isPrimary ? Colors.white : AppColors.t600,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                label,
                style: GoogleFonts.dmSans(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w600,
                  color: isPrimary ? Colors.white : AppColors.n700,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildSparklineRow(String name, String value, Color color, List<double> points) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6.0),
      child: Row(
        children: [
          SizedBox(
            width: 96,
            child: Text(
              name,
              overflow: TextOverflow.ellipsis,
              style: GoogleFonts.dmSans(fontSize: 11.5, color: AppColors.n600),
            ),
          ),
          Expanded(
            child: SizedBox(
              height: 20,
              child: CustomPaint(
                painter: MiniSparklinePainter(points: points, color: color),
              ),
            ),
          ),
          SizedBox(
            width: 68,
            child: Text(
              value,
              textAlign: TextAlign.end,
              style: GoogleFonts.dmMono(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: color,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildNavItem(int index, IconData icon, String label, VoidCallback onTap) {
    final isActive = _currentNavIndex == index;
    return Expanded(
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              icon,
              size: 22,
              color: isActive ? AppColors.t600 : AppColors.n400,
            ),
            const SizedBox(height: 3),
            Text(
              label,
              style: GoogleFonts.dmSans(
                fontSize: 10,
                fontWeight: isActive ? FontWeight.w600 : FontWeight.w400,
                color: isActive ? AppColors.t600 : AppColors.n500,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Custom Painter for the Health Score Circular Ring (.score-wrap)
class HealthScoreRingPainter extends CustomPainter {
  final int score;

  HealthScoreRingPainter({required this.score});

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final radius = (size.width - 8) / 2;

    // Background track
    final bgPaint = Paint()
      ..color = AppColors.n200
      ..strokeWidth = 6
      ..style = PaintingStyle.stroke;
    canvas.drawCircle(center, radius, bgPaint);

    if (score <= 0) return;

    // Active progress arc
    final progressPaint = Paint()
      ..color = AppColors.t600
      ..strokeWidth = 6
      ..strokeCap = StrokeCap.round
      ..style = PaintingStyle.stroke;

    final sweepAngle = (score / 100.0) * 2 * math.pi;
    canvas.drawArc(
      Rect.fromCircle(center: center, radius: radius),
      -math.pi / 2,
      sweepAngle,
      false,
      progressPaint,
    );
  }

  @override
  bool shouldRepaint(covariant HealthScoreRingPainter oldDelegate) =>
      oldDelegate.score != score;
}

/// Custom Painter for the mini sparkline graphs (.sprow)
class MiniSparklinePainter extends CustomPainter {
  final List<double> points;
  final Color color;

  MiniSparklinePainter({required this.points, required this.color});

  @override
  void paint(Canvas canvas, Size size) {
    if (points.isEmpty) return;

    final minVal = points.reduce(math.min);
    final maxVal = points.reduce(math.max);
    final range = (maxVal - minVal == 0) ? 1.0 : (maxVal - minVal);

    final linePaint = Paint()
      ..color = color
      ..strokeWidth = 1.8
      ..style = PaintingStyle.stroke;

    final path = Path();
    for (int i = 0; i < points.length; i++) {
      final x = points.length == 1 ? size.width / 2 : (size.width / (points.length - 1)) * i;
      final y = size.height - (((points[i] - minVal) / range) * (size.height - 4) + 2);
      if (i == 0) {
        path.moveTo(x, y);
      } else {
        path.lineTo(x, y);
      }
    }

    canvas.drawPath(path, linePaint);

    // Draw endpoint dot
    final lastX = size.width;
    final lastY = size.height - (((points.last - minVal) / range) * (size.height - 4) + 2);
    final dotPaint = Paint()..color = color;
    canvas.drawCircle(Offset(lastX, lastY), 3.0, dotPaint);
  }

  @override
  bool shouldRepaint(covariant MiniSparklinePainter oldDelegate) => true;
}
