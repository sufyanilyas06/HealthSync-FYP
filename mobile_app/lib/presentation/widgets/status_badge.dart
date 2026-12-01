import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../core/theme/app_colors.dart';

enum StatusBadgeVariant {
  normal,     // .mb-n (green)
  alert,      // .mb-a (red)
  borderline, // .mb-b (amber/orange)
  teal,       // .mb-t (teal)
}

/// HealthSync Status Badge Widget
/// Replicates .mbadge (.mb-n, .mb-a, .mb-b, .mb-t) pill badges from ui_templates/mobile_UI.html.
class StatusBadge extends StatelessWidget {
  final String label;
  final StatusBadgeVariant variant;
  final double fontSize;
  final EdgeInsetsGeometry padding;

  const StatusBadge({
    super.key,
    required this.label,
    this.variant = StatusBadgeVariant.normal,
    this.fontSize = 10.5,
    this.padding = const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
  });

  /// Factory constructor to map string risk flags ('normal', 'low', 'high', 'critical') directly
  factory StatusBadge.fromRiskFlag(String flag, {String? customLabel}) {
    switch (flag.toLowerCase()) {
      case 'high':
      case 'critical':
        return StatusBadge(
          label: customLabel ?? flag.toUpperCase(),
          variant: StatusBadgeVariant.alert,
        );
      case 'low':
      case 'borderline':
      case 'warn':
        return StatusBadge(
          label: customLabel ?? flag.toUpperCase(),
          variant: StatusBadgeVariant.borderline,
        );
      case 'teal':
      case 'info':
        return StatusBadge(
          label: customLabel ?? flag.toUpperCase(),
          variant: StatusBadgeVariant.teal,
        );
      case 'normal':
      default:
        return StatusBadge(
          label: customLabel ?? 'NORMAL',
          variant: StatusBadgeVariant.normal,
        );
    }
  }

  @override
  Widget build(BuildContext context) {
    Color bgColor;
    Color textColor;

    switch (variant) {
      case StatusBadgeVariant.alert:
        bgColor = AppColors.e100;
        textColor = AppColors.e700;
        break;
      case StatusBadgeVariant.borderline:
        bgColor = AppColors.w100;
        textColor = AppColors.w700;
        break;
      case StatusBadgeVariant.teal:
        bgColor = AppColors.t100;
        textColor = AppColors.t800;
        break;
      case StatusBadgeVariant.normal:
      default:
        bgColor = AppColors.s100;
        textColor = AppColors.s700;
        break;
    }

    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: bgColor,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        label,
        style: GoogleFonts.dmSans(
          fontSize: fontSize,
          fontWeight: FontWeight.w600,
          color: textColor,
        ),
      ),
    );
  }
}
