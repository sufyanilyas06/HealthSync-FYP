import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:intl/intl.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../../core/database/sqlite_manager.dart';
import '../../widgets/custom_card.dart';
import '../../widgets/status_badge.dart';
import '../../widgets/action_button.dart';
import '../advice/doctor_recommendations_screen.dart';
import '../trends/health_trends_screen.dart';
import '../profile/patient_profile_screen.dart';
import '../report/upload_source_screen.dart';

enum TimelineFilter { all, reports, recs, threeMonths, sixMonths }

enum TimelineItemType {
  alertReport,      // '!' red dot
  doctorRec,        // 'R' teal dot
  standardReport,   // 'L', 'T', 'B' teal dot
}

class TimelineEntry {
  final String id;
  final String date;
  final String title;
  final String subtitle;
  final String monthGroup;
  final TimelineItemType type;
  final String dotChar;
  final List<Map<String, String>> badges;
  final String? doctorName;
  final String? priority;
  final String? labName;
  final DateTime timestamp;

  TimelineEntry({
    required this.id,
    required this.date,
    required this.title,
    required this.subtitle,
    required this.monthGroup,
    required this.type,
    required this.dotChar,
    required this.badges,
    required this.timestamp,
    this.doctorName,
    this.priority,
    this.labName,
  });
}

/// HealthSync Health Timeline Screen
/// Dynamic, database-driven implementation of s-timeline.
/// Builds chronological health history from the patient's verified LabReports and ClinicalRecommendations.
class HealthTimelineScreen extends StatefulWidget {
  const HealthTimelineScreen({super.key});

  @override
  State<HealthTimelineScreen> createState() => _HealthTimelineScreenState();
}

class _HealthTimelineScreenState extends State<HealthTimelineScreen> {
  TimelineFilter _selectedFilter = TimelineFilter.all;
  bool _isLoading = true;
  String? _userId;
  final List<TimelineEntry> _allEntries = [];

  @override
  void initState() {
    super.initState();
    _loadTimelineData();
  }

