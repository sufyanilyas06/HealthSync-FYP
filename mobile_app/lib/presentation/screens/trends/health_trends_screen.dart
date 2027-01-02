import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../../core/database/sqlite_manager.dart';
import '../../../core/utils/unit_formatter.dart';
import '../../widgets/custom_card.dart';
import '../../widgets/status_badge.dart';
import '../../widgets/action_button.dart';
import '../dashboard/patient_dashboard_screen.dart';
import '../timeline/health_timeline_screen.dart';
import '../profile/patient_profile_screen.dart';
import '../report/upload_source_screen.dart';

/// HealthSync Longitudinal Health Trends Screen
/// Dynamic, database-driven implementation of s-trends.
/// Loads cached SQLite observations immediately (zero blank-screen delay),
/// syncs live cloud trends in the background, and renders a crash-safe,
/// interactive native CustomPaint clinical trend chart against reference ranges.
class HealthTrendsScreen extends StatefulWidget {
  final String? initialMarker;

  /// Optional seed biomarkers for testing or pre-loaded navigation.
  final List<Map<String, dynamic>>? initialBiomarkers;
  final String? initialAiSummary;

  const HealthTrendsScreen({
    super.key,
    this.initialMarker,
    this.initialBiomarkers,
    this.initialAiSummary,
  });

  @override
  State<HealthTrendsScreen> createState() => _HealthTrendsScreenState();
}

class _HealthTrendsScreenState extends State<HealthTrendsScreen> {
  String? _selectedMarker;
  String _selectedRange = 'All';
  bool _isLoading = true;
  bool _isSyncingCloud = false;
  String? _userId;

  List<Map<String, dynamic>> _biomarkers = [];
  String _aiSummary = '';

  final List<String> _timeRanges = const ['1M', '3M', '6M', '1Y', 'All'];

  /// Known Pakistani lab reference defaults for offline SQLite fallback.
  static const Map<String, List<double>> _defaultRefRanges = {
    'hba1c': [4.0, 5.6],
    'glycated hemoglobin': [4.0, 5.6],
    'glucose (fasting)': [70.0, 100.0],
    'fasting blood sugar (fbs)': [70.0, 100.0],
    'fasting glucose': [70.0, 100.0],
    'fbs': [70.0, 100.0],
    'total cholesterol': [0.0, 200.0],
    'hdl cholesterol': [40.0, 100.0],
    'ldl cholesterol': [0.0, 100.0],
    'triglycerides': [0.0, 150.0],
    'hemoglobin': [12.0, 16.5],
    'serum creatinine': [0.6, 1.2],
    'creatinine': [0.6, 1.2],
    'tsh': [0.4, 4.0],
    'platelets': [150000.0, 450000.0],
    'wbc': [4000.0, 11000.0],
  };

  @override
  void initState() {
    super.initState();
    _selectedMarker = widget.initialMarker;
    if (widget.initialBiomarkers != null) {
      _biomarkers = widget.initialBiomarkers!
          .map((e) => _normalizeBiomarker(e))
          .toList();
      _aiSummary = widget.initialAiSummary ?? '';
      if (_biomarkers.isNotEmpty &&
          (_selectedMarker == null ||
              !_biomarkers.any((b) => b['name'] == _selectedMarker))) {
        _selectedMarker = _biomarkers.first['name']?.toString();
      }
      _isLoading = false;
    } else {
      _loadTrendsData();
    }
  }

  static double _parseDouble(dynamic v, double fallback) {
    if (v is num) {
      final d = v.toDouble();
      return d.isFinite ? d : fallback;
    }
    if (v is String) {
      final parsed = double.tryParse(v.trim());
      if (parsed != null && parsed.isFinite) return parsed;
    }
    return fallback;
  }

