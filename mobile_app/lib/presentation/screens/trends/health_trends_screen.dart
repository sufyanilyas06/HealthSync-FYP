import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:fl_chart/fl_chart.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../../core/database/sqlite_manager.dart';
import '../../widgets/custom_card.dart';
import '../../widgets/status_badge.dart';
import '../../widgets/action_button.dart';
import '../report/upload_source_screen.dart';

/// HealthSync Longitudinal Health Trends Screen
/// Dynamic, database-driven implementation of s-trends.
/// Plots interactive fl_chart LineChart from the patient's verified biomarker observations.
class HealthTrendsScreen extends StatefulWidget {
  final String? initialMarker;

  const HealthTrendsScreen({
    super.key,
    this.initialMarker,
  });

  @override
  State<HealthTrendsScreen> createState() => _HealthTrendsScreenState();
}

class _HealthTrendsScreenState extends State<HealthTrendsScreen> {
  String? _selectedMarker;
  String _selectedRange = '6M';
  bool _isLoading = true;
  String? _userId;

  List<Map<String, dynamic>> _biomarkers = [];
  String _aiSummary = '';

  final List<String> _timeRanges = ['1M', '3M', '6M', '1Y', 'All'];

  @override
  void initState() {
    super.initState();
    _selectedMarker = widget.initialMarker;
    _loadTrendsData();
  }

  Future<void> _loadTrendsData() async {
    setState(() => _isLoading = true);

    final uid = await ApiClient.instance.getUserId();
    _userId = uid;

    if (uid != null && uid.isNotEmpty && !uid.startsWith('local_')) {
      try {
        final response = await ApiClient.instance.get('/api/patients/$uid/dashboard');
        if (response.statusCode == 200 && response.data != null) {
          final data = response.data;
          final sparks = (data['sparklines'] as List<dynamic>? ?? [])
              .map((e) => Map<String, dynamic>.from(e))
              .toList();

          if (mounted) {
            setState(() {
              _biomarkers = sparks.map((sp) {
                final flag = sp['risk_flag']?.toString() ?? 'normal';
                final isAbn = flag != 'normal';
                return {
                  'name': sp['marker_name']?.toString() ?? 'Biomarker',
                  'isAbnormal': isAbn,
                  'risk_flag': flag,
                  'unit': sp['unit']?.toString() ?? 'mg/dL',
                  'min': (sp['min_ref'] as num?)?.toDouble() ?? 70.0,
                  'max': (sp['max_ref'] as num?)?.toDouble() ?? 100.0,
                  'latest': (sp['latest_value'] as num?)?.toDouble() ?? 0.0,
                  'status': isAbn ? '↑ ${flag.toUpperCase()}' : '✓ Normal',
                  'series': (sp['series'] as List<dynamic>? ?? [])
                      .map((s) => Map<String, dynamic>.from(s))
                      .toList(),
                };
              }).toList();

              if (_biomarkers.isNotEmpty &&
                  (_selectedMarker == null ||
                      !_biomarkers.any((b) => b['name'] == _selectedMarker))) {
                _selectedMarker = _biomarkers.first['name'];
              }
              _aiSummary = data['ai_summary']?.toString() ?? '';
              _isLoading = false;
            });
          }
          return;
        }
      } catch (_) {}
    }

    // Offline SQLite fallback for current user
    try {
      final allCached = await SQLiteManager.instance.getCachedReports();
      final userCached = uid != null
          ? allCached.where((r) => r['patient_id'] == uid).toList()
          : allCached;

      if (userCached.isNotEmpty) {
        final Map<String, List<Map<String, dynamic>>> grouped = {};
        for (final rep in userCached.reversed) {
          final dateStr = (rep['upload_timestamp']?.toString() ?? '').split('T').first;
          final bms = (rep['biomarkers'] as List<dynamic>? ?? []);
          for (final b in bms) {
            final name = b['marker_name']?.toString() ?? 'Biomarker';
            grouped.putIfAbsent(name, () => []).add({
              'value': (b['extracted_value'] as num?)?.toDouble() ?? 0.0,
              'unit': b['unit']?.toString() ?? 'mg/dL',
              'risk_flag': b['risk_flag']?.toString() ?? 'normal',
              'date': dateStr,
            });
          }
        }

        final list = <Map<String, dynamic>>[];
        grouped.forEach((name, series) {
          final latest = series.last;
          final flag = latest['risk_flag']?.toString() ?? 'normal';
          final isAbn = flag != 'normal';
          list.add({
            'name': name,
            'isAbnormal': isAbn,
            'risk_flag': flag,
            'unit': latest['unit'],
            'min': 70.0,
            'max': 120.0,
            'latest': latest['value'],
            'status': isAbn ? '↑ ${flag.toUpperCase()}' : '✓ Normal',
            'series': series,
          });
        });

        if (mounted) {
          setState(() {
            _biomarkers = list;
            if (_biomarkers.isNotEmpty && _selectedMarker == null) {
              _selectedMarker = _biomarkers.first['name'];
            }
            _isLoading = false;
          });
        }
        return;
      }
    } catch (_) {}

    if (mounted) {
      setState(() {
        _biomarkers = [];
        _isLoading = false;
      });
    }
  }