  Future<void> _loadTimelineData() async {
    if (mounted && _allEntries.isEmpty) {
      setState(() => _isLoading = true);
    }

    String? uid;
    try {
      uid = await ApiClient.instance.getUserId();
      _userId = uid;
    } catch (_) {
      uid = null;
    }

    final List<TimelineEntry> entries = [];

    if (uid != null && uid.isNotEmpty && !uid.startsWith('local_')) {
      try {
        final response = await ApiClient.instance
            .get('/api/patients/$uid/reports')
            .timeout(const Duration(seconds: 25));
        if (response.statusCode == 200 && response.data != null) {
          final data = response.data;
          final reports = (data['reports'] as List<dynamic>? ?? []);
          final recs = (data['recommendations'] as List<dynamic>? ?? []);

          for (final r in reports) {
            final rep = Map<String, dynamic>.from(r);
            final ts = DateTime.tryParse(rep['upload_timestamp']?.toString() ?? '') ?? DateTime.now();
            final bms = (rep['biomarkers'] as List<dynamic>? ?? []);
            final labName = rep['lab_name']?.toString() ?? 'Diagnostic Laboratory';
            final repType = rep['report_type']?.toString() ?? 'Diagnostic Report';

            int abnCount = 0;
            final badges = <Map<String, String>>[];
            for (final b in bms) {
              final flag = b['risk_flag']?.toString() ?? 'normal';
              if (flag != 'normal') {
                abnCount++;
                if (badges.length < 3) {
                  badges.add({
                    'label': '${b['marker_name']} ${b['extracted_value']}',
                    'type': 'alert',
                  });
                }
              }
            }
            if (badges.isEmpty) {
              badges.add({'label': 'All Normal', 'type': 'normal'});
            }

            entries.add(
              TimelineEntry(
                id: rep['report_id']?.toString() ?? '',
                date: DateFormat('MMM dd, yyyy').format(ts),
                title: repType,
                subtitle: '$labName · ${bms.length} values${abnCount > 0 ? ' · $abnCount abnormal' : ''}',
                monthGroup: DateFormat('MMMM yyyy').format(ts).toUpperCase(),
                type: abnCount > 0 ? TimelineItemType.alertReport : TimelineItemType.standardReport,
                dotChar: abnCount > 0 ? '!' : 'L',
                badges: badges,
                labName: labName,
                timestamp: ts,
              ),
            );
          }

          for (final recItem in recs) {
            final rec = Map<String, dynamic>.from(recItem);
            final ts = DateTime.tryParse(rec['created_at']?.toString() ?? '') ?? DateTime.now();
            final docName = rec['doctor_name']?.toString() ?? 'Consulting Physician';
            final recType = rec['rec_type']?.toString() ?? 'Clinical Recommendation';
            final rawUrg = (rec['urgency_level'] ?? rec['urgency'] ?? 'Medium').toString().trim().toUpperCase();
            final urgBadgeType = (rawUrg == 'HIGH' || rawUrg == 'CRITICAL')
                ? 'alert'
                : (rawUrg == 'LOW' ? 'normal' : 'teal');
            entries.add(
              TimelineEntry(
                id: rec['recommendation_id']?.toString() ?? '',
                date: '${DateFormat('MMM dd, yyyy').format(ts)} · $docName',
                title: recType,
                subtitle: rec['clinical_notes']?.toString() ?? '',
                monthGroup: DateFormat('MMMM yyyy').format(ts).toUpperCase(),
                type: TimelineItemType.doctorRec,
                dotChar: 'R',
                badges: [
                  {'label': recType.toUpperCase(), 'type': 'teal'},
                  {'label': rawUrg == 'MED' ? 'MEDIUM' : rawUrg, 'type': urgBadgeType},
                ],
                doctorName: docName,
                priority: rawUrg,
                timestamp: ts,
              ),
            );
          }

          entries.sort((a, b) => b.timestamp.compareTo(a.timestamp));
          if (mounted) {
            setState(() {
              _allEntries
                ..clear()
                ..addAll(entries);
              _isLoading = false;
            });
          }
          return;
        }
      } catch (_) {}
    }

    // Offline SQLite fallback for current patient
    try {
      final allCached = await SQLiteManager.instance.getCachedReports();
      final userCached = uid != null
          ? allCached.where((r) => r['patient_id'] == uid).toList()
          : allCached;

      for (final rep in userCached) {
        final ts = DateTime.tryParse(rep['upload_timestamp']?.toString() ?? '') ?? DateTime.now();
        final bms = (rep['biomarkers'] as List<dynamic>? ?? []);
        int abnCount = 0;
        final badges = <Map<String, String>>[];
        for (final b in bms) {
          final flag = b['risk_flag']?.toString() ?? 'normal';
          if (flag != 'normal') {
            abnCount++;
            if (badges.length < 3) {
              badges.add({
                'label': '${b['marker_name']} ${b['extracted_value']}',
                'type': 'alert',
              });
            }
          }
        }
        if (badges.isEmpty) {
          badges.add({'label': 'All Normal', 'type': 'normal'});
        }

        entries.add(
          TimelineEntry(
            id: rep['report_id']?.toString() ?? '',
            date: DateFormat('MMM dd, yyyy').format(ts),
            title: 'Verified Lab Report',
            subtitle: '${rep['summary'] ?? 'Diagnostic Scan'}${abnCount > 0 ? ' · $abnCount abnormal' : ''}',
            monthGroup: DateFormat('MMMM yyyy').format(ts).toUpperCase(),
            type: abnCount > 0 ? TimelineItemType.alertReport : TimelineItemType.standardReport,
            dotChar: abnCount > 0 ? '!' : 'L',
            badges: badges,
            timestamp: ts,
          ),
        );
      }
    } catch (_) {}

    if (mounted) {
      setState(() {
        _allEntries
          ..clear()
          ..addAll(entries);
        _isLoading = false;
      });
    }
  }

  List<TimelineEntry> get _filteredEntries {
    final now = DateTime.now();
    return _allEntries.where((entry) {
      switch (_selectedFilter) {
        case TimelineFilter.reports:
          return entry.type == TimelineItemType.alertReport ||
              entry.type == TimelineItemType.standardReport;
        case TimelineFilter.recs:
          return entry.type == TimelineItemType.doctorRec;
        case TimelineFilter.threeMonths:
          final cutoff = DateTime(now.year, now.month - 3, now.day);
          return entry.timestamp.isAfter(cutoff);
        case TimelineFilter.sixMonths:
          final cutoff = DateTime(now.year, now.month - 6, now.day);
          return entry.timestamp.isAfter(cutoff);
        case TimelineFilter.all:
        default:
          return true;
      }
    }).toList();
  }

  Map<String, List<TimelineEntry>> get _groupedEntries {
    final Map<String, List<TimelineEntry>> map = {};
    for (var entry in _filteredEntries) {
      if (!map.containsKey(entry.monthGroup)) {
        map[entry.monthGroup] = [];
      }
      map[entry.monthGroup]!.add(entry);
    }
    return map;
  }