  static Map<String, dynamic> _normalizeBiomarker(Map<String, dynamic> raw) {
    final name = raw['name']?.toString().trim().isNotEmpty == true
        ? raw['name'].toString().trim()
        : (raw['marker_name']?.toString().trim().isNotEmpty == true
            ? raw['marker_name'].toString().trim()
            : 'Biomarker');
    final flag = raw['risk_flag']?.toString().trim().toLowerCase() ?? 'normal';
    final isAbn = raw['isAbnormal'] is bool
        ? raw['isAbnormal'] as bool
        : (flag != 'normal' && flag.isNotEmpty);
    final unit = raw['unit']?.toString() ?? 'mg/dL';

    final defaultRef = _defaultRefRanges[name.toLowerCase()];
    double minRef = _parseDouble(
      raw['min'] ?? raw['min_ref'],
      defaultRef != null ? defaultRef[0] : 70.0,
    );
    double maxRef = _parseDouble(
      raw['max'] ?? raw['max_ref'],
      defaultRef != null ? defaultRef[1] : 100.0,
    );
    if (maxRef < minRef) {
      final tmp = minRef;
      minRef = maxRef;
      maxRef = tmp;
    }

    final rawSeries = raw['series'];
    final List<Map<String, dynamic>> cleanSeries = [];
    if (rawSeries is List) {
      for (final item in rawSeries) {
        if (item is Map) {
          final m = Map<String, dynamic>.from(item);
          cleanSeries.add({
            'value': _parseDouble(m['value'] ?? m['extracted_value'], 0.0),
            'unit': m['unit']?.toString() ?? unit,
            'risk_flag': m['risk_flag']?.toString() ?? flag,
            'date': m['date']?.toString() ?? 'Recorded',
            'timestamp': m['timestamp']?.toString() ?? '',
          });
        }
      }
    }

    final latestVal = _parseDouble(
      raw['latest'] ?? raw['latest_value'],
      cleanSeries.isNotEmpty ? _parseDouble(cleanSeries.last['value'], 0.0) : 0.0,
    );

    final statusLabel = raw['status']?.toString().trim().isNotEmpty == true
        ? raw['status'].toString().trim()
        : (isAbn
            ? '${flag == 'low' ? '↓' : '↑'} ${flag.toUpperCase()}'
            : '✓ Normal');

    return {
      'name': name,
      'isAbnormal': isAbn,
      'risk_flag': flag,
      'unit': unit,
      'min': minRef,
      'max': maxRef,
      'latest': latestVal,
      'status': statusLabel,
      'series': cleanSeries,
    };
  }

  Future<void> _loadTrendsData() async {
    if (mounted) {
      setState(() {
        if (_biomarkers.isEmpty) {
          _isLoading = true;
        } else {
          _isSyncingCloud = true;
        }
      });
    }

    String? uid;
    try {
      uid = await ApiClient.instance.getUserId();
      _userId = uid;
    } catch (_) {
      uid = null;
    }

    // 1. Instant local SQLite cache load so screen renders immediately without waiting on cloud cold-start
    final cachedList = await _loadFromSqlite(uid);
    if (mounted && cachedList.isNotEmpty) {
      setState(() {
        _biomarkers = cachedList;
        _ensureSelectedMarker();
        _isLoading = false;
        _isSyncingCloud = true;
      });
    }

    // 2. Refresh live trends from cloud backend (with self-healing session check)
    try {
      if (uid == null || uid.isEmpty || uid.startsWith('local_')) {
        final healed = await ApiClient.instance
            .ensureCloudSession()
            .timeout(const Duration(seconds: 15), onTimeout: () => false);
        if (healed) {
          uid = await ApiClient.instance.getUserId();
          _userId = uid;
        }
      }

      if (uid != null && uid.isNotEmpty && !uid.startsWith('local_')) {
        final response = await ApiClient.instance
            .get('/api/patients/$uid/dashboard')
            .timeout(const Duration(seconds: 25));

        if (response.statusCode == 200 && response.data is Map) {
          final data = Map<String, dynamic>.from(response.data as Map);
          final rawSparks = data['sparklines'] as List<dynamic>? ?? [];
          final parsed = rawSparks
              .whereType<Map>()
              .map((e) => _normalizeBiomarker(Map<String, dynamic>.from(e)))
              .toList();

          if (mounted) {
            setState(() {
              // Keep cached biomarkers if cloud returned empty but local cache has un-synced reports
              if (parsed.isNotEmpty || _biomarkers.isEmpty) {
                _biomarkers = parsed;
              }
              _ensureSelectedMarker();
              _aiSummary = data['ai_summary']?.toString() ?? '';
              _isLoading = false;
              _isSyncingCloud = false;
            });
          }
          return;
        }
      }
    } catch (_) {
      // Gracefully keep local SQLite cache or empty state
    } finally {
      if (mounted) {
        setState(() {
          _isLoading = false;
          _isSyncingCloud = false;
        });
      }
    }
  }

