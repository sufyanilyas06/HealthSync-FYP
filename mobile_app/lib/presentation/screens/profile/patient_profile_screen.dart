import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/services/api_client.dart';
import '../../../core/services/biometric_service.dart';
import '../../../core/database/sqlite_manager.dart';
import '../../widgets/custom_card.dart';
import '../../widgets/status_badge.dart';
import '../../widgets/action_button.dart';
import '../sharing/qr_share_screen.dart';
import '../timeline/health_timeline_screen.dart';
import '../trends/health_trends_screen.dart';
import '../auth/login_screen.dart';
import '../auth/pin_setup_screen.dart';

/// HealthSync Patient Profile Screen
/// Dynamic, database-driven implementation of s-profile.
/// Displays real patient demographics, editable medical history (Conditions, Medications, Allergies),
/// 4-digit PIN management, data privacy cache purge, and full session logout.
class PatientProfileScreen extends StatefulWidget {
  const PatientProfileScreen({super.key});

  @override
  State<PatientProfileScreen> createState() => _PatientProfileScreenState();
}

class _PatientProfileScreenState extends State<PatientProfileScreen> {
  String _selectedLanguage = 'English';
  bool _notificationsEnabled = true;
  bool _biometricSupported = false;
  bool _biometricEnabled = false;

  String _userId = '';
  String _fullName = 'Patient';
  String _phoneNumber = '';
  String _gender = 'Male';
  String _dob = '1998-06-15';
  String _bloodGroup = 'O+';
  String _conditions = 'None reported';
  String _medications = 'None reported';
  String _allergies = 'No known allergies';

  @override
  void initState() {
    super.initState();
    _loadProfile();
  }

  Future<void> _loadProfile() async {
    final uid = await ApiClient.instance.getUserId() ?? '';
    final name = await ApiClient.instance.getUserName();
    final phone = await ApiClient.instance.getUserPhone();
    final map = await ApiClient.instance.getProfileMap();
    final bioAvail = await BiometricService.instance.isBiometricAvailable();
    final bioEnabled = await ApiClient.instance.isBiometricEnabled();

    if (mounted) {
      setState(() {
        _userId = uid;
        _biometricSupported = bioAvail;
        _biometricEnabled = bioAvail && bioEnabled;
        if (name != null && name.isNotEmpty) _fullName = name;
        if (phone != null && phone.isNotEmpty) _phoneNumber = phone;
        if (map != null) {
          _fullName = map['full_name']?.toString() ?? _fullName;
          _phoneNumber = map['contact_number']?.toString() ?? _phoneNumber;
          _gender = map['gender']?.toString() ?? _gender;
          _dob = map['date_of_birth']?.toString() ?? _dob;
          _bloodGroup = map['blood_group']?.toString() ?? _bloodGroup;
          _conditions = map['chronic_conditions']?.toString() ?? _conditions;
          _medications = map['current_medications']?.toString() ?? _medications;
          _allergies = map['allergies']?.toString() ?? _allergies;
        }
      });
    }

    if (uid.isNotEmpty && !uid.startsWith('local_')) {
      try {
        final res = await ApiClient.instance.get('/api/patients/$uid/dashboard');
        if (res.statusCode == 200 && res.data != null && res.data['patient'] is Map) {
          final p = Map<String, dynamic>.from(res.data['patient']);
          await ApiClient.instance.saveProfileMap(p);
          if (mounted) {
            setState(() {
              _fullName = p['full_name']?.toString() ?? _fullName;
              _phoneNumber = p['contact_number']?.toString() ?? _phoneNumber;
              _gender = p['gender']?.toString() ?? _gender;
              _dob = p['date_of_birth']?.toString() ?? _dob;
              _bloodGroup = p['blood_group']?.toString() ?? _bloodGroup;
              _conditions = p['chronic_conditions']?.toString() ?? _conditions;
              _medications = p['current_medications']?.toString() ?? _medications;
              _allergies = p['allergies']?.toString() ?? _allergies;
            });
          }
        }
      } catch (_) {}
    }
  }

  String get _initials {
    final parts = _fullName.trim().split(RegExp(r'\s+'));
    if (parts.length >= 2 && parts[0].isNotEmpty && parts[1].isNotEmpty) {
      return '${parts[0][0]}${parts[1][0]}'.toUpperCase();
    }
    return _fullName.isNotEmpty ? _fullName[0].toUpperCase() : 'HS';
  }

  String get _hsId {
    if (_userId.length >= 6) {
      return 'HS-${_userId.substring(0, 6).toUpperCase()}';
    }
    return 'HS-2026';
  }