  @override
  Widget build(BuildContext context) {
    final grouped = _groupedEntries;

    return Scaffold(
      backgroundColor: AppColors.n50,
      body: SafeArea(
        child: Column(
          children: [
            // ── Top Header (.mhdr) ──
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
              decoration: const BoxDecoration(
                color: AppColors.white,
                border: Border(bottom: BorderSide(color: AppColors.n100, width: 1)),
              ),
              child: Row(
                children: [
                  Text(
                    'Timeline',
                    style: GoogleFonts.dmSans(
                      fontSize: 16,
                      fontWeight: FontWeight.w600,
                      color: AppColors.n900,
                      letterSpacing: -0.2,
                    ),
                  ),
                  const Spacer(),
                  GestureDetector(
                    onTap: _loadTimelineData,
                    child: Container(
                      width: 34,
                      height: 34,
                      decoration: BoxDecoration(
                        color: AppColors.n100,
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: const Icon(
                        Icons.refresh_rounded,
                        size: 18,
                        color: AppColors.n600,
                      ),
                    ),
                  ),
                ],
              ),
            ),

            // ── Scrollable Body (.mbody) ──
            Expanded(
              child: _isLoading
                  ? const Center(child: CircularProgressIndicator(color: AppColors.t600))
                  : ListView(
                      padding: const EdgeInsets.all(12),
                      children: [
                        // Filter chips row
                        SingleChildScrollView(
                          scrollDirection: Axis.horizontal,
                          child: Row(
                            children: [
                              _buildFilterChip('All', TimelineFilter.all),
                              const SizedBox(width: 6),
                              _buildFilterChip('Reports', TimelineFilter.reports),
                              const SizedBox(width: 6),
                              _buildFilterChip('Recs', TimelineFilter.recs),
                              const SizedBox(width: 6),
                              _buildFilterChip('3M', TimelineFilter.threeMonths),
                              const SizedBox(width: 6),
                              _buildFilterChip('6M', TimelineFilter.sixMonths),
                            ],
                          ),
                        ),
                        const SizedBox(height: 12),

                        if (grouped.isEmpty)
                          _buildEmptyState()
                        else
                          CustomCard(
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                for (var groupEntry in grouped.entries) ...[
                                  _buildMonthHeader(groupEntry.key),
                                  const SizedBox(height: 8),
                                  for (int i = 0; i < groupEntry.value.length; i++)
                                    _buildTimelineItem(
                                      entry: groupEntry.value[i],
                                      isLastInGroup: i == groupEntry.value.length - 1,
                                    ),
                                  const SizedBox(height: 8),
                                ],
                              ],
                            ),
                          ),

                        const SizedBox(height: 12),

                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                          decoration: BoxDecoration(
                            color: AppColors.n50,
                            borderRadius: BorderRadius.circular(6),
                            border: Border.all(color: AppColors.n200, width: 1),
                          ),
                          child: Text(
                            'The chronological timeline correlates your verified lab reports with physician consultations.',
                            style: GoogleFonts.dmSans(
                              fontSize: 10.5,
                              color: AppColors.n500,
                              height: 1.5,
                            ),
                          ),
                        ),
                        const SizedBox(height: 14),
                      ],
                    ),
            ),

            // ── Bottom Nav (.mbnav) ──
            _buildBottomNav(context),
          ],
        ),
      ),
    );
  }

  Widget _buildFilterChip(String label, TimelineFilter filter) {
    final isSelected = _selectedFilter == filter;
    return GestureDetector(
      onTap: () {
        setState(() {
          _selectedFilter = filter;
        });
      },
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
        decoration: BoxDecoration(
          color: isSelected ? AppColors.t100 : AppColors.n100,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: isSelected ? AppColors.t300 : Colors.transparent,
            width: 1,
          ),
        ),
        child: Text(
          label,
          style: GoogleFonts.dmSans(
            fontSize: 12,
            fontWeight: isSelected ? FontWeight.w600 : FontWeight.w500,
            color: isSelected ? AppColors.t800 : AppColors.n700,
          ),
        ),
      ),
    );
  }

  Widget _buildMonthHeader(String month) {
    return Padding(
      padding: const EdgeInsets.only(top: 6, bottom: 4),
      child: Text(
        month,
        style: GoogleFonts.dmSans(
          fontSize: 11,
          fontWeight: FontWeight.w700,
          color: AppColors.n400,
          letterSpacing: 0.8,
        ),
      ),
    );
  }

  Widget _buildTimelineItem({
    required TimelineEntry entry,
    required bool isLastInGroup,
  }) {
    Color dotBg;
    Color dotBorder;
    Color dotTextColor;

    switch (entry.type) {
      case TimelineItemType.alertReport:
        dotBg = AppColors.e100;
        dotBorder = AppColors.e500;
        dotTextColor = AppColors.e700;
        break;
      case TimelineItemType.doctorRec:
        dotBg = AppColors.t50;
        dotBorder = AppColors.t400;
        dotTextColor = AppColors.t700;
        break;
      case TimelineItemType.standardReport:
      default:
        dotBg = AppColors.t100;
        dotBorder = AppColors.t300;
        dotTextColor = AppColors.t700;
        break;
    }

    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 32,
            child: Column(
              children: [
                Container(
                  width: 26,
                  height: 26,
                  decoration: BoxDecoration(
                    color: dotBg,
                    shape: BoxShape.circle,
                    border: Border.all(color: dotBorder, width: 2),
                  ),
                  child: Center(
                    child: Text(
                      entry.dotChar,
                      style: GoogleFonts.dmSans(
                        fontSize: 10,
                        fontWeight: FontWeight.w700,
                        color: dotTextColor,
                      ),
                    ),
                  ),
                ),
                if (!isLastInGroup)
                  Expanded(
                    child: Container(
                      width: 2,
                      color: AppColors.n200,
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(width: 8),

          Expanded(
            child: InkWell(
              onTap: () {
                if (entry.type == TimelineItemType.doctorRec) {
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (context) => const DoctorRecommendationsScreen(),
                    ),
                  );
                } else {
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (context) => const HealthTrendsScreen(),
                    ),
                  );
                }
              },
              borderRadius: BorderRadius.circular(8),
              child: Padding(
                padding: const EdgeInsets.only(bottom: 16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      entry.date,
                      style: GoogleFonts.dmSans(
                        fontSize: 10.5,
                        color: AppColors.n500,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      entry.title,
                      style: GoogleFonts.dmSans(
                        fontSize: 13.5,
                        fontWeight: FontWeight.w600,
                        color: AppColors.n900,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      entry.subtitle,
                      style: GoogleFonts.dmSans(
                        fontSize: 11.5,
                        color: AppColors.n600,
                        height: 1.4,
                      ),
                    ),
                    if (entry.badges.isNotEmpty) ...[
                      const SizedBox(height: 6),
                      Wrap(
                        spacing: 6,
                        runSpacing: 4,
                        children: entry.badges.map((b) {
                          StatusBadgeVariant variant;
                          switch (b['type']) {
                            case 'alert':
                              variant = StatusBadgeVariant.alert;
                              break;
                            case 'borderline':
                              variant = StatusBadgeVariant.borderline;
                              break;
                            case 'teal':
                              variant = StatusBadgeVariant.teal;
                              break;
                            case 'normal':
                            default:
                              variant = StatusBadgeVariant.normal;
                              break;
                          }
                          return StatusBadge(
                            label: b['label'] ?? '',
                            variant: variant,
                            fontSize: 9.5,
                            padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                          );
                        }).toList(),
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildEmptyState() {
    return Container(
      padding: const EdgeInsets.all(28),
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: AppColors.n200),
      ),
      child: Column(
        children: [
          Container(
            width: 48,
            height: 48,
            decoration: const BoxDecoration(
              color: AppColors.t50,
              shape: BoxShape.circle,
            ),
            child: const Icon(
              Icons.event_note_rounded,
              color: AppColors.t600,
              size: 24,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            _allEntries.isEmpty ? 'Your Health Timeline is Empty' : 'No Events Match Filter',
            style: GoogleFonts.dmSans(
              fontSize: 14.5,
              fontWeight: FontWeight.w700,
              color: AppColors.n800,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            _allEntries.isEmpty
                ? 'Scan or upload your first diagnostic lab report to start building your longitudinal health timeline.'
                : 'Try selecting "All" to see your complete record.',
            textAlign: TextAlign.center,
            style: GoogleFonts.dmSans(
              fontSize: 12,
              color: AppColors.n500,
              height: 1.5,
            ),
          ),
          if (_allEntries.isEmpty) ...[
            const SizedBox(height: 16),
            ActionButton(
              label: 'Upload Lab Report →',
              onPressed: () async {
                await Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => UploadSourceScreen(patientId: _userId)),
                );
                _loadTimelineData();
              },
            ),
          ],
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
          _buildNavItem(context, 0, Icons.home_rounded, 'Home', false, () {
            Navigator.popUntil(context, (route) => route.isFirst);
          }),
          _buildNavItem(context, 1, Icons.description_outlined, 'Trends', false, () {
            Navigator.pushReplacement(
              context,
              MaterialPageRoute(builder: (context) => const HealthTrendsScreen()),
            );
          }),
          _buildNavItem(context, 2, Icons.show_chart_rounded, 'Timeline', true, () {}),
          _buildNavItem(context, 3, Icons.person_outline_rounded, 'Profile', false, () {
            Navigator.pushReplacement(
              context,
              MaterialPageRoute(builder: (context) => const PatientProfileScreen()),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildNavItem(
    BuildContext context,
    int index,
    IconData icon,
    String label,
    bool isActive,
    VoidCallback onTap,
  ) {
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
