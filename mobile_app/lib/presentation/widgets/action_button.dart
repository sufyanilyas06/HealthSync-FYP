import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../core/theme/app_colors.dart';

enum ActionButtonVariant {
  primary,   // .mb-p (solid teal #2b7a8c)
  secondary, // .mb-s (white with border #c8d2d4)
  danger,    // red action button
}

/// HealthSync Rounded Action Button Widget
/// Replicates .mbtn, .mb-p, .mb-s, and .mb-sm from ui_templates/mobile_UI.html.
class ActionButton extends StatelessWidget {
  final String label;
  final VoidCallback? onPressed;
  final ActionButtonVariant variant;
  final bool isSmall; // .mb-sm
  final bool isLoading;
  final Widget? icon;
  final double? width;

  const ActionButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.variant = ActionButtonVariant.primary,
    this.isSmall = false,
    this.isLoading = false,
    this.icon,
    this.width,
  });

  @override
  Widget build(BuildContext context) {
    Color bgColor;
    Color textColor;
    BorderSide borderSide;

    switch (variant) {
      case ActionButtonVariant.secondary:
        bgColor = AppColors.white;
        textColor = AppColors.t700;
        borderSide = const BorderSide(color: AppColors.n300, width: 1);
        break;
      case ActionButtonVariant.danger:
        bgColor = AppColors.e500;
        textColor = AppColors.white;
        borderSide = BorderSide.none;
        break;
      case ActionButtonVariant.primary:
      default:
        bgColor = AppColors.t600;
        textColor = AppColors.white;
        borderSide = BorderSide.none;
        break;
    }

    final height = isSmall ? 32.0 : 44.0;
    final fontSize = isSmall ? 12.0 : 13.5;
    final padding = isSmall
        ? const EdgeInsets.symmetric(horizontal: 12)
        : const EdgeInsets.symmetric(horizontal: 16);

    Widget content;
    if (isLoading) {
      content = SizedBox(
        width: isSmall ? 16 : 20,
        height: isSmall ? 16 : 20,
        child: CircularProgressIndicator(
          strokeWidth: 2,
          valueColor: AlwaysStoppedAnimation<Color>(textColor),
        ),
      );
    } else {
      content = Row(
        mainAxisSize: isSmall || width != null ? MainAxisSize.min : MainAxisSize.max,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          if (icon != null) ...[
            icon!,
            const SizedBox(width: 8),
          ],
          Text(
            label,
            style: GoogleFonts.dmSans(
              fontSize: fontSize,
              fontWeight: FontWeight.w600,
              color: textColor,
            ),
          ),
        ],
      );
    }

    return SizedBox(
      height: height,
      width: width ?? (isSmall ? null : double.infinity),
      child: Material(
        color: bgColor,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(10),
          side: borderSide,
        ),
        child: InkWell(
          onTap: isLoading ? null : onPressed,
          borderRadius: BorderRadius.circular(10),
          child: Padding(
            padding: padding,
            child: Center(child: content),
          ),
        ),
      ),
    );
  }
}
