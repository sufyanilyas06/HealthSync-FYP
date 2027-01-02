import 'dart:io';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:intl/intl.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../../core/database/sqlite_manager.dart';
import '../../../core/utils/unit_formatter.dart';
import '../../widgets/custom_card.dart';
import '../../widgets/status_badge.dart';
import '../../widgets/action_button.dart';
import 'upload_success_screen.dart';

/// HealthSync Human-in-the-Loop (HITL) OCR Verification Gate (NFR-C-01, US-06)
/// Implements s-ocr from ui_templates/mobile_UI.html.
/// Enables patient to review, tap-to-correct, and confirm candidate biomarkers
/// before any observations are committed to the longitudinal database.
class OcrVerifyScreen extends StatefulWidget {
  final String patientId;
  final String reportId;
  final List<Map<String, dynamic>> candidateBiomarkers;
  final double overallConfidence;
  final String labName;
  final String reportType;
  final String? imagePath;

  const OcrVerifyScreen({
    super.key,
    required this.patientId,
    required this.reportId,
    required this.candidateBiomarkers,
    this.overallConfidence = 0.85,
    this.labName = 'Aga Khan Diagnostic Laboratories',
    this.reportType = 'Blood Test',
    this.imagePath,
  });

  @override
  State<OcrVerifyScreen> createState() => _OcrVerifyScreenState();
}

class _OcrVerifyScreenState extends State<OcrVerifyScreen> {
  late List<Map<String, dynamic>> _items;
  late List<TextEditingController> _valueControllers;
  late TextEditingController _labNameController;
  late String _selectedReportType;
  late DateTime _selectedDate;
  bool _isSaving = false;

  final List<String> _reportTypeOptions = [
    'Blood Test',
    'Lipid Panel',
    'Thyroid Panel',
    'Renal / Kidney Function',
    'Complete Blood Count (CBC)',
    'Liver Function Test (LFT)',
  ];

  @override
  void initState() {
    super.initState();
    _items = List<Map<String, dynamic>>.from(widget.candidateBiomarkers);
    _valueControllers = _items
        .map((item) => TextEditingController(text: item['extracted_value']?.toString() ?? ''))
        .toList();
    _labNameController = TextEditingController(text: widget.labName);
    _selectedReportType = _reportTypeOptions.contains(widget.reportType)
        ? widget.reportType
        : _reportTypeOptions.first;
    _selectedDate = DateTime.now();
  }

  @override
  void dispose() {
    for (final c in _valueControllers) {
      c.dispose();
    }
    _labNameController.dispose();
    super.dispose();
  }

  void _addNewBiomarkerRow() {
    setState(() {
      _items.add({
        'marker_name': 'New Biomarker',
        'extracted_value': '',
        'unit': 'mg/dL',
        'confidence': 1.0,
        'reference_range': 'Normal',
        'risk_flag': 'normal',
      });
      _valueControllers.add(TextEditingController(text: ''));
    });
  }

