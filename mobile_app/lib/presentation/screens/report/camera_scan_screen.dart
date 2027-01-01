import 'dart:io';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:camera/camera.dart';
import 'package:image_picker/image_picker.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import 'ocr_verify_screen.dart';

/// HealthSync Camera Document Scanner Screen
/// Implements s-camera from ui_templates/mobile_UI.html.
/// Features hardware camera preview, 4 teal corner alignment brackets (.cam-corner),
/// animated laser scanline (.cam-scan), native system camera/gallery fallbacks,
/// and blur/clarity validation gate (TC-04).
class CameraScanScreen extends StatefulWidget {
  final String? patientId;
  final bool openGalleryOnStart;

  const CameraScanScreen({
    super.key,
    this.patientId,
    this.openGalleryOnStart = false,
  });

  @override
  State<CameraScanScreen> createState() => _CameraScanScreenState();
}

class _CameraScanScreenState extends State<CameraScanScreen>
    with SingleTickerProviderStateMixin, WidgetsBindingObserver {
  late AnimationController _scanController;
  late Animation<double> _scanAnimation;

  CameraController? _cameraController;
  List<CameraDescription> _cameras = [];
  bool _isCameraReady = false;
  bool _isCameraError = false;
  String? _cameraErrorMessage;
  bool _isProcessing = false;
  bool _isFlashOn = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);

    // Laser scanline animation oscillating vertically
    _scanController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 2),
    )..repeat(reverse: true);

    _scanAnimation = Tween<double>(begin: 0.15, end: 0.85).animate(
      CurvedAnimation(parent: _scanController, curve: Curves.easeInOut),
    );

    _initCamera();

    if (widget.openGalleryOnStart) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _pickFromGallery();
      });
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    final CameraController? cameraController = _cameraController;
    if (cameraController == null || !cameraController.value.isInitialized) {
      return;
    }

    if (state == AppLifecycleState.inactive) {
      cameraController.dispose();
    } else if (state == AppLifecycleState.resumed) {
      _initCamera();
    }
  }

  Future<void> _initCamera() async {
    try {
      _cameras = await availableCameras();
      if (_cameras.isNotEmpty) {
        // Prefer back camera for document scanning
        final backCamera = _cameras.firstWhere(
          (c) => c.lensDirection == CameraLensDirection.back,
          orElse: () => _cameras.first,
        );

        final controller = CameraController(
          backCamera,
          ResolutionPreset.high,
          enableAudio: false,
        );

        _cameraController = controller;
        await controller.initialize();

        if (mounted) {
          setState(() {
            _isCameraReady = true;
            _isCameraError = false;
          });
        }
      } else {
        if (mounted) {
          setState(() {
            _isCameraError = true;
            _cameraErrorMessage = 'No camera sensor detected on this device.';
          });
        }
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _isCameraError = true;
          _cameraErrorMessage = 'Camera permission or initialization note: $e';
        });
      }
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _cameraController?.dispose();
    _scanController.dispose();
    super.dispose();
  }

  Future<void> _toggleFlash() async {
    if (_cameraController == null || !_cameraController!.value.isInitialized) {
      setState(() => _isFlashOn = !_isFlashOn);
      return;
    }

    try {
      final nextFlash = !_isFlashOn;
      await _cameraController!.setFlashMode(
        nextFlash ? FlashMode.torch : FlashMode.off,
      );
      if (mounted) {
        setState(() => _isFlashOn = nextFlash);
      }
    } catch (_) {
      if (mounted) {
        setState(() => _isFlashOn = !_isFlashOn);
      }
    }
  }

  Future<void> _captureFromCamera() async {
    if (_isProcessing) return;

    if (_cameraController != null && _cameraController!.value.isInitialized) {
      try {
        setState(() => _isProcessing = true);
        final XFile photo = await _cameraController!.takePicture();
        await _processImageFile(File(photo.path));
      } catch (e) {
        if (mounted) {
          setState(() => _isProcessing = false);
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              backgroundColor: AppColors.e500,
              content: Text('Capture failed: $e. Opening system camera...'),
            ),
          );
        }
        _pickFromSystemCamera();
      }
    } else {
      _pickFromSystemCamera();
    }
  }

  Future<void> _pickFromSystemCamera() async {
    try {
      final picker = ImagePicker();
      final photo = await picker.pickImage(
        source: ImageSource.camera,
        imageQuality: 92,
      );

      if (photo != null) {
        await _processImageFile(File(photo.path));
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            backgroundColor: AppColors.e500,
            content: Text('Unable to open system camera: $e'),
          ),
        );
      }
    }
  }

  Future<void> _pickFromGallery() async {
    try {
      final picker = ImagePicker();
      final image = await picker.pickImage(
        source: ImageSource.gallery,
        imageQuality: 92,
      );

      if (image != null) {
        await _processImageFile(File(image.path));
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            backgroundColor: AppColors.e500,
            content: Text('Unable to access media gallery: $e'),
          ),
        );
      }
    }
  }

  Future<void> _processImageFile(File imageFile) async {
    if (!mounted) return;
    setState(() => _isProcessing = true);

    final existingId = widget.patientId ?? await ApiClient.instance.getUserId();
    if (existingId == null || existingId.isEmpty || existingId.startsWith('local_')) {
      await ApiClient.instance.ensureCloudSession();
    }
    final targetPatientId = widget.patientId ?? await ApiClient.instance.getUserId() ?? '';

    try {
      // 1. Upload scan to FastAPI backend (Hybrid Vision AI + Strict OCR Gate)
      final response = await ApiClient.instance.uploadReportImage(
        filePath: imageFile.path,
        patientId: targetPatientId,
      );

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

        if (!mounted) return;
        setState(() => _isProcessing = false);

        if (biomarkers.isEmpty) {
          _showScanRejectedDialog(
            title: 'No Lab Values Detected',
            message:
                'No readable diagnostic biomarker values were found in this photo. Please retake a clear photo of a medical lab report.',
            isWarning: false,
          );
          return;
        }

        Navigator.pushReplacement(
          context,
          MaterialPageRoute(
            builder: (_) => OcrVerifyScreen(
              patientId: targetPatientId,
              reportId: data['report_id']?.toString() ?? 'rep_${DateTime.now().millisecondsSinceEpoch}',
              candidateBiomarkers: biomarkers,
              overallConfidence: ((data['overall_confidence'] ?? 0.92) as num).toDouble(),
              labName: data['lab_name']?.toString() ?? 'Diagnostic Laboratory',
              reportType: data['report_type']?.toString() ?? 'Blood Test',
              imagePath: imageFile.path,
            ),
          ),
        );
        return;
      }
    } catch (e) {
      if (!mounted) return;
      setState(() => _isProcessing = false);
      _handleScanException(e);
    }
  }

  void _handleScanException(Object error) {
    String title = 'Unable to Scan Report';
    String message = 'Please check your internet connection and retake a clear photo of your lab report.';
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
              'This photo does not appear to be a medical lab report. Please capture an actual laboratory test report.';
        } else if (errCode == 'QualityGateFailed') {
          title = 'Photo Too Blurry';
          message = serverMsg ??
              'Report photo is blurry or low contrast. Hold steady in good lighting and retake.';
          isWarning = true;
        } else if (serverMsg != null && serverMsg.isNotEmpty) {
          message = serverMsg;
        }
      } else if (detail is String && detail.isNotEmpty) {
        if (status == 422) title = 'Not a Valid Lab Report';
        message = detail;
      } else if (error.type == DioExceptionType.connectionTimeout ||
          error.type == DioExceptionType.receiveTimeout) {
        title = 'Scanner Waking Up';
        message = 'The AI report scanner took too long to respond. Please wait a few seconds and retry.';
        isWarning = true;
      } else if (error.type == DioExceptionType.connectionError) {
        title = 'No Internet Connection';
        message = 'An active internet connection is required to scan and validate lab reports.';
        isWarning = true;
      }
    }

    _showScanRejectedDialog(title: title, message: message, isWarning: isWarning);
  }

  void _showScanRejectedDialog({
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
            child: Text('Retake Photo', style: GoogleFonts.dmSans(fontWeight: FontWeight.w600)),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      body: SafeArea(
        child: Column(
          children: [
            // Top Bar
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 10.0),
              child: Row(
                children: [
                  GestureDetector(
                    onTap: () => Navigator.pop(context),
                    child: Text(
                      'Cancel',
                      style: GoogleFonts.dmSans(
                        fontSize: 13,
                        fontWeight: FontWeight.w500,
                        color: Colors.white.withValues(alpha: 0.75),
                      ),
                    ),
                  ),
                  Expanded(
                    child: Text(
                      'Scan Report',
                      textAlign: TextAlign.center,
                      style: GoogleFonts.dmSans(
                        fontSize: 15,
                        fontWeight: FontWeight.w600,
                        color: Colors.white,
                      ),
                    ),
                  ),
                  IconButton(
                    icon: Icon(
                      _isFlashOn ? Icons.flash_on_rounded : Icons.flash_off_rounded,
                      color: Colors.white.withValues(alpha: 0.85),
                      size: 20,
                    ),
                    onPressed: _toggleFlash,
                  ),
                ],
              ),
            ),

            // Camera Viewport with Framing Guides & Animated Laser
            Expanded(
              child: Center(
                child: AspectRatio(
                  aspectRatio: 3 / 4,
                  child: Stack(
                    alignment: Alignment.center,
                    children: [
                      // Viewfinder Content
                      Container(
                        margin: const EdgeInsets.all(24),
                        decoration: BoxDecoration(
                          color: const Color(0xFF1E2A2E),
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: Colors.white.withValues(alpha: 0.1)),
                        ),
                        child: ClipRRect(
                          borderRadius: BorderRadius.circular(12),
                          child: _buildViewportContent(),
                        ),
                      ),

                      // 4 Teal Corner Guides (.cam-corner)
                      Positioned(
                        top: 24,
                        left: 24,
                        child: _buildCorner(isTop: true, isLeft: true),
                      ),
                      Positioned(
                        top: 24,
                        right: 24,
                        child: _buildCorner(isTop: true, isLeft: false),
                      ),
                      Positioned(
                        bottom: 24,
                        left: 24,
                        child: _buildCorner(isTop: false, isLeft: true),
                      ),
                      Positioned(
                        bottom: 24,
                        right: 24,
                        child: _buildCorner(isTop: false, isLeft: false),
                      ),

                      // Animated Laser Scanline (.cam-scan)
                      AnimatedBuilder(
                        animation: _scanAnimation,
                        builder: (context, child) {
                          return Positioned(
                            top: MediaQuery.of(context).size.width * _scanAnimation.value,
                            left: 36,
                            right: 36,
                            child: Container(
                              height: 2.5,
                              decoration: BoxDecoration(
                                gradient: const LinearGradient(
                                  colors: [
                                    Colors.transparent,
                                    AppColors.t400,
                                    Colors.white,
                                    AppColors.t400,
                                    Colors.transparent,
                                  ],
                                ),
                                boxShadow: [
                                  BoxShadow(
                                    color: AppColors.t400.withValues(alpha: 0.8),
                                    blurRadius: 6,
                                    spreadRadius: 1,
                                  ),
                                ],
                              ),
                            ),
                          );
                        },
                      ),

                      // Guidance Instruction Overlay
                      Positioned(
                        bottom: 36,
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                          decoration: BoxDecoration(
                            color: Colors.black.withValues(alpha: 0.65),
                            borderRadius: BorderRadius.circular(16),
                          ),
                          child: Text(
                            'Position report within the frame',
                            style: GoogleFonts.dmSans(
                              fontSize: 12,
                              color: Colors.white.withValues(alpha: 0.85),
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),

            // Bottom Shutter & Media Controls
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 32.0, vertical: 24.0),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  // Gallery Picker Button
                  GestureDetector(
                    onTap: _pickFromGallery,
                    child: Container(
                      width: 48,
                      height: 48,
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.15),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: Colors.white.withValues(alpha: 0.2)),
                      ),
                      child: const Icon(
                        Icons.photo_library_outlined,
                        color: Colors.white,
                        size: 22,
                      ),
                    ),
                  ),

                  // Center Shutter Button
                  GestureDetector(
                    onTap: _isProcessing ? null : _captureFromCamera,
                    child: Container(
                      width: 72,
                      height: 72,
                      padding: const EdgeInsets.all(4),
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: Colors.white.withValues(alpha: 0.50),
                          width: 4,
                        ),
                      ),
                      child: Container(
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: _isProcessing ? AppColors.t500 : Colors.white,
                        ),
                        child: _isProcessing
                            ? const Center(
                                child: SizedBox(
                                  width: 24,
                                  height: 24,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2.5,
                                    valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                                  ),
                                ),
                              )
                            : const Center(
                                child: Icon(
                                  Icons.camera_alt_rounded,
                                  color: AppColors.t700,
                                  size: 28,
                                ),
                              ),
                      ),
                    ),
                  ),

                  // System Camera / Shutter Option Button
                  GestureDetector(
                    onTap: _pickFromSystemCamera,
                    child: Container(
                      width: 48,
                      height: 48,
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.15),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: Colors.white.withValues(alpha: 0.2)),
                      ),
                      child: const Icon(
                        Icons.flip_camera_ios_outlined,
                        color: Colors.white,
                        size: 22,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildViewportContent() {
    if (_isCameraReady && _cameraController != null && _cameraController!.value.isInitialized) {
      return SizedBox.expand(
        child: FittedBox(
          fit: BoxFit.cover,
          child: SizedBox(
            width: _cameraController!.value.previewSize?.height ?? 1,
            height: _cameraController!.value.previewSize?.width ?? 1,
            child: CameraPreview(_cameraController!),
          ),
        ),
      );
    }

    if (_isCameraError) {
      return Container(
        color: const Color(0xFF161F22),
        padding: const EdgeInsets.all(20),
        child: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.camera_alt_outlined, color: AppColors.t400, size: 40),
              const SizedBox(height: 12),
              Text(
                'Camera Viewfinder',
                style: GoogleFonts.dmSans(
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                  color: Colors.white,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                _cameraErrorMessage ??
                    'Tap shutter or choose an option below to capture your report.',
                textAlign: TextAlign.center,
                style: GoogleFonts.dmSans(
                  fontSize: 12,
                  color: Colors.white70,
                ),
              ),
              const SizedBox(height: 14),
              ElevatedButton.icon(
                onPressed: _pickFromSystemCamera,
                icon: const Icon(Icons.camera_rounded, size: 16),
                label: const Text('Open System Camera'),
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppColors.t600,
                  foregroundColor: Colors.white,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                ),
              ),
            ],
          ),
        ),
      );
    }

    return const Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          CircularProgressIndicator(
            valueColor: AlwaysStoppedAnimation<Color>(AppColors.t400),
          ),
          SizedBox(height: 12),
          Text(
            'Starting camera sensor...',
            style: TextStyle(color: Colors.white70, fontSize: 13),
          ),
        ],
      ),
    );
  }

  Widget _buildCorner({required bool isTop, required bool isLeft}) {
    return CustomPaint(
      size: const Size(26, 26),
      painter: _CornerPainter(isTop: isTop, isLeft: isLeft),
    );
  }
}

