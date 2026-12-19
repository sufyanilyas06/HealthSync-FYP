import 'dart:async';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../widgets/custom_card.dart';
import '../../widgets/status_badge.dart';
import '../../widgets/action_button.dart';

/// HealthSync WhatsApp-Style Doctor QR Scanner & Linked Doctors Management Screen
/// Replaces static patient-generated QR with a practical clinic workflow:
/// 1. Patient scans the Doctor Desktop Portal's rotating QR code (or types the 6-digit code).
/// 2. Patient previews verified PMDC Doctor identity and confirms 24-hour consent.
/// 3. Patient views all currently Linked Doctors with live countdown timers and can
///    revoke/disconnect any doctor immediately (just like WhatsApp Linked Devices).
class QrShareScreen extends StatefulWidget {
  final String? patientId;
  final bool openScannerFirst;

  const QrShareScreen({
    super.key,
    this.patientId,
    this.openScannerFirst = true,
  });

  @override
  State<QrShareScreen> createState() => _QrShareScreenState();
}

class _QrShareScreenState extends State<QrShareScreen> {
  late int _activeTab; // 0 = Scan Doctor QR, 1 = Linked Doctors (24h Active)

  final MobileScannerController _scannerController = MobileScannerController(
    detectionSpeed: DetectionSpeed.normal,
    facing: CameraFacing.back,
  );
  final TextEditingController _codeController = TextEditingController();

  bool _isProcessingScan = false;
  bool _isFlashOn = false;
  bool _isLoadingLinks = false;
  String? _errorMessage;

  List<Map<String, dynamic>> _activeLinks = [];
  Timer? _countdownTimer;

  @override
  void initState() {
    super.initState();
    _activeTab = widget.openScannerFirst ? 0 : 1;
    _fetchActiveLinks();
    _startCountdownTicker();
  }

  @override
  void dispose() {
    _countdownTimer?.cancel();
    _scannerController.dispose();
    _codeController.dispose();
    super.dispose();
  }

