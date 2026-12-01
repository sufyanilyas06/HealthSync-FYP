import 'package:flutter/material.dart';

/// HealthSync Design Tokens (SDS Phase II Section 7, ui_templates/mobile_UI.html)
/// Strict color palette matching the official web and mobile specifications.
class AppColors {
  AppColors._();

  // ── Primary Teal Palette ──
  static const Color t50 = Color(0xFFF0F9FB);
  static const Color t100 = Color(0xFFE4F0F3);
  static const Color t200 = Color(0xFFB8D7DF);
  static const Color t300 = Color(0xFF8BBEC8);
  static const Color t400 = Color(0xFF5BA3B2);
  static const Color t500 = Color(0xFF3A8FA0);
  static const Color t600 = Color(0xFF2B7A8C);
  static const Color t700 = Color(0xFF1F6B7A);
  static const Color t800 = Color(0xFF165B6A);
  static const Color t900 = Color(0xFF0D3B44);

  // ── Semantic Status: Normal / Success ──
  static const Color s100 = Color(0xFFE8F5E9);
  static const Color s500 = Color(0xFF3D9970);
  static const Color s700 = Color(0xFF2D7A56);

  // ── Semantic Status: Warning / Borderline ──
  static const Color w100 = Color(0xFFFFF3E0);
  static const Color w500 = Color(0xFFE6A23C);
  static const Color w700 = Color(0xFFB0782C);

  // ── Semantic Status: Alert / High Risk ──
  static const Color e100 = Color(0xFFFFEBEE);
  static const Color e500 = Color(0xFFC44D4D);
  static const Color e700 = Color(0xFF9A3333);

  // ── Neutrals & Grays ──
  static const Color n50 = Color(0xFFF8FAFA);
  static const Color n100 = Color(0xFFF0F3F4);
  static const Color n200 = Color(0xFFE0E6E8);
  static const Color n300 = Color(0xFFC8D2D4);
  static const Color n400 = Color(0xFFA8B5B8);
  static const Color n500 = Color(0xFF8A9A9E);
  static const Color n600 = Color(0xFF6B7D83);
  static const Color n700 = Color(0xFF4A5D64);
  static const Color n800 = Color(0xFF2D4A53);
  static const Color n900 = Color(0xFF1A2E35);

  // ── Whites & Backgrounds ──
  static const Color white = Color(0xFFFFFFFF);
  static const Color darkBackground = Color(0xFF1E2A2E);
  static const Color surfaceLight = Color(0xFFF8FAFA);

  // ── Card Border Highlights ──
  static const Color alertBorder = Color(0xFFFCA5A5);
  static const Color alertBackground = Color(0xFFFFF8F8);
  static const Color warnBorder = Color(0xFFFCD34D);
  static const Color warnBackground = Color(0xFFFFFDF0);
}