  Map<String, dynamic>? get _currentBiomarkerInfo {
    if (_biomarkers.isEmpty) return null;
    return _biomarkers.firstWhere(
      (b) => b['name'] == _selectedMarker,
      orElse: () => _biomarkers.first,
    );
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
          onPressed: () => Navigator.pop(context),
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
          IconButton(
            icon: const Icon(Icons.refresh_rounded, size: 20, color: AppColors.t600),
            onPressed: _loadTrendsData,
          ),
        ],
      ),
      body: SafeArea(
        child: _isLoading
            ? const Center(child: CircularProgressIndicator(color: AppColors.t600))
            : info == null
                ? Padding(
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
                  )
                : _buildTrendsContent(info),
      ),
    );
  }

  Widget _buildTrendsContent(Map<String, dynamic> info) {
    final double minRef = (info['min'] as num?)?.toDouble() ?? 70.0;
    final double maxRef = (info['max'] as num?)?.toDouble() ?? 100.0;
    final List<Map<String, dynamic>> series =
        (info['series'] as List<Map<String, dynamic>>?) ?? [];

    final List<FlSpot> spots = [];
    final List<String> labels = [];

    for (int i = 0; i < series.length; i++) {
      final v = (series[i]['value'] as num?)?.toDouble() ?? 0.0;
      spots.add(FlSpot(i.toDouble(), v));
      labels.add(series[i]['date']?.toString().split(',').first ?? 'R${i + 1}');
    }
    if (spots.length == 1) {
      spots.add(FlSpot(1.0, spots.first.y));
      labels.add('Latest');
    }

    final allVals = [
      ...spots.map((s) => s.y),
      minRef,
      maxRef,
    ];
    final double minY = math.max(0.0, (allVals.reduce(math.min) * 0.80));
    final double maxY = (allVals.reduce(math.max) * 1.15) + 5;
    final double interval = math.max(1.0, ((maxY - minY) / 4).roundToDouble());

    return SingleChildScrollView(
      padding: const EdgeInsets.all(12.0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // 1. Horizontal Scrollable Biomarker Chip Selector (.chip-row)
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: _biomarkers.map((b) {
                final isSelected = b['name'] == _selectedMarker;
                final isAbn = b['isAbnormal'] as bool;

                return Padding(
                  padding: const EdgeInsets.only(right: 6.0),
                  child: GestureDetector(
                    onTap: () {
                      setState(() {
                        _selectedMarker = b['name'];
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
                        b['name'],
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

          // 2. Trend Area with fl_chart (.trend-area)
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
                            info['name'],
                            style: GoogleFonts.dmSans(
                              fontSize: 15,
                              fontWeight: FontWeight.w600,
                              color: AppColors.n900,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            '${info['latest']} ${info['unit']} · Reference (${minRef.toStringAsFixed(1)}–${maxRef.toStringAsFixed(1)})',
                            style: GoogleFonts.dmSans(
                              fontSize: 11,
                              fontWeight: FontWeight.w500,
                              color: info['isAbnormal'] ? AppColors.e500 : AppColors.s700,
                            ),
                          ),
                        ],
                      ),
                    ),
                    StatusBadge.fromRiskFlag(
                      info['isAbnormal'] ? 'high' : 'normal',
                      customLabel: info['status'],
                    ),
                  ],
                ),
                const SizedBox(height: 12),

                Row(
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
                const SizedBox(height: 18),

                SizedBox(
                  height: 180,
                  child: LineChart(
                    LineChartData(
                      minX: 0,
                      maxX: math.max(1.0, (spots.length - 1).toDouble()),
                      minY: minY,
                      maxY: maxY,
                      gridData: FlGridData(
                        show: true,
                        drawVerticalLine: false,
                        horizontalInterval: interval,
                      ),
                      titlesData: FlTitlesData(
                        leftTitles: AxisTitles(
                          sideTitles: SideTitles(
                            showTitles: true,
                            reservedSize: 36,
                            interval: interval,
                            getTitlesWidget: (value, meta) {
                              return Text(
                                value.toStringAsFixed(0),
                                style: GoogleFonts.dmSans(
                                  fontSize: 9.5,
                                  color: AppColors.n500,
                                ),
                              );
                            },
                          ),
                        ),
                        bottomTitles: AxisTitles(
                          sideTitles: SideTitles(
                            showTitles: true,
                            reservedSize: 22,
                            interval: 1,
                            getTitlesWidget: (value, meta) {
                              final idx = value.toInt();
                              if (idx >= 0 && idx < labels.length) {
                                return Text(
                                  labels[idx],
                                  style: GoogleFonts.dmSans(
                                    fontSize: 9.5,
                                    color: AppColors.n500,
                                  ),
                                );
                              }
                              return const SizedBox.shrink();
                            },
                          ),
                        ),
                        topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
                        rightTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
                      ),
                      borderData: FlBorderData(show: false),
                      rangeAnnotations: RangeAnnotations(
                        horizontalRangeAnnotations: [
                          HorizontalRangeAnnotation(
                            y1: minRef,
                            y2: maxRef,
                            color: AppColors.s100.withOpacity(0.65),
                          ),
                        ],
                      ),
                      lineBarsData: [
                        LineChartBarData(
                          spots: spots,
                          isCurved: false,
                          color: AppColors.t600,
                          barWidth: 2.2,
                          isStrokeCapRound: true,
                          dotData: FlDotData(
                            show: true,
                            getDotPainter: (spot, percent, barData, index) {
                              final isOut = spot.y > maxRef || spot.y < minRef;
                              return FlDotCirclePainter(
                                radius: isOut ? 5.0 : 3.5,
                                color: isOut ? AppColors.e500 : Colors.white,
                                strokeWidth: 2,
                                strokeColor: isOut ? Colors.white : AppColors.t600,
                              );
                            },
                          ),
                        ),
                      ],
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
                  child: Text(
                    'Reference range shaded in green (${minRef.toStringAsFixed(1)}–${maxRef.toStringAsFixed(1)} ${info['unit']}).',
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
            title: 'Recorded Observations (${info['name']})',
            child: Column(
              children: series.reversed.map((obs) {
                final flag = obs['risk_flag']?.toString() ?? 'normal';
                return _buildReportRow(
                  obs['date']?.toString() ?? 'Recorded',
                  '${obs['value']} ${info['unit']}',
                  flag,
                );
              }).toList(),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildReportRow(String title, String val, String flag) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8.0),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(
            title,
            style: GoogleFonts.dmSans(
              fontSize: 12.5,
              fontWeight: FontWeight.w500,
              color: AppColors.n800,
            ),
          ),
          Text(
            val,
            style: GoogleFonts.dmMono(
              fontSize: 13,
              fontWeight: FontWeight.w600,
              color: flag != 'normal' ? AppColors.e500 : AppColors.s700,
            ),
          ),
        ],
      ),
    );
  }
}