  void _startCountdownTicker() {
    _countdownTimer?.cancel();
    _countdownTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted || _activeLinks.isEmpty) return;
      setState(() {
        for (final link in _activeLinks) {
          final current = (link['remaining_seconds'] as int?) ?? 0;
          if (current > 0) {
            link['remaining_seconds'] = current - 1;
          }
        }
        _activeLinks.removeWhere((l) => ((l['remaining_seconds'] as int?) ?? 0) <= 0);
      });
    });
  }

  Future<void> _fetchActiveLinks() async {
    setState(() => _isLoadingLinks = true);
    try {
      await ApiClient.instance.ensureCloudSession();
      final response = await ApiClient.instance.get('/api/linking/patient/active');
      if (response.statusCode == 200 && response.data != null) {
        final rawLinks = (response.data['links'] as List<dynamic>? ?? [])
            .map((e) => Map<String, dynamic>.from(e))
            .toList();
        if (mounted) {
          setState(() {
            _activeLinks = rawLinks;
          });
        }
      }
    } catch (_) {
      // Offline or unreachable
    } finally {
      if (mounted) {
        setState(() => _isLoadingLinks = false);
      }
    }
  }

  Future<void> _previewAndConfirm({String? qrPayload, String? pairingCode}) async {
    if (_isProcessingScan) return;
    setState(() {
      _isProcessingScan = true;
      _errorMessage = null;
    });

    try {
      // Self-heal offline local session if user registered while server was waking up
      await ApiClient.instance.ensureCloudSession();

      final payload = <String, dynamic>{};
      if (qrPayload != null && qrPayload.isNotEmpty) payload['qr_payload'] = qrPayload;
      if (pairingCode != null && pairingCode.isNotEmpty) payload['pairing_code'] = pairingCode;

      final prevRes = await ApiClient.instance.post('/api/linking/preview', data: payload);
      if (prevRes.statusCode == 200 && prevRes.data != null && mounted) {
        final docInfo = Map<String, dynamic>.from(prevRes.data);
        final confirmed = await _showConsentConfirmationSheet(docInfo);
        if (confirmed == true) {
          await _confirmConsent(docInfo);
        }
      }
    } on DioException catch (e) {
      String msg = 'Unable to connect to HealthSync server. Please check internet and try again.';
      final statusCode = e.response?.statusCode;
      final serverDetail = (e.response?.data is Map) ? e.response?.data['detail']?.toString() : null;

      if (serverDetail != null && serverDetail.isNotEmpty) {
        msg = serverDetail;
      } else if (statusCode == 401) {
        msg = 'Session expired. Please Log Out from Profile and sign in once to refresh your cloud session.';
      } else if (statusCode == 410) {
        msg = 'This Doctor QR code has expired (5-minute limit). Ask your doctor to tap Rotate QR.';
      } else if (statusCode == 404) {
        msg = 'Invalid QR code or 6-digit pairing code. Ask your doctor to refresh their QR code.';
      } else if (e.type == DioExceptionType.connectionTimeout ||
          e.type == DioExceptionType.receiveTimeout ||
          e.type == DioExceptionType.connectionError) {
        msg = 'Cloud server is waking up or unreachable (${ApiClient.instance.currentBaseUrl}). Wait 10s and retry.';
      }

      if (mounted) {
        setState(() => _errorMessage = msg);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(backgroundColor: AppColors.e500, content: Text(msg)),
        );
      }
    } catch (e) {
      final msg = 'Error linking doctor: $e';
      if (mounted) {
        setState(() => _errorMessage = msg);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(backgroundColor: AppColors.e500, content: Text(msg)),
        );
      }
    } finally {
      if (mounted) {
        setState(() => _isProcessingScan = false);
      }
    }
  }

  Future<bool?> _showConsentConfirmationSheet(Map<String, dynamic> doc) {
    return showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
      ),
      builder: (ctx) {
        return Padding(
          padding: const EdgeInsets.fromLTRB(22, 22, 22, 28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    width: 46,
                    height: 46,
                    decoration: BoxDecoration(
                      color: AppColors.t100,
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: const Icon(Icons.verified_user_rounded, color: AppColors.t700, size: 24),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Confirm Doctor Access',
                          style: GoogleFonts.dmSans(
                            fontSize: 16.5,
                            fontWeight: FontWeight.w700,
                            color: AppColors.n900,
                          ),
                        ),
                        Text(
                          'Verified PMDC Physician',
                          style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.s700, fontWeight: FontWeight.w600),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: AppColors.t50,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: AppColors.t200),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      doc['doctor_name']?.toString() ?? 'Physician',
                      style: GoogleFonts.dmSans(fontSize: 16, fontWeight: FontWeight.w700, color: AppColors.t900),
                    ),
                    const SizedBox(height: 3),
                    Text(
                      '${doc['specialization'] ?? 'Specialist'} · ${doc['clinic_name'] ?? 'HealthSync Clinic'}',
                      style: GoogleFonts.dmSans(fontSize: 12.5, color: AppColors.n700),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'License: ${doc['pmdc_number'] ?? 'Verified'}',
                      style: GoogleFonts.dmMono(fontSize: 11.5, color: AppColors.t700, fontWeight: FontWeight.w600),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),

              Text(
                'What will be synced for 24 hours:',
                style: GoogleFonts.dmSans(fontSize: 12.5, fontWeight: FontWeight.w600, color: AppColors.n800),
              ),
              const SizedBox(height: 6),
              _buildConsentBullet('Your verified lab reports & biomarker trends'),
              _buildConsentBullet('Reported medical conditions, medications & allergies'),
              _buildConsentBullet('Access expires automatically after 24 hours'),
              _buildConsentBullet('You can revoke/disconnect anytime from Linked Doctors'),
              const SizedBox(height: 18),

              Row(
                children: [
                  Expanded(
                    child: ActionButton(
                      label: 'Cancel',
                      variant: ActionButtonVariant.secondary,
                      onPressed: () => Navigator.pop(ctx, false),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: ActionButton(
                      label: 'Allow 24h Access',
                      onPressed: () => Navigator.pop(ctx, true),
                    ),
                  ),
                ],
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _buildConsentBullet(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 4.0),
      child: Row(
        children: [
          const Icon(Icons.check_circle_outline_rounded, size: 15, color: AppColors.s700),
          const SizedBox(width: 7),
          Expanded(
            child: Text(
              text,
              style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.n700),
            ),
          ),
        ],
      ),
    );
  }

  Future<void> _confirmConsent(Map<String, dynamic> docInfo) async {
    try {
      final res = await ApiClient.instance.post(
        '/api/linking/patient/confirm',
        data: {
          'qr_token': docInfo['qr_token'],
          'pairing_code': docInfo['pairing_code'],
          'duration_hours': 24,
        },
      );
      if (res.statusCode == 201 && mounted) {
        _codeController.clear();
        await _fetchActiveLinks();
        if (!mounted) return;
        setState(() => _activeTab = 1);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            backgroundColor: AppColors.s500,
            content: Text(
              'Synced with ${docInfo['doctor_name']} for 24 hours!',
              style: GoogleFonts.dmSans(color: Colors.white, fontWeight: FontWeight.w600),
            ),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            backgroundColor: AppColors.e500,
            content: Text('Could not complete doctor link: $e'),
          ),
        );
      }
    }
  }

  Future<void> _revokeDoctorLink(Map<String, dynamic> link) async {
    final docName = link['doctor_name']?.toString() ?? 'this doctor';
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        title: Text(
          'Disconnect Doctor?',
          style: GoogleFonts.dmSans(fontWeight: FontWeight.w700, color: AppColors.n900),
        ),
        content: Text(
          '$docName will immediately lose access to your lab reports and clinical summary on their portal.',
          style: GoogleFonts.dmSans(fontSize: 13, color: AppColors.n700, height: 1.5),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: Text('Cancel', style: GoogleFonts.dmSans(color: AppColors.n600)),
          ),
          TextButton(
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(
              'Disconnect Now',
              style: GoogleFonts.dmSans(fontWeight: FontWeight.w700, color: AppColors.e500),
            ),
          ),
        ],
      ),
    );

    if (confirmed != true) return;

    try {
      final linkId = link['link_id']?.toString() ?? '';
      await ApiClient.instance.delete('/api/linking/patient/$linkId');
      if (mounted) {
        setState(() {
          _activeLinks.removeWhere((l) => l['link_id'] == linkId);
        });
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            backgroundColor: AppColors.t700,
            content: Text('Access revoked for $docName.'),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            backgroundColor: AppColors.e500,
            content: Text('Error revoking access: $e'),
          ),
        );
      }
    }
  }

  String _formatRemaining(int seconds) {
    if (seconds <= 0) return 'Expired';
    final hrs = seconds ~/ 3600;
    final mins = (seconds % 3600) ~/ 60;
    final secs = seconds % 60;
    if (hrs > 0) return '${hrs}h ${mins.toString().padLeft(2, '0')}m left';
    return '${mins.toString().padLeft(2, '0')}:${secs.toString().padLeft(2, '0')} left';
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
          'Link Doctor · 24h Access',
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
            onPressed: _fetchActiveLinks,
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            // Segmented Switch: Scan Doctor QR | Linked Doctors
            Container(
              color: AppColors.white,
              padding: const EdgeInsets.fromLTRB(14, 6, 14, 12),
              child: Container(
                padding: const EdgeInsets.all(4),
                decoration: BoxDecoration(
                  color: AppColors.n100,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Row(
                  children: [
                    Expanded(
                      child: GestureDetector(
                        onTap: () => setState(() => _activeTab = 0),
                        child: Container(
                          padding: const EdgeInsets.symmetric(vertical: 9),
                          decoration: BoxDecoration(
                            color: _activeTab == 0 ? AppColors.t600 : Colors.transparent,
                            borderRadius: BorderRadius.circular(9),
                          ),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              Icon(
                                Icons.qr_code_scanner_rounded,
                                size: 16,
                                color: _activeTab == 0 ? Colors.white : AppColors.n600,
                              ),
                              const SizedBox(width: 6),
                              Text(
                                'Scan Doctor QR',
                                style: GoogleFonts.dmSans(
                                  fontSize: 12.5,
                                  fontWeight: FontWeight.w600,
                                  color: _activeTab == 0 ? Colors.white : AppColors.n700,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                    Expanded(
                      child: GestureDetector(
                        onTap: () {
                          setState(() => _activeTab = 1);
                          _fetchActiveLinks();
                        },
                        child: Container(
                          padding: const EdgeInsets.symmetric(vertical: 9),
                          decoration: BoxDecoration(
                            color: _activeTab == 1 ? AppColors.t600 : Colors.transparent,
                            borderRadius: BorderRadius.circular(9),
                          ),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              Icon(
                                Icons.devices_other_rounded,
                                size: 16,
                                color: _activeTab == 1 ? Colors.white : AppColors.n600,
                              ),
                              const SizedBox(width: 6),
                              Text(
                                'Linked Doctors (${_activeLinks.length})',
                                style: GoogleFonts.dmSans(
                                  fontSize: 12.5,
                                  fontWeight: FontWeight.w600,
                                  color: _activeTab == 1 ? Colors.white : AppColors.n700,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),

            Expanded(
              child: _activeTab == 0 ? _buildScannerTab() : _buildLinkedDoctorsTab(),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildScannerTab() {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          CustomCard(
            variant: CustomCardVariant.info,
            padding: const EdgeInsets.all(12),
            child: Row(
              children: [
                const Icon(Icons.info_outline_rounded, color: AppColors.t700, size: 18),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Point your camera at the QR code on your Doctor\'s desktop screen to sync your health record for 24 hours.',
                    style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.t800, height: 1.4),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),

          // Live Camera QR Scanner Frame
          Container(
            height: 270,
            clipBehavior: Clip.antiAlias,
            decoration: BoxDecoration(
              color: AppColors.t900,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: AppColors.t400, width: 2),
            ),
            child: Stack(
              children: [
                MobileScanner(
                  controller: _scannerController,
                  onDetect: (capture) {
                    if (_isProcessingScan) return;
                    for (final barcode in capture.barcodes) {
                      final rawVal = barcode.rawValue;
                      if (rawVal != null && rawVal.isNotEmpty) {
                        _previewAndConfirm(qrPayload: rawVal);
                        break;
                      }
                    }
                  },
                ),
                // Center alignment target box
                Center(
                  child: Container(
                    width: 180,
                    height: 180,
                    decoration: BoxDecoration(
                      border: Border.all(color: Colors.white.withValues(alpha: 0.85), width: 2),
                      borderRadius: BorderRadius.circular(14),
                    ),
                  ),
                ),
                // Flash toggle button
                Positioned(
                  top: 10,
                  right: 10,
                  child: GestureDetector(
                    onTap: () async {
                      await _scannerController.toggleTorch();
                      setState(() => _isFlashOn = !_isFlashOn);
                    },
                    child: Container(
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: Colors.black.withValues(alpha: 0.55),
                        shape: BoxShape.circle,
                      ),
                      child: Icon(
                        _isFlashOn ? Icons.flash_on_rounded : Icons.flash_off_rounded,
                        color: Colors.white,
                        size: 20,
                      ),
                    ),
                  ),
                ),
                if (_isProcessingScan)
                  Container(
                    color: Colors.black.withValues(alpha: 0.5),
                    child: const Center(
                      child: CircularProgressIndicator(color: Colors.white),
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(height: 14),

          // 6-Digit Pairing Code Fallback Card
          CustomCard(
            title: 'Or Enter 6-Digit Clinic Code',
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  'Ask your doctor for the 6-digit code displayed below their QR code:',
                  style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.n600),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _codeController,
                  keyboardType: TextInputType.number,
                  inputFormatters: [
                    LengthLimitingTextInputFormatter(6),
                    FilteringTextInputFormatter.digitsOnly,
                  ],
                  style: GoogleFonts.dmMono(
                    fontSize: 22,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 8,
                    color: AppColors.t900,
                  ),
                  textAlign: TextAlign.center,
                  decoration: InputDecoration(
                    hintText: '000000',
                    hintStyle: GoogleFonts.dmMono(color: AppColors.n300, letterSpacing: 8),
                    filled: true,
                    fillColor: AppColors.n50,
                    contentPadding: const EdgeInsets.symmetric(vertical: 14, horizontal: 12),
                    enabledBorder: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(10),
                      borderSide: const BorderSide(color: AppColors.t300, width: 1.5),
                    ),
                    focusedBorder: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(10),
                      borderSide: const BorderSide(color: AppColors.t600, width: 2.0),
                    ),
                  ),
                ),
                const SizedBox(height: 10),
                ActionButton(
                  label: _isProcessingScan ? 'Connecting...' : 'Connect with 6-Digit Code →',
                  isLoading: _isProcessingScan,
                  onPressed: () {
                    final code = _codeController.text.trim();
                    if (code.length != 6) {
                      setState(() => _errorMessage = 'Please enter all 6 digits.');
                      return;
                    }
                    _previewAndConfirm(pairingCode: code);
                  },
                ),
                if (_errorMessage != null) ...[
                  const SizedBox(height: 8),
                  Text(
                    _errorMessage!,
                    style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.e500),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildLinkedDoctorsTab() {
    if (_isLoadingLinks) {
      return const Center(child: CircularProgressIndicator(color: AppColors.t600));
    }

    if (_activeLinks.isEmpty) {
      return Padding(
        padding: const EdgeInsets.all(20),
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
                  child: const Icon(Icons.shield_outlined, color: AppColors.t600, size: 30),
                ),
                const SizedBox(height: 14),
                Text(
                  'No Active Linked Doctors',
                  style: GoogleFonts.dmSans(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    color: AppColors.n900,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  'Your health record is completely private right now. Scan your doctor\'s QR code during a visit to grant temporary 24-hour access.',
                  textAlign: TextAlign.center,
                  style: GoogleFonts.dmSans(fontSize: 12.5, color: AppColors.n600, height: 1.5),
                ),
                const SizedBox(height: 18),
                ActionButton(
                  label: 'Scan Doctor QR Code →',
                  onPressed: () => setState(() => _activeTab = 0),
                ),
              ],
            ),
          ),
        ),
      );
    }

    return RefreshIndicator(
      color: AppColors.t600,
      onRefresh: _fetchActiveLinks,
      child: ListView(
        padding: const EdgeInsets.all(14),
        children: [
          CustomCard(
            variant: CustomCardVariant.info,
            padding: const EdgeInsets.all(12),
            child: Text(
              'Just like WhatsApp Linked Devices: these physicians currently have access to your record. Tap Disconnect anytime to revoke immediately, or let it auto-expire after 24 hours.',
              style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.t800, height: 1.45),
            ),
          ),
          const SizedBox(height: 10),
          ..._activeLinks.map((link) {
            final remaining = (link['remaining_seconds'] as int?) ?? 0;
            return Padding(
              padding: const EdgeInsets.only(bottom: 10.0),
              child: CustomCard(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 42,
                          height: 42,
                          decoration: BoxDecoration(
                            color: AppColors.t100,
                            borderRadius: BorderRadius.circular(11),
                          ),
                          child: const Icon(Icons.medical_services_outlined, color: AppColors.t700, size: 20),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                link['doctor_name']?.toString() ?? 'Physician',
                                style: GoogleFonts.dmSans(
                                  fontSize: 15,
                                  fontWeight: FontWeight.w700,
                                  color: AppColors.n900,
                                ),
                              ),
                              Text(
                                '${link['specialization'] ?? 'Specialist'} · ${link['clinic_name'] ?? 'Clinic'}',
                                style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.n600),
                              ),
                            ],
                          ),
                        ),
                        StatusBadge(
                          label: _formatRemaining(remaining),
                          variant: StatusBadgeVariant.teal,
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Text(
                          'PMDC: ${link['pmdc_number'] ?? 'Verified'}',
                          style: GoogleFonts.dmMono(fontSize: 11, color: AppColors.n500),
                        ),
                        const Spacer(),
                        OutlinedButton.icon(
                          onPressed: () => _revokeDoctorLink(link),
                          icon: const Icon(Icons.link_off_rounded, size: 15, color: AppColors.e500),
                          label: Text(
                            'Disconnect / Revoke',
                            style: GoogleFonts.dmSans(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                              color: AppColors.e500,
                            ),
                          ),
                          style: OutlinedButton.styleFrom(
                            side: const BorderSide(color: AppColors.e500),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                            minimumSize: const Size(0, 34),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            );
          }),
          const SizedBox(height: 8),
          ActionButton(
            label: '+ Scan Another Doctor QR',
            variant: ActionButtonVariant.secondary,
            onPressed: () => setState(() => _activeTab = 0),
          ),
        ],
      ),
    );
  }
}
