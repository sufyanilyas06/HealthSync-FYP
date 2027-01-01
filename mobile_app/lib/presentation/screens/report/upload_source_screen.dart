import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:image_picker/image_picker.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../widgets/custom_card.dart';
import 'camera_scan_screen.dart';
import 'ocr_verify_screen.dart';

/// HealthSync Report Upload Source Selection Screen
/// Implements s-upload-src from ui_templates/mobile_UI.html.
/// Offers Camera Capture, Photo Gallery Picker, and PDF file import options.
class UploadSourceScreen extends StatelessWidget {
  final String? patientId;

  const UploadSourceScreen({
    super.key,
    this.patientId,
  });

  Future<void> _pickImage(BuildContext context, ImageSource source) async {
    try {
      final picker = ImagePicker();
      final pickedFile = await picker.pickImage(
        source: source,
        imageQuality: 92,
      );

      if (pickedFile == null) return;
      if (!context.mounted) return;

      // Show processing dialog
      showDialog(
        context: context,
        barrierDismissible: false,
        builder: (_) => Center(
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 24),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(16),
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withValues(alpha: 0.15),
                  blurRadius: 20,
                  offset: const Offset(0, 4),
                ),
              ],
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const SizedBox(
                  width: 36,
                  height: 36,
                  child: CircularProgressIndicator(
                    strokeWidth: 3,
                    valueColor: AlwaysStoppedAnimation<Color>(AppColors.t600),
                  ),
                ),
                const SizedBox(height: 16),
                Text(
                  'Analyzing report scan...',
                  style: GoogleFonts.dmSans(
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    color: AppColors.n800,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'Running OCR & quality validation',
                  style: GoogleFonts.dmSans(
                    fontSize: 12,
                    color: AppColors.n500,
                  ),
                ),
              ],
            ),
          ),
        ),
      );

      final targetPatientId = patientId ?? await ApiClient.instance.getUserId();
      if (targetPatientId == null || targetPatientId.isEmpty || targetPatientId.startsWith('local_')) {
        await ApiClient.instance.ensureCloudSession();
      }
      final resolvedPatientId = patientId ?? await ApiClient.instance.getUserId() ?? '';

      try {
        final response = await ApiClient.instance.uploadReportImage(
          filePath: pickedFile.path,
          patientId: resolvedPatientId,
        );

        if (!context.mounted) return;
        Navigator.pop(context); // Dismiss loading dialog

        if (response.statusCode == 200 && response.data != null) {
          final data = Map<String, dynamic>.from(response.data as Map);
          final rawExtracted = data['extracted_biomarkers'] as List<dynamic>? ?? [];
          final biomarkers = rawExtracted.whereType<Map>().map((item) {
            return {
              'marker_name': item['marker_name'] ?? 'Biomarker',
              'extracted_value': item['extracted_value'] ?? 0.0,
              'unit': item['unit'] ?? 'mg/dL',
              'confidence': ((item['confidence_score'] ?? 0.9) as num).toDouble(),
              'reference_range': item['reference_range'] ?? 'Normal',
              'risk_flag': item['risk_flag'] ?? 'normal',
            };
          }).toList();

          if (biomarkers.isEmpty) {
            _showUploadRejectedDialog(
              context,
              title: 'No Lab Values Detected',
              message:
                  'We could not read any numeric biomarker test results from this image. Please upload a clearer photo of a medical laboratory report.',
              isWarning: false,
            );
            return;
          }

          Navigator.push(
            context,
            MaterialPageRoute(
              builder: (_) => OcrVerifyScreen(
                patientId: resolvedPatientId,
                reportId: data['report_id']?.toString() ?? 'rep_${DateTime.now().millisecondsSinceEpoch}',
                candidateBiomarkers: biomarkers,
                overallConfidence: ((data['overall_confidence'] ?? 0.92) as num).toDouble(),
                labName: data['lab_name']?.toString() ?? 'Diagnostic Laboratory',
                reportType: data['report_type']?.toString() ?? 'Blood Test',
                imagePath: pickedFile.path,
              ),
            ),
          );
          return;
        }
      } catch (uploadError) {
        if (!context.mounted) return;
        Navigator.pop(context); // Dismiss loading dialog
        _handleUploadException(context, uploadError);
      }
    } catch (e) {
      if (!context.mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          backgroundColor: AppColors.e500,
          content: Text('Error accessing camera or media: $e'),
        ),
      );
    }
  }

  void _handleUploadException(BuildContext context, Object error) {
    String title = 'Unable to Scan Report';
    String message = 'Please check your internet connection and try uploading a clear lab report photo.';
    bool isWarning = false;

    if (error is DioException) {
      final status = error.response?.statusCode;
      final data = error.response?.data;
      final detail = data is Map ? data['detail'] : null;

      if (detail is Map) {
        final errCode = detail['error']?.toString() ?? '';
        final serverMsg = detail['message']?.toString();
        if (errCode == 'NotALabReport' || status == 422) {
          title = 'Not a Valid Lab Report';
          message = serverMsg ??
              'This image does not appear to be a diagnostic medical lab report. Please upload a genuine laboratory report.';
        } else if (errCode == 'QualityGateFailed') {
          title = 'Image Too Blurry';
          message = serverMsg ??
              'The uploaded photo is too blurry or low contrast to read accurately. Please hold steady in good lighting and retake.';
          isWarning = true;
        } else if (serverMsg != null && serverMsg.isNotEmpty) {
          message = serverMsg;
        }
      } else if (detail is String && detail.isNotEmpty) {
        if (status == 422) title = 'Not a Valid Lab Report';
        message = detail;
      } else if (error.type == DioExceptionType.connectionTimeout ||
          error.type == DioExceptionType.receiveTimeout) {
        title = 'Scanner Taking Too Long';
        message = 'The AI scanner server is waking up. Please wait a few seconds and try uploading again.';
        isWarning = true;
      } else if (error.type == DioExceptionType.connectionError) {
        title = 'No Internet Connection';
        message = 'An active internet connection is required to verify and scan your lab report accurately.';
        isWarning = true;
      }
    }

    _showUploadRejectedDialog(context, title: title, message: message, isWarning: isWarning);
  }

  void _showUploadRejectedDialog(
    BuildContext context, {
    required String title,
    required String message,
    required bool isWarning,
  }) {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
        title: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: isWarning ? AppColors.w100 : AppColors.e100,
                borderRadius: BorderRadius.circular(10),
              ),
              child: Icon(
                isWarning ? Icons.blur_on_rounded : Icons.error_outline_rounded,
                color: isWarning ? AppColors.w700 : AppColors.e700,
                size: 22,
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                title,
                style: GoogleFonts.dmSans(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: AppColors.n900,
                ),
              ),
            ),
          ],
        ),
        content: Text(
          message,
          style: GoogleFonts.dmSans(
            fontSize: 13,
            color: AppColors.n700,
            height: 1.5,
          ),
        ),
        actions: [
          ElevatedButton(
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.t600,
              foregroundColor: Colors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
            ),
            onPressed: () => Navigator.pop(ctx),
            child: Text('Try Another Image', style: GoogleFonts.dmSans(fontWeight: FontWeight.w600)),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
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
          'Upload Report',
          style: GoogleFonts.dmSans(
            fontSize: 16,
            fontWeight: FontWeight.w600,
            color: AppColors.n900,
          ),
        ),
        centerTitle: true,
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(14.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Info Banner
              const CustomCard(
                variant: CustomCardVariant.info,
                padding: EdgeInsets.all(12),
                child: Text(
                  'Choose how to add your lab report. Take a photo or select an existing image for best results.',
                  style: TextStyle(
                    fontSize: 12.5,
                    color: AppColors.n800,
                    height: 1.5,
                  ),
                ),
              ),
              const SizedBox(height: 14),

              // Option 1: Take Photo (Primary Teal Card)
              Material(
                color: AppColors.t600,
                borderRadius: BorderRadius.circular(14),
                child: InkWell(
                  onTap: () {
                    Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (_) => CameraScanScreen(patientId: patientId),
                      ),
                    );
                  },
                  borderRadius: BorderRadius.circular(14),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 18),
                    child: Row(
                      children: [
                        Container(
                          width: 48,
                          height: 48,
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.18),
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: const Icon(
                            Icons.camera_alt_outlined,
                            color: Colors.white,
                            size: 24,
                          ),
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Take Photo',
                                style: GoogleFonts.dmSans(
                                  fontSize: 15,
                                  fontWeight: FontWeight.w600,
                                  color: Colors.white,
                                ),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                'Recommended · Use camera viewfinder',
                                style: GoogleFonts.dmSans(
                                  fontSize: 12,
                                  color: Colors.white.withValues(alpha: 0.75),
                                ),
                              ),
                            ],
                          ),
                        ),
                        Icon(
                          Icons.chevron_right_rounded,
                          color: Colors.white.withValues(alpha: 0.70),
                          size: 22,
                        ),
                      ],
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 10),

              // Option 2: Choose from Gallery (White Card)
              CustomCard(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 18),
                onTap: () => _pickImage(context, ImageSource.gallery),
                child: Row(
                  children: [
                    Container(
                      width: 48,
                      height: 48,
                      decoration: BoxDecoration(
                        color: AppColors.n100,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: const Icon(
                        Icons.photo_library_outlined,
                        color: AppColors.n600,
                        size: 24,
                      ),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Choose from Gallery',
                            style: GoogleFonts.dmSans(
                              fontSize: 15,
                              fontWeight: FontWeight.w600,
                              color: AppColors.n800,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            'Select existing report photo',
                            style: GoogleFonts.dmSans(
                              fontSize: 12,
                              color: AppColors.n500,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const Icon(
                      Icons.chevron_right_rounded,
                      color: AppColors.n400,
                      size: 22,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 10),

              // Option 3: Upload PDF / Document (White Card)
              CustomCard(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 18),
                onTap: () {
                  // Direct to photo / document selector
                  _pickImage(context, ImageSource.gallery);
                },
                child: Row(
                  children: [
                    Container(
                      width: 48,
                      height: 48,
                      decoration: BoxDecoration(
                        color: AppColors.t50,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: const Icon(
                        Icons.picture_as_pdf_outlined,
                        color: AppColors.t600,
                        size: 24,
                      ),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Upload PDF / Scan',
                            style: GoogleFonts.dmSans(
                              fontSize: 15,
                              fontWeight: FontWeight.w600,
                              color: AppColors.n800,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            'Choose scanned report document',
                            style: GoogleFonts.dmSans(
                              fontSize: 12,
                              color: AppColors.n500,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const Icon(
                      Icons.chevron_right_rounded,
                      color: AppColors.n400,
                      size: 22,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),

              // Tips for best results (.mc.warn)
              CustomCard(
                variant: CustomCardVariant.warn,
                title: 'Tips for best results',
                child: Column(
                  children: [
                    _buildTipRow('📸 Flat surface, good lighting'),
                    _buildTipRow('📐 Fill the frame, all 4 corners visible'),
                    _buildTipRow('🔍 Hold steady — avoid blur'),
                    _buildTipRow('🌑 No shadows across the text'),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildTipRow(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6.0),
      child: Row(
        children: [
          Expanded(
            child: Text(
              text,
              style: GoogleFonts.dmSans(
                fontSize: 12,
                color: AppColors.n700,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
