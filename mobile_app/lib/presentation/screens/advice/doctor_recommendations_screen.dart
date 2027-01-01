import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../../core/services/notification_monitor_service.dart';
import '../../widgets/status_badge.dart';

enum RecFilter { all, unread, highPriority }

class DoctorRecommendationItem {
  final String id;
  final String doctorName;
  final String doctorInitials;
  final String specialty;
  final String recType;
  final String date;
  final String urgency; // 'HIGH', 'MEDIUM', 'LOW'
  final String clinicalNotes;
  final String? followUpDate;
  bool isUnread;

  DoctorRecommendationItem({
    required this.id,
    required this.doctorName,
    required this.doctorInitials,
    required this.specialty,
    required this.recType,
    required this.date,
    required this.urgency,
    required this.clinicalNotes,
    this.followUpDate,
    this.isUnread = false,
  });
}

/// HealthSync Doctor Recommendations Screen
/// Exact Flutter reproduction of s-recommendations from ui_templates/mobile_UI.html.
/// Features Filter chips (All, Unread, High Priority), Doctor avatars with clinical initials,
/// urgency badges (HIGH, MED, LOW), unread notifications dots, clinical instructions text,
/// and follow-up timeline tags.
class DoctorRecommendationsScreen extends StatefulWidget {
  const DoctorRecommendationsScreen({super.key});

  @override
  State<DoctorRecommendationsScreen> createState() =>
      _DoctorRecommendationsScreenState();
}