  void _saveVerifiedReport() async {
    setState(() {
      _isSaving = true;
    });

    final List<Map<String, dynamic>> confirmedList = [];
    int abnormalCount = 0;

    for (int i = 0; i < _items.length; i++) {
      final textVal = _valueControllers[i].text.trim();
      final numVal = double.tryParse(textVal) ?? 0.0;
      final flag = _items[i]['risk_flag']?.toString() ?? 'normal';
      if (flag != 'normal') abnormalCount++;

      confirmedList.add({
        'record_id': _items[i]['record_id'] ?? 'rec_${DateTime.now().microsecondsSinceEpoch}_$i',
        'marker_name': _items[i]['marker_name'],
        'extracted_value': numVal,
        'unit': _items[i]['unit'] ?? 'mg/dL',
        'risk_flag': flag,
      });
    }

    try {
      // 1. Commit transactionally to FastAPI backend (Sprint 2, TC-06)
      await ApiClient.instance.put(
        '/api/reports/${widget.reportId}/verify',
        data: {
          'confirm': true,
          'patient_id': widget.patientId,
          'lab_name': _labNameController.text,
          'report_type': _selectedReportType,
          'report_date': DateFormat('yyyy-MM-dd').format(_selectedDate),
          'edited_biomarkers': confirmedList,
          'biomarkers': confirmedList,
        },
      );
    } catch (_) {
      // Offline mode or simulated fallback
    }

    // 2. Cache verified report locally into SQLite for offline availability (US-17)
    try {
      await SQLiteManager.instance.cacheReports([
        {
          'report_id': widget.reportId,
          'patient_id': widget.patientId,
          'upload_timestamp': _selectedDate.toIso8601String(),
          'verification_status': 'verified',
          'summary': '${_labNameController.text} · ${confirmedList.length} values',
          'biomarkers': confirmedList,
        }
      ]);
    } catch (e) {
      debugPrint('SQLite local caching note: $e');
    }

    if (!mounted) return;
    setState(() {
      _isSaving = false;
    });

    // 3. Navigate to Success Confirmation
    Navigator.pushReplacement(
      context,
      MaterialPageRoute(
        builder: (_) => UploadSuccessScreen(
          reportId: widget.reportId,
          totalExtracted: confirmedList.length,
          abnormalCount: abnormalCount,
          savedBiomarkers: confirmedList,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final confPercent = (widget.overallConfidence * 100).toInt();

    return Scaffold(
      backgroundColor: AppColors.n50,
      appBar: AppBar(
        backgroundColor: AppColors.white,
        elevation: 0,
        leading: TextButton(
          onPressed: () => Navigator.pop(context),
          child: Text(
            '← Retake',
            style: GoogleFonts.dmSans(
              fontSize: 12.5,
              fontWeight: FontWeight.w500,
              color: AppColors.t600,
            ),
          ),
        ),
        title: Text(
          'Verify Values',
          style: GoogleFonts.dmSans(
            fontSize: 16,
            fontWeight: FontWeight.w600,
            color: AppColors.n900,
          ),
        ),
        centerTitle: true,
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 12.0),
            child: TextButton(
              onPressed: _isSaving ? null : _saveVerifiedReport,
              child: Text(
                'Save',
                style: GoogleFonts.dmSans(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  color: AppColors.t600,
                ),
              ),
            ),
          ),
        ],
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(12.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Info Banner
              const CustomCard(
                variant: CustomCardVariant.info,
                padding: EdgeInsets.all(10),
                child: Text(
                  'Review extracted values. Tap any number to correct it. Yellow rows have lower confidence.',
                  style: TextStyle(fontSize: 12, color: AppColors.t700, height: 1.5),
                ),
              ),
              const SizedBox(height: 10),

              // Report Image Preview with Confidence Badge (Real Photo + Pinch to Zoom)
              Container(
                height: 150,
                clipBehavior: Clip.antiAlias,
                decoration: BoxDecoration(
                  color: AppColors.n100,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: AppColors.n200),
                ),
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    if (widget.imagePath != null && File(widget.imagePath!).existsSync())
                      InteractiveViewer(
                        minScale: 1.0,
                        maxScale: 4.0,
                        child: Image.file(
                          File(widget.imagePath!),
                          fit: BoxFit.cover,
                        ),
                      )
                    else
                      Center(
                        child: Icon(
                          Icons.description_outlined,
                          size: 48,
                          color: AppColors.n400.withValues(alpha: 0.6),
                        ),
                      ),
                    Positioned(
                      top: 6,
                      left: 8,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.92),
                          borderRadius: BorderRadius.circular(4),
                        ),
                        child: Text(
                          'Original · Pinch to zoom',
                          style: GoogleFonts.dmSans(fontSize: 10, color: AppColors.n700, fontWeight: FontWeight.w500),
                        ),
                      ),
                    ),
                    Positioned(
                      top: 6,
                      right: 8,
                      child: StatusBadge(
                        label: '$confPercent% confident',
                        variant: StatusBadgeVariant.normal,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 10),

              // Interactive Editable Biomarkers Table (.ocr-tbl)
              CustomCard(
                padding: const EdgeInsets.all(10),
                child: Column(
                  children: [
                    // Table Header
                    Padding(
                      padding: const EdgeInsets.only(bottom: 8.0),
                      child: Row(
                        children: [
                          Expanded(
                            flex: 4,
                            child: Text(
                              'TEST',
                              style: GoogleFonts.dmSans(
                                fontSize: 10,
                                fontWeight: FontWeight.w700,
                                color: AppColors.n500,
                                letterSpacing: 0.5,
                              ),
                            ),
                          ),
                          Expanded(
                            flex: 3,
                            child: Text(
                              'VALUE',
                              style: GoogleFonts.dmSans(
                                fontSize: 10,
                                fontWeight: FontWeight.w700,
                                color: AppColors.n500,
                                letterSpacing: 0.5,
                              ),
                            ),
                          ),
                          Expanded(
                            flex: 3,
                            child: Text(
                              'RANGE',
                              style: GoogleFonts.dmSans(
                                fontSize: 10,
                                fontWeight: FontWeight.w700,
                                color: AppColors.n500,
                                letterSpacing: 0.5,
                              ),
                            ),
                          ),
                          Expanded(
                            flex: 2,
                            child: Text(
                              'STATUS',
                              textAlign: TextAlign.end,
                              style: GoogleFonts.dmSans(
                                fontSize: 10,
                                fontWeight: FontWeight.w700,
                                color: AppColors.n500,
                                letterSpacing: 0.5,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const Divider(height: 1, color: AppColors.n200),

                    // Table Rows
                    ListView.separated(
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      itemCount: _items.length,
                      separatorBuilder: (_, __) => const Divider(height: 1, color: AppColors.n100),
                      itemBuilder: (context, index) {
                        final item = _items[index];
                        final conf = (item['confidence'] as num?)?.toDouble() ?? 1.0;
                        final isLowConf = conf < 0.70 || item['risk_flag'] == 'low_confidence';
                        final flag = item['risk_flag']?.toString() ?? 'normal';

                        return Container(
                          color: isLowConf ? const Color(0xFFFFFDF0) : Colors.transparent,
                          padding: const EdgeInsets.symmetric(vertical: 6.0),
                          child: Row(
                            children: [
                              // Test Name + Formatted Scientific Unit
                              Expanded(
                                flex: 4,
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      item['marker_name'] ?? '',
                                      style: GoogleFonts.dmSans(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w500,
                                        color: AppColors.n800,
                                      ),
                                    ),
                                    if ((item['unit']?.toString() ?? '').isNotEmpty)
                                      ScientificText(
                                        formatScientificUnit(item['unit']?.toString()),
                                        style: GoogleFonts.dmSans(
                                          fontSize: 10,
                                          color: AppColors.n500,
                                        ),
                                      ),
                                  ],
                                ),
                              ),

                              // Editable Value Box
                              Expanded(
                                flex: 3,
                                child: Container(
                                  height: 32,
                                  margin: const EdgeInsets.only(right: 6),
                                  child: TextField(
                                    controller: _valueControllers[index],
                                    keyboardType: const TextInputType.numberWithOptions(decimal: true),
                                    style: GoogleFonts.dmMono(
                                      fontSize: 12,
                                      fontWeight: FontWeight.w600,
                                      color: isLowConf ? AppColors.w700 : AppColors.n900,
                                    ),
                                    decoration: InputDecoration(
                                      contentPadding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
                                      filled: true,
                                      fillColor: isLowConf ? const Color(0xFFFFFDF0) : AppColors.white,
                                      enabledBorder: OutlineInputBorder(
                                        borderRadius: BorderRadius.circular(5),
                                        borderSide: BorderSide(
                                          color: isLowConf ? AppColors.w500 : AppColors.n300,
                                          width: isLowConf ? 1.5 : 1.0,
                                        ),
                                      ),
                                      focusedBorder: OutlineInputBorder(
                                        borderRadius: BorderRadius.circular(5),
                                        borderSide: const BorderSide(color: AppColors.t500, width: 1.5),
                                      ),
                                    ),
                                  ),
                                ),
                              ),

                              // Reference Range
                              Expanded(
                                flex: 3,
                                child: ScientificText(
                                  item['reference_range']?.toString() ?? '',
                                  style: GoogleFonts.dmSans(
                                    fontSize: 10.5,
                                    color: AppColors.n500,
                                  ),
                                ),
                              ),

                              // Risk Status Badge
                              Expanded(
                                flex: 2,
                                child: Align(
                                  alignment: Alignment.centerRight,
                                  child: StatusBadge.fromRiskFlag(flag),
                                ),
                              ),
                            ],
                          ),
                        );
                      },
                    ),
                    const SizedBox(height: 8),

                    // Add Missing Value Button
                    ActionButton(
                      label: 'Add Missing Value',
                      variant: ActionButtonVariant.secondary,
                      isSmall: true,
                      icon: const Icon(Icons.add, size: 14, color: AppColors.t700),
                      onPressed: _addNewBiomarkerRow,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 12),

              // Metadata Form: Report Type & Date
              Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Report Type', style: GoogleFonts.dmSans(fontSize: 12, fontWeight: FontWeight.w500, color: AppColors.n700)),
                        const SizedBox(height: 4),
                        Container(
                          height: 42,
                          padding: const EdgeInsets.symmetric(horizontal: 10),
                          decoration: BoxDecoration(
                            color: AppColors.white,
                            borderRadius: BorderRadius.circular(10),
                            border: Border.all(color: AppColors.n300, width: 1.5),
                          ),
                          child: DropdownButtonHideUnderline(
                            child: DropdownButton<String>(
                              value: _selectedReportType,
                              isExpanded: true,
                              icon: const Icon(Icons.arrow_drop_down, color: AppColors.n600),
                              style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.n900),
                              items: _reportTypeOptions.map((opt) {
                                return DropdownMenuItem<String>(
                                  value: opt,
                                  child: Text(opt, overflow: TextOverflow.ellipsis),
                                );
                              }).toList(),
                              onChanged: (val) {
                                if (val != null) setState(() => _selectedReportType = val);
                              },
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Date', style: GoogleFonts.dmSans(fontSize: 12, fontWeight: FontWeight.w500, color: AppColors.n700)),
                        const SizedBox(height: 4),
                        GestureDetector(
                          onTap: () async {
                            final picked = await showDatePicker(
                              context: context,
                              initialDate: _selectedDate,
                              firstDate: DateTime(2020),
                              lastDate: DateTime.now(),
                            );
                            if (picked != null) setState(() => _selectedDate = picked);
                          },
                          child: Container(
                            height: 42,
                            padding: const EdgeInsets.symmetric(horizontal: 10),
                            decoration: BoxDecoration(
                              color: AppColors.white,
                              borderRadius: BorderRadius.circular(10),
                              border: Border.all(color: AppColors.n300, width: 1.5),
                            ),
                            alignment: Alignment.centerLeft,
                            child: Text(
                              DateFormat('dd-MMM-yyyy').format(_selectedDate),
                              style: GoogleFonts.dmSans(fontSize: 12.5, color: AppColors.n900),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),

              // Lab Name Field
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Lab Name', style: GoogleFonts.dmSans(fontSize: 12, fontWeight: FontWeight.w500, color: AppColors.n700)),
                  const SizedBox(height: 4),
                  SizedBox(
                    height: 42,
                    child: TextField(
                      controller: _labNameController,
                      style: GoogleFonts.dmSans(fontSize: 13, color: AppColors.n900),
                      decoration: InputDecoration(
                        contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                        border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),

              // Mandatory Informational Disclaimer (.disc)
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: AppColors.n100,
                  borderRadius: BorderRadius.circular(6),
                  border: Border.all(color: AppColors.n200),
                ),
                child: Text(
                  'Please verify all values against your original report. OCR may occasionally misread values.',
                  style: GoogleFonts.dmSans(fontSize: 10.5, color: AppColors.n600, height: 1.5),
                ),
              ),
              const SizedBox(height: 14),

              // Save Report Button
              ActionButton(
                label: 'Save Report',
                isLoading: _isSaving,
                onPressed: _saveVerifiedReport,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