  Future<List<Map<String, dynamic>>> _loadFromSqlite(String? uid) async {
    try {
      final allCached = await SQLiteManager.instance.getCachedReports();
      if (allCached.isEmpty) return [];

      List<Map<String, dynamic>> userCached = uid != null && uid.isNotEmpty
          ? allCached.where((r) => r['patient_id'] == uid).toList()
          : allCached;

      // Fallback if reports were cached under a local_ id before cloud sync upgraded uid
      if (userCached.isEmpty && uid != null && !uid.startsWith('local_')) {
        userCached = allCached
            .where((r) => (r['patient_id']?.toString() ?? '').startsWith('local_'))
            .toList();
      }

      if (userCached.isEmpty) return [];

      final Map<String, List<Map<String, dynamic>>> grouped = {};
      for (final rep in userCached.reversed) {
        final rawTs = rep['upload_timestamp']?.toString() ?? '';
        final dateStr = rawTs.contains('T') ? rawTs.split('T').first : rawTs;
        final bms = (rep['biomarkers'] as List<dynamic>? ?? []);
        for (final b in bms) {
          if (b is! Map) continue;
          final name = b['marker_name']?.toString().trim().isNotEmpty == true
              ? b['marker_name'].toString().trim()
              : 'Biomarker';
          grouped.putIfAbsent(name, () => []).add({
            'value': _parseDouble(b['extracted_value'], 0.0),
            'unit': b['unit']?.toString() ?? 'mg/dL',
            'risk_flag': b['risk_flag']?.toString() ?? 'normal',
            'date': dateStr.isNotEmpty ? dateStr : 'Recorded',
            'timestamp': rawTs,
          });
        }
      }

      final list = <Map<String, dynamic>>[];
      grouped.forEach((name, series) {
        if (series.isEmpty) return;
        final latest = series.last;
        list.add(_normalizeBiomarker({
          'name': name,
          'risk_flag': latest['risk_flag'],
          'unit': latest['unit'],
          'latest': latest['value'],
          'series': series,
        }));
      });
      return list;
    } catch (_) {
      return [];
    }
  }

  void _ensureSelectedMarker() {
    if (_biomarkers.isEmpty) {
      _selectedMarker = null;
      return;
    }
    if (_selectedMarker == null ||
        !_biomarkers.any((b) => b['name'] == _selectedMarker)) {
      _selectedMarker = _biomarkers.first['name']?.toString();
    }
  }

  Map<String, dynamic>? get _currentBiomarkerInfo {
    if (_biomarkers.isEmpty) return null;
    return _biomarkers.firstWhere(
      (b) => b['name'] == _selectedMarker,
      orElse: () => _biomarkers.first,
    );
  }

  List<Map<String, dynamic>> _filterSeriesByRange(
    List<Map<String, dynamic>> series,
    String range,
  ) {
    if (range == 'All' || series.isEmpty) return series;
    final now = DateTime.now();
    Duration window;
    switch (range) {
      case '1M':
        window = const Duration(days: 31);
        break;
      case '3M':
        window = const Duration(days: 92);
        break;
      case '6M':
        window = const Duration(days: 183);
        break;
      case '1Y':
        window = const Duration(days: 366);
        break;
      default:
        return series;
    }
    final cutoff = now.subtract(window);
    final filtered = series.where((pt) {
      final tsStr = pt['timestamp']?.toString() ?? '';
      final dateStr = pt['date']?.toString() ?? '';
      final dt = DateTime.tryParse(tsStr) ?? DateTime.tryParse(dateStr);
      if (dt == null) return true; // Keep undated points rather than hiding them
      return !dt.isBefore(cutoff);
    }).toList();
    return filtered;
  }