class _DoctorRecommendationsScreenState
    extends State<DoctorRecommendationsScreen> {
  RecFilter _selectedFilter = RecFilter.all;
  bool _isLoading = false;

  final List<DoctorRecommendationItem> _recommendations = [];

  @override
  void initState() {
    super.initState();
    _fetchRemoteRecommendations();
  }

  Future<void> _fetchRemoteRecommendations() async {
    setState(() {
      _isLoading = true;
    });

    try {
      final uid = await ApiClient.instance.getUserId();
      if (uid != null && uid.isNotEmpty && !uid.startsWith('local_')) {
        final response = await ApiClient.instance.get('/api/recommendations/$uid');
        if (response.statusCode == 200 && response.data != null) {
          final List<dynamic> list = response.data is List
              ? response.data
              : (response.data['recommendations'] ?? []);
          if (mounted) {
            setState(() {
              _recommendations.clear();
              final seenIds = <String>[];
              for (var item in list) {
                final recId = item['recommendation_id']?.toString() ??
                    item['id']?.toString() ??
                    'rec-${DateTime.now().millisecondsSinceEpoch}';
                seenIds.add(recId);
                final docName = item['doctor_name']?.toString() ?? 'Consulting Physician';
                final initials = docName
                    .split(' ')
                    .where((s) => s.isNotEmpty && !s.startsWith('Dr'))
                    .map((s) => s[0])
                    .take(2)
                    .join();
                final normalizedUrgency = NotificationMonitorService.normalizeUrgency(
                  item['urgency_level'] ?? item['urgency'],
                );
                _recommendations.add(
                  DoctorRecommendationItem(
                    id: recId,
                    doctorName: docName,
                    doctorInitials: initials.isEmpty ? 'DR' : initials.toUpperCase(),
                    specialty: item['doctor_specialty']?.toString() ??
                        item['specialty']?.toString() ??
                        'Clinical Specialist',
                    recType: item['rec_type']?.toString().trim().isNotEmpty == true
                        ? item['rec_type'].toString().trim()
                        : 'Follow-up Test',
                    date: (item['created_at']?.toString() ?? '').split('T').first,
                    urgency: normalizedUrgency,
                    clinicalNotes: item['clinical_notes']?.toString() ?? item['notes']?.toString() ?? '',
                    followUpDate: item['follow_up_date'] != null
                        ? 'Follow-up: ${item['follow_up_date']}'
                        : null,
                    isUnread: item['is_read'] == false,
                  ),
                );
              }
              NotificationMonitorService.instance.markSeen(seenIds);
            });
          }
        }
      }
    } catch (_) {
      // Offline mode
    } finally {
      if (mounted) {
        setState(() {
          _isLoading = false;
        });
      }
    }
  }

  List<DoctorRecommendationItem> get _filteredList {
    return _recommendations.where((rec) {
      switch (_selectedFilter) {
        case RecFilter.unread:
          return rec.isUnread;
        case RecFilter.highPriority:
          return rec.urgency == 'HIGH';
        case RecFilter.all:
        default:
          return true;
      }
    }).toList();
  }

  void _markAsRead(DoctorRecommendationItem rec) {
    setState(() {
      rec.isUnread = false;
    });
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          'Marked recommendation as read',
          style: GoogleFonts.dmSans(color: Colors.white, fontSize: 13),
        ),
        backgroundColor: AppColors.t700,
        behavior: SnackBarBehavior.floating,
        duration: const Duration(seconds: 1),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final filtered = _filteredList;

    return Scaffold(
      backgroundColor: AppColors.n50,
      body: SafeArea(
        child: Column(
          children: [
            // ── Top Header (.mhdr) ──
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              decoration: const BoxDecoration(
                color: AppColors.white,
                border: Border(bottom: BorderSide(color: AppColors.n100, width: 1)),
              ),
              child: Row(
                children: [
                  GestureDetector(
                    behavior: HitTestBehavior.opaque,
                    onTap: () => Navigator.pop(context),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 4, horizontal: 2),
                      child: Text(
                        '← Back',
                        style: GoogleFonts.dmSans(
                          fontSize: 13.5,
                          fontWeight: FontWeight.w600,
                          color: AppColors.t600,
                        ),
                      ),
                    ),
                  ),
                  Expanded(
                    child: Text(
                      'Recommendations',
                      textAlign: TextAlign.center,
                      style: GoogleFonts.dmSans(
                        fontSize: 16,
                        fontWeight: FontWeight.w600,
                        color: AppColors.n900,
                        letterSpacing: -0.2,
                      ),
                    ),
                  ),
                  const SizedBox(width: 48), // Spacer to balance back button
                ],
              ),
            ),

            // ── Scrollable Body (.mbody) ──
            Expanded(
              child: RefreshIndicator(
                color: AppColors.t600,
                onRefresh: _fetchRemoteRecommendations,
                child: ListView(
                  padding: const EdgeInsets.all(12),
                  children: [
                    // Filter Chips Row
                    Row(
                      children: [
                        _buildFilterChip('All', RecFilter.all),
                        const SizedBox(width: 6),
                        _buildFilterChip('Unread', RecFilter.unread),
                        const SizedBox(width: 6),
                        _buildFilterChip('High Priority', RecFilter.highPriority),
                      ],
                    ),
                    const SizedBox(height: 12),

                    // List of Recommendations
                    if (_isLoading)
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: 40),
                        child: Center(
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            valueColor: AlwaysStoppedAnimation<Color>(AppColors.t600),
                          ),
                        ),
                      )
                    else if (filtered.isEmpty)
                      _buildEmptyState()
                    else
                      for (var rec in filtered) ...[
                        _buildRecommendationCard(rec),
                        const SizedBox(height: 8),
                      ],

                    const SizedBox(height: 12),

                    // Clinical Disclaimer Card
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: AppColors.n50,
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(color: AppColors.n200, width: 1),
                      ),
                      child: Text(
                        'Recommendations are written directly by your verified healthcare providers based on your diagnostic reports. Always consult your doctor before modifying any medication schedule.',
                        style: GoogleFonts.dmSans(
                          fontSize: 11,
                          color: AppColors.n500,
                          height: 1.5,
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildFilterChip(String label, RecFilter filter) {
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

  Widget _buildRecommendationCard(DoctorRecommendationItem rec) {
    StatusBadgeVariant badgeVariant;
    switch (rec.urgency) {
      case 'HIGH':
        badgeVariant = StatusBadgeVariant.alert;
        break;
      case 'MEDIUM':
      case 'MED':
        badgeVariant = StatusBadgeVariant.borderline;
        break;
      case 'LOW':
      default:
        badgeVariant = StatusBadgeVariant.normal;
        break;
    }

    IconData typeIcon;
    switch (rec.recType) {
      case 'Medication Adj.':
        typeIcon = Icons.medication_outlined;
        break;
      case 'Lifestyle Advice':
        typeIcon = Icons.directions_run_rounded;
        break;
      case 'Referral':
        typeIcon = Icons.local_hospital_outlined;
        break;
      case 'General Note':
        typeIcon = Icons.sticky_note_2_outlined;
        break;
      case 'Follow-up Test':
      default:
        typeIcon = Icons.biotech_outlined;
        break;
    }

    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: AppColors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.n200, width: 1),
        boxShadow: const [
          BoxShadow(
            color: Color.fromRGBO(26, 46, 53, 0.05),
            offset: Offset(0, 1),
            blurRadius: 3,
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Header (.rec-header)
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Doctor Initials Avatar (.rec-avatar)
              Container(
                width: 36,
                height: 36,
                decoration: const BoxDecoration(
                  color: AppColors.t100,
                  shape: BoxShape.circle,
                ),
                child: Center(
                  child: Text(
                    rec.doctorInitials,
                    style: GoogleFonts.dmSans(
                      fontSize: 11.5,
                      fontWeight: FontWeight.w700,
                      color: AppColors.t700,
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 10),

              // Doctor Info & Date (.rec-meta)
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Flexible(
                          child: Text(
                            rec.doctorName,
                            style: GoogleFonts.dmSans(
                              fontSize: 13.5,
                              fontWeight: FontWeight.w600,
                              color: AppColors.n900,
                            ),
                          ),
                        ),
                        const SizedBox(width: 6),
                        StatusBadge(
                          label: rec.urgency,
                          variant: badgeVariant,
                          fontSize: 9.5,
                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1.5),
                        ),
                      ],
                    ),
                    const SizedBox(height: 2),
                    Text(
                      '${rec.date} · ${rec.specialty}',
                      style: GoogleFonts.dmSans(
                        fontSize: 11,
                        color: AppColors.n500,
                      ),
                    ),
                  ],
                ),
              ),

              // Unread dot
              if (rec.isUnread)
                GestureDetector(
                  onTap: () => _markAsRead(rec),
                  child: Container(
                    width: 8,
                    height: 8,
                    margin: const EdgeInsets.only(top: 6),
                    decoration: const BoxDecoration(
                      color: AppColors.t600,
                      shape: BoxShape.circle,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 8),

          // Recommendation Type Pill
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
            decoration: BoxDecoration(
              color: AppColors.t50,
              borderRadius: BorderRadius.circular(6),
              border: Border.all(color: AppColors.t200),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(typeIcon, size: 12, color: AppColors.t700),
                const SizedBox(width: 4),
                Text(
                  rec.recType,
                  style: GoogleFonts.dmSans(
                    fontSize: 10.5,
                    fontWeight: FontWeight.w700,
                    color: AppColors.t800,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 8),

          // Clinical Notes Text (.rec-text)
          Text(
            rec.clinicalNotes,
            style: GoogleFonts.dmSans(
              fontSize: 12.5,
              color: AppColors.n700,
              height: 1.6,
            ),
          ),

          // Follow-up Date Tag (.mtag.mtag-t)
          if (rec.followUpDate != null) ...[
            const SizedBox(height: 10),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              decoration: BoxDecoration(
                color: AppColors.t100,
                borderRadius: BorderRadius.circular(20),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.event_outlined, size: 12, color: AppColors.t800),
                  const SizedBox(width: 5),
                  Text(
                    rec.followUpDate!,
                    style: GoogleFonts.dmSans(
                      fontSize: 11,
                      fontWeight: FontWeight.w600,
                      color: AppColors.t800,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildEmptyState() {
    return Container(
      padding: const EdgeInsets.all(32),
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
              Icons.health_and_safety_outlined,
              color: AppColors.t400,
              size: 24,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            'No Recommendations Found',
            style: GoogleFonts.dmSans(
              fontSize: 14,
              fontWeight: FontWeight.w600,
              color: AppColors.n800,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            'You do not have any recommendations matching this filter.',
            textAlign: TextAlign.center,
            style: GoogleFonts.dmSans(
              fontSize: 12,
              color: AppColors.n500,
            ),
          ),
        ],
      ),
    );
  }
}
