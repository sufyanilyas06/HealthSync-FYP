import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:intl/intl.dart';
import '../../../core/theme/app_colors.dart';
import '../../widgets/action_button.dart';
import 'pin_setup_screen.dart';

/// HealthSync First-Time Patient Profile Setup Screen
/// Displayed once after a new user verifies their phone number via SIM OTP.
/// Collects real demographic and medical baseline details before setting a 4-digit PIN.
class CompleteProfileScreen extends StatefulWidget {
  final String phoneNumber;
  final String email;
  final String signupToken;

  const CompleteProfileScreen({
    super.key,
    required this.phoneNumber,
    this.email = '',
    this.signupToken = '',
  });

  @override
  State<CompleteProfileScreen> createState() => _CompleteProfileScreenState();
}

class _CompleteProfileScreenState extends State<CompleteProfileScreen> {
  final TextEditingController _nameController = TextEditingController();
  final TextEditingController _conditionsController = TextEditingController();
  final TextEditingController _medicationsController = TextEditingController();
  final TextEditingController _allergiesController = TextEditingController();

  DateTime _selectedDob = DateTime(1998, 6, 15);
  String _selectedGender = 'Male';
  String _selectedBloodGroup = 'O+';
  String? _errorMessage;

  final List<String> _genders = ['Male', 'Female', 'Other'];
  final List<String> _bloodGroups = ['O+', 'O-', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-'];

  @override
  void dispose() {
    _nameController.dispose();
    _conditionsController.dispose();
    _medicationsController.dispose();
    _allergiesController.dispose();
    super.dispose();
  }

  Future<void> _pickDateOfBirth() async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _selectedDob,
      firstDate: DateTime(1920),
      lastDate: DateTime(now.year - 1, now.month, now.day),
    );
    if (picked != null && mounted) {
      setState(() {
        _selectedDob = picked;
      });
    }
  }

  void _handleContinueToPin() {
    final fullName = _nameController.text.trim();
    if (fullName.length < 2) {
      setState(() {
        _errorMessage = 'Please enter your full name to create your health record.';
      });
      return;
    }

    setState(() {
      _errorMessage = null;
    });

    final registrationData = {
      'phone_number': widget.phoneNumber,
      if (widget.email.isNotEmpty) 'email': widget.email,
      if (widget.signupToken.isNotEmpty) 'signup_token': widget.signupToken,
      'full_name': fullName,
      'date_of_birth': DateFormat('yyyy-MM-dd').format(_selectedDob),
      'gender': _selectedGender,
      'blood_group': _selectedBloodGroup,
      'chronic_conditions': _conditionsController.text.trim().isEmpty
          ? 'None reported'
          : _conditionsController.text.trim(),
      'current_medications': _medicationsController.text.trim().isEmpty
          ? 'None reported'
          : _medicationsController.text.trim(),
      'allergies': _allergiesController.text.trim().isEmpty
          ? 'No known allergies'
          : _allergiesController.text.trim(),
    };

    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => PinSetupScreen(
          phoneNumber: widget.phoneNumber,
          email: widget.email,
          isNewRegistration: true,
          registrationPayload: registrationData,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final age = DateTime.now().year - _selectedDob.year;

    return Scaffold(
      backgroundColor: AppColors.t900,
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 24.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Step badge
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: AppColors.t600.withOpacity(0.35),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: AppColors.t400.withOpacity(0.4)),
                ),
                child: Text(
                  'STEP 1 OF 2 · PATIENT PROFILE',
                  style: GoogleFonts.dmMono(
                    fontSize: 10.5,
                    fontWeight: FontWeight.w600,
                    color: AppColors.t200,
                  ),
                ),
              ),
              const SizedBox(height: 14),

              Text(
                'Complete your profile',
                style: GoogleFonts.dmSans(
                  fontSize: 23,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                  letterSpacing: -0.3,
                ),
              ),
              const SizedBox(height: 4),
              Text(
                widget.email.isNotEmpty
                    ? 'Verified: ${widget.phoneNumber} · ${widget.email}'
                    : 'Verified: ${widget.phoneNumber} · Used to calibrate age & gender medical reference ranges.',
                style: GoogleFonts.dmSans(
                  fontSize: 12.5,
                  color: Colors.white.withValues(alpha: 0.65),
                  height: 1.4,
                ),
              ),
              const SizedBox(height: 22),

              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  color: Colors.white.withOpacity(0.06),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: Colors.white.withOpacity(0.12)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _buildLabel('Full Name *'),
                    const SizedBox(height: 6),
                    _buildTextField(
                      controller: _nameController,
                      hint: 'e.g. Muhammad Ali / Ayesha Khan',
                      icon: Icons.person_outline_rounded,
                    ),
                    const SizedBox(height: 16),

                    // DOB & Gender Row
                    Row(
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              _buildLabel('Date of Birth ($age yrs)'),
                              const SizedBox(height: 6),
                              GestureDetector(
                                onTap: _pickDateOfBirth,
                                child: Container(
                                  height: 46,
                                  padding: const EdgeInsets.symmetric(horizontal: 12),
                                  decoration: BoxDecoration(
                                    color: Colors.white.withOpacity(0.08),
                                    borderRadius: BorderRadius.circular(10),
                                    border: Border.all(color: Colors.white.withOpacity(0.20)),
                                  ),
                                  child: Row(
                                    children: [
                                      const Icon(Icons.calendar_today_outlined, size: 15, color: Colors.white70),
                                      const SizedBox(width: 8),
                                      Text(
                                        DateFormat('dd MMM yyyy').format(_selectedDob),
                                        style: GoogleFonts.dmMono(
                                          fontSize: 12.5,
                                          color: Colors.white,
                                          fontWeight: FontWeight.w500,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              _buildLabel('Blood Group'),
                              const SizedBox(height: 6),
                              Container(
                                height: 46,
                                padding: const EdgeInsets.symmetric(horizontal: 12),
                                decoration: BoxDecoration(
                                  color: Colors.white.withOpacity(0.08),
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(color: Colors.white.withOpacity(0.20)),
                                ),
                                child: DropdownButtonHideUnderline(
                                  child: DropdownButton<String>(
                                    value: _selectedBloodGroup,
                                    dropdownColor: AppColors.t900,
                                    isExpanded: true,
                                    style: GoogleFonts.dmMono(color: Colors.white, fontSize: 13.5),
                                    items: _bloodGroups
                                        .map((bg) => DropdownMenuItem(value: bg, child: Text(bg)))
                                        .toList(),
                                    onChanged: (val) {
                                      if (val != null) setState(() => _selectedBloodGroup = val);
                                    },
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 16),

                    // Gender selector chips
                    _buildLabel('Biological Gender (for lab reference ranges)'),
                    const SizedBox(height: 6),
                    Row(
                      children: _genders.map((g) {
                        final isSelected = _selectedGender == g;
                        return Expanded(
                          child: Padding(
                            padding: EdgeInsets.only(right: g == _genders.last ? 0 : 8),
                            child: GestureDetector(
                              onTap: () => setState(() => _selectedGender = g),
                              child: Container(
                                height: 40,
                                decoration: BoxDecoration(
                                  color: isSelected ? AppColors.t600 : Colors.white.withOpacity(0.08),
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(
                                    color: isSelected ? AppColors.t400 : Colors.white.withOpacity(0.20),
                                  ),
                                ),
                                child: Center(
                                  child: Text(
                                    g,
                                    style: GoogleFonts.dmSans(
                                      fontSize: 13,
                                      fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                                      color: Colors.white,
                                    ),
                                  ),
                                ),
                              ),
                            ),
                          ),
                        );
                      }).toList(),
                    ),
                    const SizedBox(height: 16),

                    _buildLabel('Chronic Conditions (Optional)'),
                    const SizedBox(height: 6),
                    _buildTextField(
                      controller: _conditionsController,
                      hint: 'e.g. Diabetes, Hypertension (or leave blank)',
                      icon: Icons.favorite_border_rounded,
                    ),
                    const SizedBox(height: 14),

                    _buildLabel('Current Medications (Optional)'),
                    const SizedBox(height: 6),
                    _buildTextField(
                      controller: _medicationsController,
                      hint: 'e.g. Metformin 500mg, Vitamin D (or leave blank)',
                      icon: Icons.medication_outlined,
                    ),
                    const SizedBox(height: 14),

                    _buildLabel('Known Allergies (Optional)'),
                    const SizedBox(height: 6),
                    _buildTextField(
                      controller: _allergiesController,
                      hint: 'e.g. Penicillin, None (or leave blank)',
                      icon: Icons.warning_amber_rounded,
                    ),

                    if (_errorMessage != null) ...[
                      const SizedBox(height: 12),
                      Text(
                        _errorMessage!,
                        style: GoogleFonts.dmSans(color: AppColors.e500, fontSize: 12),
                      ),
                    ],
                    const SizedBox(height: 20),

                    ActionButton(
                      label: 'Next: Set 4-Digit Security PIN →',
                      onPressed: _handleContinueToPin,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildLabel(String text) {
    return Text(
      text,
      style: GoogleFonts.dmSans(
        fontSize: 12,
        fontWeight: FontWeight.w500,
        color: Colors.white.withOpacity(0.75),
      ),
    );
  }

  Widget _buildTextField({
    required TextEditingController controller,
    required String hint,
    required IconData icon,
  }) {
    return Container(
      height: 46,
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: Colors.white.withValues(alpha: 0.20)),
      ),
      child: TextField(
        controller: controller,
        cursorColor: Colors.white,
        style: GoogleFonts.dmSans(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w500),
        decoration: InputDecoration(
          filled: false,
          fillColor: Colors.transparent,
          prefixIcon: Icon(icon, color: Colors.white70, size: 18),
          hintText: hint,
          hintStyle: GoogleFonts.dmSans(color: Colors.white54, fontSize: 13),
          border: InputBorder.none,
          enabledBorder: InputBorder.none,
          focusedBorder: InputBorder.none,
          errorBorder: InputBorder.none,
          focusedErrorBorder: InputBorder.none,
          contentPadding: const EdgeInsets.symmetric(vertical: 12),
        ),
      ),
    );
  }
}
