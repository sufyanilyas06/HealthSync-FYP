import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../widgets/custom_card.dart';
import '../../widgets/status_badge.dart';
import '../../widgets/action_button.dart';
import '../dashboard/patient_dashboard_screen.dart';
import 'upload_source_screen.dart';

/// HealthSync Report Upload Success Confirmation Screen
/// Implements s-upload-success from ui_templates/mobile_UI.html.
class UploadSuccessScreen extends StatelessWidget {
  final String reportId;
  final int totalExtracted;
  final int abnormalCount;
  final List<Map<String, dynamic>> savedBiomarkers;

  const UploadSuccessScreen({
    super.key,
    required this.reportId,
    this.totalExtracted = 6,
    this.abnormalCount = 3,
    this.savedBiomarkers = const [],
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.n50,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 32.0),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                // Green Checkmark Circle (.check-circle)
                Container(
                  width: 80,
                  height: 80,
                  decoration: const BoxDecoration(
                    color: AppColors.s100,
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(
                    Icons.check_rounded,
                    color: AppColors.s500,
                    size: 44,
                  ),
                ),
                const SizedBox(height: 20),

                // Headline
                Text(
                  'Report Saved!',
                  style: GoogleFonts.dmSans(
                    fontSize: 22,
                    fontWeight: FontWeight.w700,
                    color: AppColors.n900,
                    letterSpacing: -0.3,
                  ),
                ),
                const SizedBox(height: 6),

                // Metrics summary
                Text(
                  '$totalExtracted biomarkers extracted · $abnormalCount flagged abnormal',
                  style: GoogleFonts.dmSans(
                    fontSize: 13.5,
                    color: AppColors.n600,
                  ),
                ),
                const SizedBox(height: 24),

                // Summary Highlights Card (.mc)
                CustomCard(
                  title: 'Summary',
                  child: Column(
                    children: (savedBiomarkers.isNotEmpty
                            ? savedBiomarkers.take(4).toList()
                            : [
                                {'name': 'Glucose (Fasting)', 'val': '168 mg/dL', 'flag': 'high'},
                                {'name': 'HbA1c', 'val': '8.4%', 'flag': 'high'},
                                {'name': 'Total Cholesterol', 'val': '198 mg/dL', 'flag': 'borderline'},
                                {'name': 'HDL Cholesterol', 'val': '48 mg/dL', 'flag': 'normal'},
                              ])
                        .map((b) {
                      final name = b['marker_name'] ?? b['name'];
                      final val = '${b['extracted_value'] ?? ''} ${b['unit'] ?? ''}'.trim();
                      final displayVal = val.isNotEmpty ? val : (b['val'] ?? '');
                      final flag = (b['risk_flag'] ?? b['flag'] ?? 'normal').toString();

                      return Padding(
                        padding: const EdgeInsets.symmetric(vertical: 7.0),
                        child: Row(
                          children: [
                            Expanded(
                              child: Text(
                                name.toString(),
                                style: GoogleFonts.dmSans(
                                  fontSize: 12.5,
                                  color: AppColors.n800,
                                ),
                              ),
                            ),
                            Text(
                              displayVal.toString(),
                              style: GoogleFonts.dmMono(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: flag == 'high'
                                    ? AppColors.e500
                                    : (flag == 'borderline'
                                        ? AppColors.w700
                                        : AppColors.s700),
                              ),
                            ),
                            const SizedBox(width: 8),
                            StatusBadge.fromRiskFlag(flag),
                          ],
                        ),
                      );
                    }).toList(),
                  ),
                ),
                const SizedBox(height: 24),

                // Action Buttons
                ActionButton(
                  label: 'View in Health Timeline',
                  onPressed: () {
                    Navigator.pushAndRemoveUntil(
                      context,
                      MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
                      (route) => false,
                    );
                  },
                ),
                const SizedBox(height: 10),

                ActionButton(
                  label: 'Upload Another Report',
                  variant: ActionButtonVariant.secondary,
                  onPressed: () {
                    Navigator.pushReplacement(
                      context,
                      MaterialPageRoute(builder: (_) => const UploadSourceScreen()),
                    );
                  },
                ),
                const SizedBox(height: 6),

                TextButton(
                  onPressed: () {
                    Navigator.pushAndRemoveUntil(
                      context,
                      MaterialPageRoute(builder: (_) => const PatientDashboardScreen()),
                      (route) => false,
                    );
                  },
                  child: Text(
                    'Go to Dashboard',
                    style: GoogleFonts.dmSans(
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                      color: AppColors.t600,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