  void _handleBack() {
    if (Navigator.canPop(context)) {
      Navigator.pop(context);
    } else {
      Navigator.pushReplacement(
        context,
        MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final info = _currentBiomarkerInfo;

    return Scaffold(
      backgroundColor: AppColors.n50,
      appBar: AppBar(
        backgroundColor: AppColors.white,
        elevation: 0,
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_new_rounded, size: 18, color: AppColors.t600),
          onPressed: _handleBack,
        ),
        title: Text(
          'Health Trends',
          style: GoogleFonts.dmSans(
            fontSize: 16,
            fontWeight: FontWeight.w600,
            color: AppColors.n900,
          ),
        ),
        centerTitle: true,
        actions: [
          if (_isSyncingCloud)
            const Padding(
              padding: EdgeInsets.symmetric(horizontal: 14),
              child: Center(
                child: SizedBox(
                  width: 16,
                  height: 16,
                  child: CircularProgressIndicator(strokeWidth: 2, color: AppColors.t600),
                ),
              ),
            )
          else
            IconButton(
              icon: const Icon(Icons.refresh_rounded, size: 20, color: AppColors.t600),
              onPressed: _loadTrendsData,
            ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: _isLoading
                  ? Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const CircularProgressIndicator(color: AppColors.t600),
                          const SizedBox(height: 12),
                          Text(
                            'Loading your biomarker trends...',
                            style: GoogleFonts.dmSans(
                              fontSize: 12.5,
                              color: AppColors.n600,
                            ),
                          ),
                        ],
                      ),
                    )
                  : info == null
                      ? _buildEmptyState()
                      : RefreshIndicator(
                          color: AppColors.t600,
                          onRefresh: _loadTrendsData,
                          child: _buildTrendsContent(info),
                        ),
            ),
            _buildBottomNav(context),
          ],
        ),
      ),
    );
  }

  Widget _buildEmptyState() {
    return Padding(
      padding: const EdgeInsets.all(20.0),
      child: Center(
        child: CustomCard(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 56,
                height: 56,
                decoration: BoxDecoration(
                  color: AppColors.t50,
                  borderRadius: BorderRadius.circular(16),
                ),
                child: const Icon(Icons.show_chart_rounded, color: AppColors.t600, size: 30),
              ),
              const SizedBox(height: 14),
              Text(
                'No Biomarker Trends Yet',
                style: GoogleFonts.dmSans(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: AppColors.n900,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                'Upload and verify a lab report to plot your biomarker trends against clinical reference ranges.',
                textAlign: TextAlign.center,
                style: GoogleFonts.dmSans(
                  fontSize: 12.5,
                  color: AppColors.n600,
                  height: 1.5,
                ),
              ),
              const SizedBox(height: 18),
              ActionButton(
                label: 'Upload Lab Report →',
                onPressed: () async {
                  await Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => UploadSourceScreen(patientId: _userId),
                    ),
                  );
                  _loadTrendsData();
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildTrendsContent(Map<String, dynamic> info) {
    final String markerName = info['name']?.toString() ?? 'Biomarker';
    final String unit = formatScientificUnit(info['unit']?.toString() ?? '');
    final bool isAbnormal = info['isAbnormal'] == true;
    final String riskFlag = info['risk_flag']?.toString() ?? (isAbnormal ? 'high' : 'normal');
    final String statusText = info['status']?.toString() ?? (isAbnormal ? '↑ ABNORMAL' : '✓ Normal');
    final double minRef = _parseDouble(info['min'], 70.0);
    final double maxRef = _parseDouble(info['max'], 100.0);
    final double latestValue = _parseDouble(info['latest'], 0.0);

    final rawSeries = info['series'];
    final List<Map<String, dynamic>> fullSeries = rawSeries is List
        ? rawSeries.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList()
        : <Map<String, dynamic>>[];

    final List<Map<String, dynamic>> filteredSeries =
        _filterSeriesByRange(fullSeries, _selectedRange);

    final List<_TrendPoint> chartPoints = [];
    for (int i = 0; i < filteredSeries.length; i++) {
      final item = filteredSeries[i];
      final val = _parseDouble(item['value'], latestValue);
      final rawDate = item['date']?.toString().trim() ?? '';
      final shortDate = rawDate.isNotEmpty
          ? rawDate.split(',').first
          : 'R${i + 1}';
      chartPoints.add(_TrendPoint(value: val, label: shortDate));
    }

    return SingleChildScrollView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.all(12.0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // 1. Horizontal Scrollable Biomarker Chip Selector (.chip-row)
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: _biomarkers.map((b) {
                final bName = b['name']?.toString() ?? 'Biomarker';
                final isSelected = bName == markerName;
                final isAbn = b['isAbnormal'] == true;

                return Padding(
                  padding: const EdgeInsets.only(right: 6.0),
                  child: GestureDetector(
                    onTap: () {
                      setState(() {
                        _selectedMarker = bName;
                      });
                    },
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                      decoration: BoxDecoration(
                        color: isSelected ? AppColors.t100 : AppColors.n100,
                        borderRadius: BorderRadius.circular(20),
                        border: Border.all(
                          color: isSelected ? AppColors.t300 : Colors.transparent,
                        ),
                      ),
                      child: Text(
                        bName,
                        style: GoogleFonts.dmSans(
                          fontSize: 11.5,
                          fontWeight: isSelected ? FontWeight.w600 : FontWeight.w500,
                          color: isSelected
                              ? AppColors.t800
                              : (isAbn ? AppColors.e500 : AppColors.n700),
                        ),
                      ),
                    ),
                  ),
                );
              }).toList(),
            ),
          ),
          const SizedBox(height: 12),

          // 2. Trend Chart Card (.trend-area)
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: AppColors.white,
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: AppColors.n200),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            markerName,
                            style: GoogleFonts.dmSans(
                              fontSize: 15,
                              fontWeight: FontWeight.w600,
                              color: AppColors.n900,
                            ),
                          ),
                          const SizedBox(height: 2),
                          ScientificText(
                            '${_formatMetric(latestValue)} $unit · Ref (${_formatMetric(minRef)}–${_formatMetric(maxRef)})',
                            style: GoogleFonts.dmSans(
                              fontSize: 11,
                              fontWeight: FontWeight.w500,
                              color: isAbnormal ? AppColors.e500 : AppColors.s700,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 8),
                    StatusBadge.fromRiskFlag(
                      isAbnormal ? riskFlag : 'normal',
                      customLabel: statusText,
                    ),
                  ],
                ),
                const SizedBox(height: 12),

                // Time Range Selector
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: _timeRanges.map((range) {
                      final isActive = _selectedRange == range;
                      return Padding(
                        padding: const EdgeInsets.only(right: 6.0),
                        child: GestureDetector(
                          onTap: () {
                            setState(() {
                              _selectedRange = range;
                            });
                          },
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                            decoration: BoxDecoration(
                              color: isActive ? AppColors.t600 : Colors.transparent,
                              borderRadius: BorderRadius.circular(20),
                              border: Border.all(
                                color: isActive ? AppColors.t600 : AppColors.n200,
                              ),
                            ),
                            child: Text(
                              range,
                              style: GoogleFonts.dmSans(
                                fontSize: 11,
                                fontWeight: FontWeight.w500,
                                color: isActive ? Colors.white : AppColors.n600,
                              ),
                            ),
                          ),
                        ),
                      );
                    }).toList(),
                  ),
                ),
                const SizedBox(height: 16),

                // Native Crash-Safe Clinical Trend Chart
                if (chartPoints.isEmpty)
                  Container(
                    height: 150,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: AppColors.n50,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: AppColors.n200),
                    ),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          'No readings in the selected $_selectedRange window.',
                          style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.n600),
                        ),
                        if (fullSeries.isNotEmpty) ...[
                          const SizedBox(height: 8),
                          TextButton(
                            onPressed: () => setState(() => _selectedRange = 'All'),
                            child: Text(
                              'Show All (${fullSeries.length} reading${fullSeries.length == 1 ? '' : 's'})',
                              style: GoogleFonts.dmSans(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: AppColors.t600,
                              ),
                            ),
                          ),
                        ],
                      ],
                    ),
                  )
                else
                  SizedBox(
                    height: 196,
                    width: double.infinity,
                    child: CustomPaint(
                      painter: _ClinicalTrendChartPainter(
                        points: chartPoints,
                        minRef: minRef,
                        maxRef: maxRef,
                      ),
                    ),
                  ),
                const SizedBox(height: 10),

                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 5),
                  decoration: BoxDecoration(
                    color: AppColors.n50,
                    borderRadius: BorderRadius.circular(6),
                  ),
                  child: ScientificText(
                    'Reference range shaded in green (${_formatMetric(minRef)}–${_formatMetric(maxRef)} $unit). Red dots indicate out-of-range values.',
                    style: GoogleFonts.dmSans(fontSize: 10.5, color: AppColors.n500),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),

          if (_aiSummary.isNotEmpty) ...[
            CustomCard(
              variant: CustomCardVariant.info,
              title: 'AI Longitudinal Insight',
              child: Text(
                _aiSummary,
                style: GoogleFonts.dmSans(
                  fontSize: 12.5,
                  color: AppColors.n800,
                  height: 1.6,
                ),
              ),
            ),
            const SizedBox(height: 12),
          ],

          // Related Observations History
          CustomCard(
            title: 'Recorded Observations ($markerName)',
            child: filteredSeries.isEmpty
                ? Padding(
                    padding: const EdgeInsets.symmetric(vertical: 8.0),
                    child: Text(
                      'No recorded observations in this timeframe.',
                      style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.n500),
                    ),
                  )
                : Column(
                    children: filteredSeries.reversed.map((obs) {
                      final flag = obs['risk_flag']?.toString() ?? 'normal';
                      final val = _parseDouble(obs['value'], 0.0);
                      return _buildReportRow(
                        obs['date']?.toString() ?? 'Recorded',
                        '${_formatMetric(val)} $unit',
                        flag,
                      );
                    }).toList(),
                  ),
          ),
          const SizedBox(height: 12),
        ],
      ),
    );
  }

  static String _formatMetric(double v) {
    if (!v.isFinite) return '0';
    if (v.abs() >= 10000) {
      return '${(v / 1000).toStringAsFixed(0)}k';
    }
    if (v == v.roundToDouble()) {
      return v.toInt().toString();
    }
    return v.toStringAsFixed(1);
  }

  Widget _buildReportRow(String title, String val, String flag) {
    final isAbn = flag.toLowerCase() != 'normal';
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8.0),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Expanded(
            child: Text(
              title,
              overflow: TextOverflow.ellipsis,
              style: GoogleFonts.dmSans(
                fontSize: 12.5,
                fontWeight: FontWeight.w500,
                color: AppColors.n800,
              ),
            ),
          ),
          const SizedBox(width: 8),
          ScientificText(
            val,
            style: GoogleFonts.dmMono(
              fontSize: 13,
              fontWeight: FontWeight.w600,
              color: isAbn ? AppColors.e500 : AppColors.s700,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildBottomNav(BuildContext context) {
    return Container(
      decoration: const BoxDecoration(
        color: AppColors.white,
        border: Border(top: BorderSide(color: AppColors.n200, width: 1)),
      ),
      padding: const EdgeInsets.only(top: 8, bottom: 12),
      child: Row(
        children: [
          _buildNavItem(Icons.home_rounded, 'Home', false, () {
            if (Navigator.canPop(context)) {
              Navigator.popUntil(context, (route) => route.isFirst);
            } else {
              Navigator.pushReplacement(
                context,
                MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
              );
            }
          }),
          _buildNavItem(Icons.show_chart_rounded, 'Trends', true, () {}),
          _buildNavItem(Icons.timeline_rounded, 'Timeline', false, () {
            Navigator.pushReplacement(
              context,
              MaterialPageRoute(builder: (_) => const HealthTimelineScreen()),
            );
          }),
          _buildNavItem(Icons.person_outline_rounded, 'Profile', false, () {
            Navigator.pushReplacement(
              context,
              MaterialPageRoute(builder: (_) => const PatientProfileScreen()),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildNavItem(IconData icon, String label, bool isActive, VoidCallback onTap) {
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

class _TrendPoint {
  final double value;
  final String label;

  const _TrendPoint({required this.value, required this.label});
}

/// Native Flutter CustomPainter for longitudinal clinical biomarker trends.
/// Renders shaded normal reference range, gridlines, Y-axis labels, X-axis dates,
/// smooth connecting line with subtle area fill, and highlighted abnormal points.
/// Mathematically guarded against NaN, Infinity, zero-span ranges, and empty lists.
class _ClinicalTrendChartPainter extends CustomPainter {
  final List<_TrendPoint> points;
  final double minRef;
  final double maxRef;

  const _ClinicalTrendChartPainter({
    required this.points,
    required this.minRef,
    required this.maxRef,
  });

  static String _formatAxis(double v) {
    if (!v.isFinite) return '0';
    if (v.abs() >= 1000000) return '${(v / 1000000).toStringAsFixed(1)}M';
    if (v.abs() >= 1000) return '${(v / 1000).toStringAsFixed(v.abs() >= 10000 ? 0 : 1)}k';
    if (v == v.roundToDouble() || v.abs() >= 20) return v.round().toString();
    return v.toStringAsFixed(1);
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (points.isEmpty || size.width <= 40 || size.height <= 40) return;

    const double leftPad = 42.0;
    const double rightPad = 14.0;
    const double topPad = 18.0;
    const double bottomPad = 26.0;

    final chartRect = Rect.fromLTRB(
      leftPad,
      topPad,
      size.width - rightPad,
      size.height - bottomPad,
    );
    if (chartRect.width <= 10 || chartRect.height <= 10) return;

    // 1. Compute safe finite Y bounds including points & reference band
    final safeMinRef = minRef.isFinite ? minRef : 0.0;
    final safeMaxRef = maxRef.isFinite ? math.max(maxRef, safeMinRef) : safeMinRef + 100.0;

    double rawMin = math.min(safeMinRef, points.first.value);
    double rawMax = math.max(safeMaxRef, points.first.value);
    for (final p in points) {
      if (p.value.isFinite) {
        if (p.value < rawMin) rawMin = p.value;
        if (p.value > rawMax) rawMax = p.value;
      }
    }

    final span = (rawMax - rawMin).abs();
    final pad = span < 0.001 ? math.max(1.0, rawMax.abs() * 0.2) : span * 0.18;
    final minY = math.max(0.0, rawMin - pad);
    final maxY = rawMax + pad;
    final yRange = math.max(0.001, maxY - minY);

    double yToPx(double val) {
      final norm = ((val - minY) / yRange).clamp(0.0, 1.0);
      return chartRect.bottom - norm * chartRect.height;
    }

    // 2. Draw horizontal gridlines & Y-axis labels (4 steps)
    final gridPaint = Paint()
      ..color = AppColors.n200
      ..strokeWidth = 0.8;

    const int ySteps = 4;
    for (int i = 0; i <= ySteps; i++) {
      final frac = i / ySteps;
      final val = minY + yRange * frac;
      final py = yToPx(val);
      canvas.drawLine(Offset(chartRect.left, py), Offset(chartRect.right, py), gridPaint);

      final tp = TextPainter(
        text: TextSpan(
          text: _formatAxis(val),
          style: const TextStyle(fontSize: 9.5, color: AppColors.n500),
        ),
        textDirection: TextDirection.ltr,
      )..layout(maxWidth: leftPad - 6);
      tp.paint(canvas, Offset(leftPad - tp.width - 6, py - tp.height / 2));
    }

    // 3. Draw green shaded clinical reference band
    final bandTop = yToPx(safeMaxRef);
    final bandBottom = yToPx(safeMinRef);
    if (bandBottom > bandTop) {
      final refPaint = Paint()..color = AppColors.s100.withValues(alpha: 0.7);
      canvas.drawRect(
        Rect.fromLTRB(chartRect.left, bandTop, chartRect.right, bandBottom),
        refPaint,
      );
      final refEdgePaint = Paint()
        ..color = AppColors.s500.withValues(alpha: 0.35)
        ..strokeWidth = 1.0;
      canvas.drawLine(Offset(chartRect.left, bandTop), Offset(chartRect.right, bandTop), refEdgePaint);
      canvas.drawLine(Offset(chartRect.left, bandBottom), Offset(chartRect.right, bandBottom), refEdgePaint);
    }

    // 4. Compute point coordinates (handle 1-point gracefully by centering / spanning nicely)
    final List<Offset> coords = [];
    if (points.length == 1) {
      final py = yToPx(points.first.value);
      coords.add(Offset(chartRect.left + chartRect.width * 0.5, py));
    } else {
      final dx = chartRect.width / (points.length - 1);
      for (int i = 0; i < points.length; i++) {
        coords.add(Offset(chartRect.left + dx * i, yToPx(points[i].value)));
      }
    }

    // 5. Area fill & Trend Line
    if (coords.length >= 2) {
      final linePath = Path()..moveTo(coords.first.dx, coords.first.dy);
      for (int i = 1; i < coords.length; i++) {
        linePath.lineTo(coords[i].dx, coords[i].dy);
      }

      final fillPath = Path.from(linePath)
        ..lineTo(coords.last.dx, chartRect.bottom)
        ..lineTo(coords.first.dx, chartRect.bottom)
        ..close();

      final fillPaint = Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [
            AppColors.t500.withValues(alpha: 0.20),
            AppColors.t500.withValues(alpha: 0.02),
          ],
        ).createShader(chartRect);
      canvas.drawPath(fillPath, fillPaint);

      final linePaint = Paint()
        ..color = AppColors.t600
        ..strokeWidth = 2.4
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round
        ..style = PaintingStyle.stroke;
      canvas.drawPath(linePath, linePaint);
    } else if (coords.length == 1) {
      // Horizontal reference guide line through single reading
      final guidePaint = Paint()
        ..color = AppColors.t500.withValues(alpha: 0.45)
        ..strokeWidth = 1.6;
      canvas.drawLine(
        Offset(chartRect.left, coords.first.dy),
        Offset(chartRect.right, coords.first.dy),
        guidePaint,
      );
    }

    // 6. Draw data point dots & value callouts
    final int labelStride = points.length <= 4 ? 1 : (points.length / 4).ceil();
    for (int i = 0; i < coords.length; i++) {
      final c = coords[i];
      final val = points[i].value;
      final isOut = val > safeMaxRef || val < safeMinRef;

      final fillColor = isOut ? AppColors.e500 : AppColors.white;
      final strokeColor = isOut ? AppColors.white : AppColors.t600;
      final radius = isOut ? 5.2 : 4.2;

      canvas.drawCircle(c, radius + 1.2, Paint()..color = strokeColor);
      canvas.drawCircle(c, radius - 0.5, Paint()..color = fillColor);

      // Value callout on first, last, or sparse points
      final showValLabel = i == coords.length - 1 || i == 0 || i % labelStride == 0;
      if (showValLabel) {
        final valTp = TextPainter(
          text: TextSpan(
            text: _formatAxis(val),
            style: TextStyle(
              fontSize: 9.5,
              fontWeight: FontWeight.w700,
              color: isOut ? AppColors.e700 : AppColors.t800,
            ),
          ),
          textDirection: TextDirection.ltr,
        )..layout();
        final lx = (c.dx - valTp.width / 2)
            .clamp(chartRect.left, chartRect.right - valTp.width);
        final ly = math.max(2.0, c.dy - radius - valTp.height - 3);
        valTp.paint(canvas, Offset(lx, ly));
      }

      // X-axis date label (prevent overlap by striding)
      final showDate = i == 0 || i == coords.length - 1 || i % labelStride == 0;
      if (showDate) {
        final dateTp = TextPainter(
          text: TextSpan(
            text: points[i].label,
            style: const TextStyle(fontSize: 9.0, color: AppColors.n500),
          ),
          textDirection: TextDirection.ltr,
          maxLines: 1,
          ellipsis: '…',
        )..layout(maxWidth: 68);
        final dx = (c.dx - dateTp.width / 2)
            .clamp(chartRect.left, size.width - dateTp.width - 4);
        dateTp.paint(canvas, Offset(dx, chartRect.bottom + 7));
      }
    }
  }

  @override
  bool shouldRepaint(covariant _ClinicalTrendChartPainter oldDelegate) {
    return oldDelegate.points != points ||
        oldDelegate.minRef != minRef ||
        oldDelegate.maxRef != maxRef;
  }
}
