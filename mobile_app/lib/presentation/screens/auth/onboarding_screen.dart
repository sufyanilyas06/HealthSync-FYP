import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../core/theme/app_colors.dart';
import '../../widgets/action_button.dart';
import 'login_screen.dart';

/// HealthSync Onboarding & Tutorial Screen
/// Faithful Flutter implementation of s-onboard from ui_templates/mobile_UI.html.
/// Includes bilingual English/Urdu indicator, feature spotlights, and active slide dots.
class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  final PageController _pageController = PageController();
  int _currentPage = 0;
  bool _isUrdu = false;

  final List<Map<String, dynamic>> _slides = [
    {
      'title_en': 'Track your health journey',
      'title_ur': 'اپنی صحت کا سفر ریکارڈ کریں',
      'sub_en': 'Upload lab reports, track biomarker trends, and get AI-powered insights — all in one secure place.',
      'sub_ur': 'لیب رپورٹس اپ لوڈ کریں، رجحانات دیکھیں اور مصنوعی ذہانت کے تجزیات ایک محفوظ جگہ حاصل کریں۔',
      'features': [
        {
          'icon': Icons.camera_alt_outlined,
          'title_en': 'Scan lab reports',
          'title_ur': 'لیب رپورٹس اسکین کریں',
          'desc_en': 'OCR extracts values automatically',
          'desc_ur': 'او سی آر خودکار طور پر ویلیوز نکالتا ہے',
        },
        {
          'icon': Icons.show_chart_rounded,
          'title_en': 'See health trends',
          'title_ur': 'صحت کے رجحانات دیکھیں',
          'desc_en': 'Visualize biomarker changes over time',
          'desc_ur': 'وقت کے ساتھ ساتھ بائیو مارکرز میں تبدیلیاں دیکھیں',
        },
        {
          'icon': Icons.qr_code_rounded,
          'title_en': 'Share with your doctor',
          'title_ur': 'ڈاکٹر کے ساتھ شیئر کریں',
          'desc_en': 'QR code sharing in seconds',
          'desc_ur': 'چند سیکنڈز میں کیو آر کوڈ شیئرنگ',
        },
      ]
    },
    {
      'title_en': 'AI Clinical Triage',
      'title_ur': 'طبی ٹریج اور رہنمائی',
      'sub_en': 'Decision-Tree algorithms identify abnormal biomarkers and suggest appropriate medical specialties.',
      'sub_ur': 'غیر معمولی ویلیوز کی بنیاد پر متعلقہ ماہر ڈاکٹر کی تجویز حاصل کریں۔',
      'features': [
        {
          'icon': Icons.verified_user_outlined,
          'title_en': 'High Creatinine Flag',
          'title_ur': 'گردے کی خرابی کا اشارہ',
          'desc_en': 'Maps to Nephrology consultations',
          'desc_ur': 'نیفرولوجی معائنے کی سفارش',
        },
        {
          'icon': Icons.bloodtype_outlined,
          'title_en': 'Glucose & HbA1c Alerts',
          'title_ur': 'شوگر کا الرٹ',
          'desc_en': 'Maps to Endocrinology specialists',
          'desc_ur': 'اینڈو کرائنولوجسٹ سے رجوع',
        },
        {
          'icon': Icons.notification_important_outlined,
          'title_en': '30-Day Duplicate Shield',
          'title_ur': 'اضافی ٹیسٹ سے بچاؤ',
          'desc_en': 'Flags redundant repeat lab tests',
          'desc_ur': '30 دن میں دوبارہ ٹیسٹ پر انتباہ',
        },
      ]
    },
    {
      'title_en': 'Offline & Private',
      'title_ur': 'آف لائن اور محفوظ ریکارڈ',
      'sub_en': 'Access your last 10 lab reports anytime without internet. Encrypted and stored securely in Pakistan.',
      'sub_ur': 'انٹرنیٹ کے بغیر بھی آخری 10 رپورٹس دیکھیں۔ ڈیٹا مکمل محفوظ اور انکرپٹڈ ہے۔',
      'features': [
        {
          'icon': Icons.cloud_off_rounded,
          'title_en': 'Offline SQLite Cache',
          'title_ur': 'آف لائن کیش',
          'desc_en': 'Cached reports always available',
          'desc_ur': 'ہر وقت بغیر انٹرنیٹ رپورٹس دستیاب',
        },
        {
          'icon': Icons.lock_outline_rounded,
          'title_en': '256-bit AES Encryption',
          'title_ur': 'مکمل انکرپشن',
          'desc_en': 'HIPAA-grade privacy standards',
          'desc_ur': 'اعلیٰ ترین سیکیورٹی معیار',
        },
        {
          'icon': Icons.delete_forever_outlined,
          'title_en': 'Right to Erasure',
          'title_ur': 'مکمل ڈیٹا حذف',
          'desc_en': 'Permanently purge data whenever you want',
          'desc_ur': 'جب چاہیں اکاؤنٹ اور رپورٹس ختم کریں',
        },
      ]
    },
  ];

  @override
  Widget build(BuildContext context) {
    final slide = _slides[_currentPage];

    return Scaffold(
      backgroundColor: AppColors.white,
      appBar: AppBar(
        backgroundColor: AppColors.white,
        elevation: 0,
        titleSpacing: 20,
        title: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Image.asset(
              'assets/images/healthsync_mark.png',
              height: 26,
              fit: BoxFit.contain,
            ),
            const SizedBox(width: 8),
            Text(
              'HealthSync',
              style: GoogleFonts.dmSans(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: AppColors.t900,
                letterSpacing: -0.3,
              ),
            ),
          ],
        ),
        actions: [
          // English / Urdu language switch pill
          GestureDetector(
            onTap: () {
              setState(() {
                _isUrdu = !_isUrdu;
              });
            },
            child: Container(
              margin: const EdgeInsets.only(right: 18),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              decoration: BoxDecoration(
                color: AppColors.t50,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: AppColors.t200),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    'EN',
                    style: GoogleFonts.dmSans(
                      fontSize: 11,
                      fontWeight: !_isUrdu ? FontWeight.w700 : FontWeight.w400,
                      color: !_isUrdu ? AppColors.t700 : AppColors.n500,
                    ),
                  ),
                  Text(' | ', style: TextStyle(color: AppColors.n300, fontSize: 11)),
                  Text(
                    'اردو',
                    style: GoogleFonts.dmSans(
                      fontSize: 11,
                      fontWeight: _isUrdu ? FontWeight.w700 : FontWeight.w400,
                      color: _isUrdu ? AppColors.t700 : AppColors.n500,
                    ),
                  ),
                ],
              ),
            ),
          )
        ],
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24.0),
          child: Column(
            children: [
              Expanded(
                child: PageView.builder(
                  controller: _pageController,
                  onPageChanged: (index) {
                    setState(() {
                      _currentPage = index;
                    });
                  },
                  itemCount: _slides.length,
                  itemBuilder: (context, index) {
                    final item = _slides[index];
                    final title = _isUrdu ? item['title_ur'] : item['title_en'];
                    final subtitle = _isUrdu ? item['sub_ur'] : item['sub_en'];
                    final features = item['features'] as List<Map<String, dynamic>>;

                    return SingleChildScrollView(
                      physics: const BouncingScrollPhysics(),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const SizedBox(height: 12),
                          // Official HealthSync Logo on welcome slide, clinical emblem on feature slides
                          if (index == 0)
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
                              decoration: BoxDecoration(
                                color: AppColors.t50.withValues(alpha: 0.55),
                                borderRadius: BorderRadius.circular(24),
                                border: Border.all(color: AppColors.t100),
                              ),
                              child: Image.asset(
                                'assets/images/healthsync_logo.png',
                                height: 96,
                                fit: BoxFit.contain,
                              ),
                            )
                          else
                            Container(
                              width: 100,
                              height: 100,
                              decoration: BoxDecoration(
                                color: AppColors.t50,
                                borderRadius: BorderRadius.circular(28),
                              ),
                              child: Icon(
                                index == 1
                                    ? Icons.medical_services_outlined
                                    : Icons.verified_user_outlined,
                                size: 48,
                                color: AppColors.t600,
                              ),
                            ),
                        const SizedBox(height: 24),

                        // Title
                        Text(
                          title,
                          textAlign: TextAlign.center,
                          style: GoogleFonts.dmSans(
                            fontSize: 24,
                            fontWeight: FontWeight.w700,
                            color: AppColors.n900,
                            letterSpacing: -0.3,
                          ),
                        ),
                        const SizedBox(height: 10),

                        // Subtitle
                        Text(
                          subtitle,
                          textAlign: TextAlign.center,
                          style: GoogleFonts.dmSans(
                            fontSize: 13.5,
                            color: AppColors.n600,
                            height: 1.6,
                          ),
                        ),
                        const SizedBox(height: 32),

                        // Features List
                        Column(
                          children: features.map((f) {
                            final fTitle = _isUrdu ? f['title_ur'] : f['title_en'];
                            final fDesc = _isUrdu ? f['desc_ur'] : f['desc_en'];

                            return Padding(
                              padding: const EdgeInsets.only(bottom: 14.0),
                              child: Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Container(
                                    width: 36,
                                    height: 36,
                                    decoration: BoxDecoration(
                                      color: AppColors.t100,
                                      borderRadius: BorderRadius.circular(10),
                                    ),
                                    child: Icon(
                                      f['icon'] as IconData,
                                      size: 18,
                                      color: AppColors.t600,
                                    ),
                                  ),
                                  const SizedBox(width: 12),
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          fTitle,
                                          style: GoogleFonts.dmSans(
                                            fontSize: 14,
                                            fontWeight: FontWeight.w600,
                                            color: AppColors.n900,
                                          ),
                                        ),
                                        const SizedBox(height: 2),
                                        Text(
                                          fDesc,
                                          style: GoogleFonts.dmSans(
                                            fontSize: 12,
                                            color: AppColors.n500,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                ],
                              ),
                            );
                          }).toList(),
                        ),
                      ],
                    ),
                  );
                },
                ),
              ),

              // Active slide indicator dots (.ob-dot.act)
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: List.generate(_slides.length, (index) {
                  final isActive = _currentPage == index;
                  return AnimatedContainer(
                    duration: const Duration(milliseconds: 250),
                    margin: const EdgeInsets.symmetric(horizontal: 3),
                    width: isActive ? 18 : 6,
                    height: 6,
                    decoration: BoxDecoration(
                      color: isActive ? AppColors.t600 : AppColors.n300,
                      borderRadius: BorderRadius.circular(3),
                    ),
                  );
                }),
              ),
              const SizedBox(height: 24),

              // Bottom Buttons
              ActionButton(
                label: _isUrdu ? 'شروع کریں' : 'Get Started',
                onPressed: () {
                  Navigator.pushReplacement(
                    context,
                    MaterialPageRoute(builder: (_) => const LoginScreen()),
                  );
                },
              ),
              const SizedBox(height: 10),

              ActionButton(
                label: _isUrdu ? 'پہلے سے اکاؤنٹ ہے؟ لاگ ان' : 'Already have an account? Sign in',
                variant: ActionButtonVariant.secondary,
                onPressed: () {
                  Navigator.pushReplacement(
                    context,
                    MaterialPageRoute(builder: (_) => const LoginScreen()),
                  );
                },
              ),
              const SizedBox(height: 16),
            ],
          ),
        ),
      ),
    );
  }
}
