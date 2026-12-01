import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../core/theme/app_colors.dart';

enum CustomCardVariant {
  standard, // .mc
  alert,    // .mc.alert
  warn,     // .mc.warn
  info,     // .mc.info
}

/// HealthSync Reusable Card Component
/// Faithfully reproduces .mc, .mc.alert, .mc.warn, and .mc.info from ui_templates/mobile_UI.html.
class CustomCard extends StatelessWidget {
  final Widget child;
  final CustomCardVariant variant;
  final String? title;
  final EdgeInsetsGeometry padding;
  final VoidCallback? onTap;

  const CustomCard({
    super.key,
    required this.child,
    this.variant = CustomCardVariant.standard,
    this.title,
    this.padding = const EdgeInsets.all(14),
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    Color backgroundColor;
    Color borderColor;
    Color? accentColor;

    switch (variant) {
      case CustomCardVariant.alert:
        backgroundColor = AppColors.alertBackground;
        borderColor = AppColors.alertBorder;
        accentColor = AppColors.e500;
        break;
      case CustomCardVariant.warn:
        backgroundColor = AppColors.warnBackground;
        borderColor = AppColors.warnBorder;
        accentColor = AppColors.w500;
        break;
      case CustomCardVariant.info:
        backgroundColor = AppColors.t50;
        borderColor = AppColors.t200;
        accentColor = AppColors.t500;
        break;
      case CustomCardVariant.standard:
      default:
        backgroundColor = AppColors.white;
        borderColor = AppColors.n200;
        accentColor = null;
        break;
    }

    final radius = BorderRadius.circular(variant == CustomCardVariant.standard ? 14 : 10);

    final cardContent = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        if (title != null && title!.isNotEmpty) ...[
          Text(
            title!.toUpperCase(),
            style: GoogleFonts.dmSans(
              fontSize: 10.5,
              fontWeight: FontWeight.w700,
              color: AppColors.n500,
              letterSpacing: 0.6,
            ),
          ),
          const SizedBox(height: 10),
        ],
        child,
      ],
    );

    return Container(
      decoration: BoxDecoration(
        color: backgroundColor,
        borderRadius: radius,
        border: Border.all(color: borderColor, width: 1),
        boxShadow: const [
          BoxShadow(
            color: Color.fromRGBO(26, 46, 53, 0.06),
            offset: Offset(0, 1),
            blurRadius: 4,
          ),
        ],
      ),
      child: ClipRRect(
        borderRadius: radius,
        child: Container(
          decoration: accentColor != null
              ? BoxDecoration(
                  border: Border(
                    left: BorderSide(color: accentColor, width: 4),
                  ),
                )
              : null,
          child: Material(
            color: Colors.transparent,
            child: InkWell(
              onTap: onTap,
              borderRadius: radius,
              child: Padding(
                padding: padding,
                child: cardContent,
              ),
            ),
          ),
        ),
      ),
    );
  }
}
