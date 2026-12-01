import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'app_colors.dart';

/// HealthSync Global Application Theme
/// Configures Typography (DM Sans / DM Mono), Material 3 Color Schemes,
/// and consistent button/card/input geometries matching ui_templates/mobile_UI.html.
class AppTheme {
  AppTheme._();

  static ThemeData get lightTheme {
    final baseTextTheme = GoogleFonts.dmSansTextTheme();

    return ThemeData(
      useMaterial3: true,
      scaffoldBackgroundColor: AppColors.n50,
      colorScheme: const ColorScheme(
        brightness: Brightness.light,
        primary: AppColors.t600,
        onPrimary: AppColors.white,
        primaryContainer: AppColors.t100,
        onPrimaryContainer: AppColors.t900,
        secondary: AppColors.t500,
        onSecondary: AppColors.white,
        error: AppColors.e500,
        onError: AppColors.white,
        surface: AppColors.white,
        onSurface: AppColors.n900,
      ),

      // App Bar Theme matching .mhdr
      appBarTheme: AppBarTheme(
        backgroundColor: AppColors.white,
        foregroundColor: AppColors.n900,
        elevation: 0,
        centerTitle: false,
        titleTextStyle: GoogleFonts.dmSans(
          fontSize: 16,
          fontWeight: FontWeight.w600,
          color: AppColors.n900,
          letterSpacing: -0.3,
        ),
        iconTheme: const IconThemeData(color: AppColors.t600),
      ),

      // Card Theme matching .mc
      cardTheme: CardThemeData(
        color: AppColors.white,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: const BorderSide(color: AppColors.n200, width: 1),
        ),
      ),

      // Elevated / Primary Button Theme matching .mbtn.mb-p
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: AppColors.t600,
          foregroundColor: AppColors.white,
          elevation: 0,
          minimumSize: const Size.fromHeight(44),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
          textStyle: GoogleFonts.dmSans(
            fontSize: 13.5,
            fontWeight: FontWeight.w600,
          ),
        ),
      ),

      // Outlined / Secondary Button Theme matching .mbtn.mb-s
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: AppColors.t700,
          backgroundColor: AppColors.white,
          elevation: 0,
          minimumSize: const Size.fromHeight(44),
          side: const BorderSide(color: AppColors.n300, width: 1),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
          textStyle: GoogleFonts.dmSans(
            fontSize: 13,
            fontWeight: FontWeight.w500,
          ),
        ),
      ),

      // Text Input Decoration Theme matching .minput
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: AppColors.white,
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        hintStyle: GoogleFonts.dmSans(
          color: AppColors.n400,
          fontSize: 14,
        ),
        labelStyle: GoogleFonts.dmSans(
          color: AppColors.n700,
          fontSize: 13,
          fontWeight: FontWeight.w500,
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: AppColors.n300, width: 1.5),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: AppColors.t500, width: 1.5),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: AppColors.e500, width: 1.5),
        ),
        focusedErrorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: AppColors.e500, width: 2),
        ),
      ),

      // Global Typography Hierarchy (DM Sans)
      textTheme: baseTextTheme.copyWith(
        displayLarge: GoogleFonts.dmSans(
          fontSize: 28,
          fontWeight: FontWeight.w700,
          color: AppColors.n900,
          letterSpacing: -0.5,
        ),
        titleLarge: GoogleFonts.dmSans(
          fontSize: 18,
          fontWeight: FontWeight.w600,
          color: AppColors.n900,
          letterSpacing: -0.3,
        ),
        titleMedium: GoogleFonts.dmSans(
          fontSize: 15,
          fontWeight: FontWeight.w600,
          color: AppColors.n900,
        ),
        titleSmall: GoogleFonts.dmSans(
          fontSize: 10.5,
          fontWeight: FontWeight.w700,
          color: AppColors.n500,
          letterSpacing: 0.6,
        ),
        bodyLarge: GoogleFonts.dmSans(
          fontSize: 14,
          fontWeight: FontWeight.w400,
          color: AppColors.n800,
        ),
        bodyMedium: GoogleFonts.dmSans(
          fontSize: 12.5,
          fontWeight: FontWeight.w400,
          color: AppColors.n700,
        ),
        bodySmall: GoogleFonts.dmSans(
          fontSize: 11,
          fontWeight: FontWeight.w400,
          color: AppColors.n500,
        ),
      ),
    );
  }

  /// Monospace text style for lab numerical values, dates, and QR IDs
  static TextStyle monoStyle({
    double fontSize = 13,
    FontWeight fontWeight = FontWeight.w500,
    Color color = AppColors.n900,
  }) {
    return GoogleFonts.dmMono(
      fontSize: fontSize,
      fontWeight: fontWeight,
      color: color,
    );
  }
}