class _CornerPainter extends CustomPainter {
  final bool isTop;
  final bool isLeft;

  const _CornerPainter({required this.isTop, required this.isLeft});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = AppColors.t400
      ..strokeWidth = 3.5
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    final path = Path();
    const radius = 6.0;

    if (isTop && isLeft) {
      path.moveTo(0, size.height);
      path.lineTo(0, radius);
      path.arcToPoint(const Offset(radius, 0), radius: const Radius.circular(radius));
      path.lineTo(size.width, 0);
    } else if (isTop && !isLeft) {
      path.moveTo(0, 0);
      path.lineTo(size.width - radius, 0);
      path.arcToPoint(Offset(size.width, radius), radius: const Radius.circular(radius));
      path.lineTo(size.width, size.height);
    } else if (!isTop && isLeft) {
      path.moveTo(0, 0);
      path.lineTo(0, size.height - radius);
      path.arcToPoint(Offset(radius, size.height), radius: const Radius.circular(radius));
      path.lineTo(size.width, size.height);
    } else {
      path.moveTo(0, size.height);
      path.lineTo(size.width - radius, size.height);
      path.arcToPoint(Offset(size.width, size.height - radius), radius: const Radius.circular(radius));
      path.lineTo(size.width, 0);
    }

    canvas.drawPath(path, paint);
  }

  @override
  bool shouldRepaint(covariant _CornerPainter oldDelegate) =>
      oldDelegate.isTop != isTop || oldDelegate.isLeft != isLeft;
}