  List<String> get _conditionTags {
    if (_conditions.trim().isEmpty || _conditions.toLowerCase() == 'none reported') {
      return ['Active PHR'];
    }
    return _conditions
        .split(',')
        .map((s) => s.trim())
        .where((s) => s.isNotEmpty)
        .take(3)
        .toList();
  }

  void _showEditProfileModal() {
    final nameCtrl = TextEditingController(text: _fullName);
    final bloodCtrl = TextEditingController(text: _bloodGroup);
    final condCtrl = TextEditingController(text: _conditions);
    final medCtrl = TextEditingController(text: _medications);
    final algCtrl = TextEditingController(text: _allergies);

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) {
        return Padding(
          padding: EdgeInsets.only(
            left: 20,
            right: 20,
            top: 20,
            bottom: MediaQuery.of(ctx).viewInsets.bottom + 20,
          ),
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Edit Profile & Medical Record',
                  style: GoogleFonts.dmSans(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    color: AppColors.n900,
                  ),
                ),
                const SizedBox(height: 14),
                _buildEditField('Full Name', nameCtrl),
                const SizedBox(height: 10),
                _buildEditField('Blood Group (e.g. O+, B+, A+)', bloodCtrl),
                const SizedBox(height: 10),
                _buildEditField('Chronic Conditions', condCtrl),
                const SizedBox(height: 10),
                _buildEditField('Current Medications', medCtrl),
                const SizedBox(height: 10),
                _buildEditField('Known Allergies', algCtrl),
                const SizedBox(height: 16),
                ActionButton(
                  label: 'Save Changes',
                  onPressed: () async {
                    final updated = {
                      'full_name': nameCtrl.text.trim().isEmpty ? _fullName : nameCtrl.text.trim(),
                      'blood_group': bloodCtrl.text.trim().isEmpty ? _bloodGroup : bloodCtrl.text.trim(),
                      'chronic_conditions': condCtrl.text.trim().isEmpty ? 'None reported' : condCtrl.text.trim(),
                      'current_medications': medCtrl.text.trim().isEmpty ? 'None reported' : medCtrl.text.trim(),
                      'allergies': algCtrl.text.trim().isEmpty ? 'No known allergies' : algCtrl.text.trim(),
                      'contact_number': _phoneNumber,
                      'gender': _gender,
                      'date_of_birth': _dob,
                    };

                    try {
                      if (_userId.isNotEmpty && !_userId.startsWith('local_')) {
                        await ApiClient.instance.put('/api/auth/profile/$_userId', data: updated);
                      }
                    } catch (_) {}

                    await ApiClient.instance.saveProfileMap(updated);
                    if (mounted) {
                      setState(() {
                        _fullName = updated['full_name']!;
                        _bloodGroup = updated['blood_group']!;
                        _conditions = updated['chronic_conditions']!;
                        _medications = updated['current_medications']!;
                        _allergies = updated['allergies']!;
                      });
                      Navigator.pop(ctx);
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(
                          backgroundColor: AppColors.s500,
                          content: Text('Profile & medical history updated!'),
                        ),
                      );
                    }
                  },
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildEditField(String label, TextEditingController ctrl) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: GoogleFonts.dmSans(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.n700),
        ),
        const SizedBox(height: 4),
        TextField(
          controller: ctrl,
          style: GoogleFonts.dmSans(fontSize: 13.5, color: AppColors.n900),
          decoration: InputDecoration(
            isDense: true,
            contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            border: OutlineInputBorder(
              borderRadius: BorderRadius.circular(8),
              borderSide: const BorderSide(color: AppColors.n300),
            ),
          ),
        ),
      ],
    );
  }

  void _showLanguageDialog() {
    showModalBottomSheet(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (context) {
        return Container(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Select Language / زبان منتخب کریں',
                style: GoogleFonts.dmSans(
                  fontSize: 16,
                  fontWeight: FontWeight.w600,
                  color: AppColors.n900,
                ),
              ),
              const SizedBox(height: 16),
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text('English', style: GoogleFonts.dmSans(fontSize: 14)),
                trailing: _selectedLanguage == 'English'
                    ? const Icon(Icons.check, color: AppColors.t600)
                    : null,
                onTap: () {
                  setState(() => _selectedLanguage = 'English');
                  Navigator.pop(context);
                },
              ),
              const Divider(color: AppColors.n100),
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text('اردو (Urdu)', style: GoogleFonts.dmSans(fontSize: 14)),
                trailing: _selectedLanguage == 'اردو'
                    ? const Icon(Icons.check, color: AppColors.t600)
                    : null,
                onTap: () {
                  setState(() => _selectedLanguage = 'اردو');
                  Navigator.pop(context);
                },
              ),
            ],
          ),
        );
      },
    );
  }

  void _showDataPrivacyDialog() {
    showModalBottomSheet(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (context) {
        return Container(
          padding: const EdgeInsets.all(22),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Data Privacy & Local Storage',
                style: GoogleFonts.dmSans(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: AppColors.n900,
                ),
              ),
              const SizedBox(height: 10),
              Text(
                'Your health data is protected under AES-256 encryption. By default, your 10 most recent verified reports are cached offline on this device.',
                style: GoogleFonts.dmSans(
                  fontSize: 12.5,
                  color: AppColors.n700,
                  height: 1.5,
                ),
              ),
              const SizedBox(height: 16),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.delete_outline_rounded, color: AppColors.e500),
                title: Text(
                  'Clear Offline SQLite Cache',
                  style: GoogleFonts.dmSans(fontSize: 13.5, fontWeight: FontWeight.w600, color: AppColors.e500),
                ),
                subtitle: Text(
                  'Deletes local copies; cloud data remains untouched.',
                  style: GoogleFonts.dmSans(fontSize: 11, color: AppColors.n500),
                ),
                onTap: () async {
                  await SQLiteManager.instance.clearAllCache();
                  if (context.mounted) {
                    Navigator.pop(context);
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(
                        content: Text(
                          'Offline cache purged successfully.',
                          style: GoogleFonts.dmSans(color: Colors.white, fontSize: 13),
                        ),
                        backgroundColor: AppColors.t700,
                        behavior: SnackBarBehavior.floating,
                      ),
                    );
                  }
                },
              ),
            ],
          ),
        );
      },
    );
  }

  Future<void> _handleLogout() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        title: Text(
          'Log Out',
          style: GoogleFonts.dmSans(fontWeight: FontWeight.w700, color: AppColors.n900),
        ),
        content: Text(
          'Are you sure you want to log out of HealthSync? Your 4-digit PIN quick-login will be cleared, and you will need to verify your phone number via SIM OTP next time.',
          style: GoogleFonts.dmSans(fontSize: 13, color: AppColors.n700, height: 1.5),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(
              'Cancel',
              style: GoogleFonts.dmSans(fontWeight: FontWeight.w600, color: AppColors.n600),
            ),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: Text(
              'Log Out',
              style: GoogleFonts.dmSans(fontWeight: FontWeight.w700, color: AppColors.e500),
            ),
          ),
        ],
      ),
    );

    if (confirmed == true) {
      await ApiClient.instance.clearAuth();
      if (mounted) {
        Navigator.pushAndRemoveUntil(
          context,
          MaterialPageRoute(builder: (context) => const LoginScreen()),
          (route) => false,
        );
      }
    }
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
              padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
              decoration: const BoxDecoration(
                color: AppColors.white,
                border: Border(bottom: BorderSide(color: AppColors.n100, width: 1)),
              ),
              child: Row(
                children: [
                  Text(
                    'Profile',
                    style: GoogleFonts.dmSans(
                      fontSize: 16,
                      fontWeight: FontWeight.w600,
                      color: AppColors.n900,
                      letterSpacing: -0.2,
                    ),
                  ),
                  const Spacer(),
                  GestureDetector(
                    onTap: _showEditProfileModal,
                    child: Container(
                      width: 34,
                      height: 34,
                      decoration: BoxDecoration(
                        color: AppColors.n100,
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: const Icon(
                        Icons.edit_outlined,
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
              child: ListView(
                padding: const EdgeInsets.all(12),
                children: [
                  // 1. Patient Profile Card (.mc)
                  CustomCard(
                    padding: const EdgeInsets.all(16),
                    child: Row(
                      children: [
                        Container(
                          width: 60,
                          height: 60,
                          decoration: const BoxDecoration(
                            color: AppColors.t200,
                            shape: BoxShape.circle,
                          ),
                          child: Center(
                            child: Text(
                              _initials,
                              style: GoogleFonts.dmSans(
                                fontSize: 20,
                                fontWeight: FontWeight.w700,
                                color: AppColors.t800,
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 14),

                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                _fullName,
                                style: GoogleFonts.dmSans(
                                  fontSize: 17,
                                  fontWeight: FontWeight.w700,
                                  color: AppColors.n900,
                                ),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                '$_hsId · $_bloodGroup Blood · $_gender',
                                style: GoogleFonts.dmSans(
                                  fontSize: 12,
                                  color: AppColors.n500,
                                ),
                              ),
                              if (_phoneNumber.isNotEmpty) ...[
                                const SizedBox(height: 2),
                                Text(
                                  _phoneNumber,
                                  style: GoogleFonts.dmMono(
                                    fontSize: 11.5,
                                    color: AppColors.t700,
                                    fontWeight: FontWeight.w500,
                                  ),
                                ),
                              ],
                              const SizedBox(height: 6),
                              Wrap(
                                spacing: 5,
                                runSpacing: 4,
                                children: _conditionTags.map((tag) {
                                  return StatusBadge(
                                    label: tag,
                                    variant: StatusBadgeVariant.teal,
                                    fontSize: 10,
                                    padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                                  );
                                }).toList(),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 10),

                  // 2. Medical Profile Section (.mc)
                  CustomCard(
                    title: 'Medical Profile (Tap to Edit)',
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      children: [
                        _buildProfileRow(
                          icon: Icons.favorite_border_rounded,
                          label: 'Conditions',
                          subtitle: _conditions,
                          onTap: _showEditProfileModal,
                        ),
                        _buildProfileRow(
                          icon: Icons.medication_outlined,
                          label: 'Medications',
                          subtitle: _medications,
                          onTap: _showEditProfileModal,
                        ),
                        _buildProfileRow(
                          icon: Icons.warning_amber_rounded,
                          label: 'Allergies',
                          subtitle: _allergies,
                          isLast: true,
                          onTap: _showEditProfileModal,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 10),

                  // 3. Doctor Sharing Section (.mc)
                  CustomCard(
                    title: 'Linked Doctors & 24h Access',
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Scan your doctor\'s desktop QR code to sync your health record for 24 hours, or disconnect linked doctors anytime.',
                          style: GoogleFonts.dmSans(fontSize: 12, color: AppColors.n600, height: 1.4),
                        ),
                        const SizedBox(height: 10),
                        Row(
                          children: [
                            Expanded(
                              child: ActionButton(
                                label: 'Scan Doctor QR',
                                icon: const Icon(Icons.qr_code_scanner_rounded, size: 16, color: Colors.white),
                                onPressed: () {
                                  Navigator.push(
                                    context,
                                    MaterialPageRoute(
                                      builder: (context) => QrShareScreen(
                                        patientId: _userId,
                                        openScannerFirst: true,
                                      ),
                                    ),
                                  );
                                },
                              ),
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: ActionButton(
                                label: 'Linked Doctors',
                                variant: ActionButtonVariant.secondary,
                                icon: const Icon(Icons.devices_other_rounded, size: 16, color: AppColors.t700),
                                onPressed: () {
                                  Navigator.push(
                                    context,
                                    MaterialPageRoute(
                                      builder: (context) => QrShareScreen(
                                        patientId: _userId,
                                        openScannerFirst: false,
                                      ),
                                    ),
                                  );
                                },
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 10),

                  // 4. Settings Section (.mc)
                  CustomCard(
                    title: 'Settings & Security',
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      children: [
                        _buildProfileRow(
                          icon: Icons.pin_outlined,
                          label: '4-Digit Login PIN',
                          subtitle: 'Active · Tap to verify current PIN & change',
                          onTap: () {
                            Navigator.push(
                              context,
                              MaterialPageRoute(
                                builder: (_) => PinSetupScreen(
                                  phoneNumber: _phoneNumber,
                                  isChangingPin: true,
                                ),
                              ),
                            );
                          },
                        ),
                        if (_biometricSupported)
                          _buildToggleRow(
                            icon: Icons.fingerprint_rounded,
                            label: 'Fingerprint Unlock',
                            subtitle: _biometricEnabled
                                ? 'Enabled · Unlock app with biometrics'
                                : 'Off · Use fingerprint on PIN lock screen',
                            value: _biometricEnabled,
                            onChanged: (val) async {
                              if (val) {
                                final ok = await BiometricService.instance.authenticate(
                                  reason: 'Confirm your fingerprint to enable biometric unlock',
                                );
                                if (!ok) return;
                              }
                              await ApiClient.instance.setBiometricEnabled(val);
                              if (mounted) {
                                setState(() => _biometricEnabled = val);
                              }
                            },
                          ),
                        _buildProfileRow(
                          icon: Icons.language_rounded,
                          label: 'Language',
                          subtitle: _selectedLanguage,
                          onTap: _showLanguageDialog,
                        ),
                        _buildToggleRow(
                          icon: Icons.notifications_none_rounded,
                          label: 'Notifications',
                          subtitle: _notificationsEnabled ? 'All clinical alerts enabled' : 'Alerts paused',
                          value: _notificationsEnabled,
                          onChanged: (val) => setState(() => _notificationsEnabled = val),
                        ),
                        _buildProfileRow(
                          icon: Icons.security_rounded,
                          label: 'Data Privacy & Cache',
                          subtitle: 'Manage local SQLite offline cache',
                          onTap: _showDataPrivacyDialog,
                        ),
                        _buildLogoutRow(),
                      ],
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

  Widget _buildProfileRow({
    required IconData icon,
    required String label,
    required String subtitle,
    required VoidCallback onTap,
    bool isLast = false,
  }) {
    return InkWell(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 11),
        decoration: BoxDecoration(
          border: Border(
            bottom: isLast ? BorderSide.none : const BorderSide(color: AppColors.n100, width: 1),
          ),
        ),
        child: Row(
          children: [
            Container(
              width: 36,
              height: 36,
              decoration: BoxDecoration(
                color: AppColors.t50,
                borderRadius: BorderRadius.circular(10),
              ),
              child: Icon(icon, color: AppColors.t600, size: 18),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    label,
                    style: GoogleFonts.dmSans(
                      fontSize: 13.5,
                      fontWeight: FontWeight.w500,
                      color: AppColors.n900,
                    ),
                  ),
                  const SizedBox(height: 1),
                  Text(
                    subtitle,
                    style: GoogleFonts.dmSans(
                      fontSize: 11.5,
                      color: AppColors.n500,
                    ),
                  ),
                ],
              ),
            ),
            const Icon(Icons.chevron_right_rounded, size: 18, color: AppColors.n400),
          ],
        ),
      ),
    );
  }

  Widget _buildToggleRow({
    required IconData icon,
    required String label,
    required String subtitle,
    required bool value,
    required ValueChanged<bool> onChanged,
  }) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 8),
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: AppColors.n100, width: 1)),
      ),
      child: Row(
        children: [
          Container(
            width: 36,
            height: 36,
            decoration: BoxDecoration(
              color: AppColors.t50,
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(icon, color: AppColors.t600, size: 18),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  label,
                  style: GoogleFonts.dmSans(
                    fontSize: 13.5,
                    fontWeight: FontWeight.w500,
                    color: AppColors.n900,
                  ),
                ),
                const SizedBox(height: 1),
                Text(
                  subtitle,
                  style: GoogleFonts.dmSans(
                    fontSize: 11.5,
                    color: AppColors.n500,
                  ),
                ),
              ],
            ),
          ),
          Switch.adaptive(
            value: value,
            activeColor: AppColors.t600,
            onChanged: onChanged,
          ),
        ],
      ),
    );
  }

  Widget _buildLogoutRow() {
    return InkWell(
      onTap: _handleLogout,
      child: Padding(
        padding: const EdgeInsets.only(top: 12, bottom: 4),
        child: Row(
          children: [
            Container(
              width: 36,
              height: 36,
              decoration: BoxDecoration(
                color: AppColors.e100,
                borderRadius: BorderRadius.circular(10),
              ),
              child: const Icon(
                Icons.logout_rounded,
                color: AppColors.e500,
                size: 18,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Log Out',
                    style: GoogleFonts.dmSans(
                      fontSize: 13.5,
                      fontWeight: FontWeight.w600,
                      color: AppColors.e500,
                    ),
                  ),
                  Text(
                    'Sign back in anytime with your Phone & 4-Digit PIN',
                    style: GoogleFonts.dmSans(
                      fontSize: 11,
                      color: AppColors.n500,
                    ),
                  ),
                ],
              ),
            ),
            const Icon(Icons.chevron_right_rounded, size: 18, color: AppColors.e500),
          ],
        ),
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
            Navigator.popUntil(context, (route) => route.isFirst);
          }),
          _buildNavItem(Icons.description_outlined, 'Trends', false, () {
            Navigator.pushReplacement(
              context,
              MaterialPageRoute(builder: (context) => const HealthTrendsScreen()),
            );
          }),
          _buildNavItem(Icons.show_chart_rounded, 'Timeline', false, () {
            Navigator.pushReplacement(
              context,
              MaterialPageRoute(builder: (context) => const HealthTimelineScreen()),
            );
          }),
          _buildNavItem(Icons.person_outline_rounded, 'Profile', true, () {}),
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
