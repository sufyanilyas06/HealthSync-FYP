import 'package:flutter/material.dart';

/// HealthSync Scientific & Mathematical Superscript Unit Formatter
/// Transforms ASCII exponent notation (e.g. `x10^9/l`, `x10^12/L`, `10^6/uL`, `mm^3`)
/// into true textbook mathematical superscripts (`×10⁹/L`, `×10¹²/L`, `10⁶/µL`, `mm³`).
///
/// Use [formatScientificUnit] for plain strings, and [ScientificText] in UI widgets
/// for guaranteed uniform-height, raised mathematical superscripts across every Android font!

const Map<String, String> _asciiToSup = {
  '0': '⁰',
  '1': '¹',
  '2': '²',
  '3': '³',
  '4': '⁴',
  '5': '⁵',
  '6': '⁶',
  '7': '⁷',
  '8': '⁸',
  '9': '⁹',
  '+': '⁺',
  '-': '⁻',
};

const Map<String, String> _supToAscii = {
  '⁰': '0',
  '¹': '1',
  '²': '2',
  '³': '3',
  '⁴': '4',
  '⁵': '5',
  '⁶': '6',
  '⁷': '7',
  '⁸': '8',
  '⁹': '9',
  '⁺': '+',
  '⁻': '-',
};

final RegExp _caretPowerRegex = RegExp(r'\^\s*([+-]?\d+)');
final RegExp _multTenSupRegex = RegExp(r'(?<![A-Za-z])[xX\*]\s*10(?=[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻])');
final RegExp _multTenCaretRegex = RegExp(r'(?<![A-Za-z])[xX\*]\s*10(?=\s*\^\s*[+-]?\d+)');
final RegExp _richPowerRegex = RegExp(r'(\^\s*([+-]?\d+)|([⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+))');

String _digitsToSuperscript(String digits) {
  final buf = StringBuffer();
  for (final ch in digits.split('')) {
    buf.write(_asciiToSup[ch] ?? ch);
  }
  return buf.toString();
}

String _superscriptToDigits(String sup) {
  final buf = StringBuffer();
  for (final ch in sup.split('')) {
    buf.write(_supToAscii[ch] ?? ch);
  }
  return buf.toString();
}

/// Normalizes unit casing and converts `^power` into clean Unicode mathematical superscripts.
/// Examples:
///   - `x10^9/l`   -> `×10⁹/L`
///   - `x10^12/l`  -> `×10¹²/L`
///   - `10^6/uL`   -> `10⁶/µL`
///   - `mm^3`      -> `mm³`
///   - `g/dl`      -> `g/dL`
String formatScientificUnit(String? rawUnit) {
  if (rawUnit == null) return '';
  var s = rawUnit.trim();
  if (s.isEmpty) return '';

  // 1. Replace `^<power>` with Unicode superscripts
  s = s.replaceAllMapped(_caretPowerRegex, (m) => _digitsToSuperscript(m.group(1) ?? ''));

  // 2. Replace `x10⁹` / `*10¹²` with proper multiplication symbol `×10⁹`
  s = s.replaceAll(_multTenSupRegex, '×10');

  // 3. Normalize common clinical unit casing
  s = s.replaceAllMapped(RegExp(r'\bg\s*/\s*dl\b', caseSensitive: false), (_) => 'g/dL');
  s = s.replaceAllMapped(RegExp(r'\bmg\s*/\s*dl\b', caseSensitive: false), (_) => 'mg/dL');
  s = s.replaceAllMapped(RegExp(r'\bmg\s*/\s*l\b', caseSensitive: false), (_) => 'mg/L');
  s = s.replaceAllMapped(RegExp(r'\bmmol\s*/\s*l\b', caseSensitive: false), (_) => 'mmol/L');
  s = s.replaceAllMapped(RegExp(r'\bmeq\s*/\s*l\b', caseSensitive: false), (_) => 'mEq/L');
  s = s.replaceAllMapped(RegExp(r'\buiu\s*/\s*ml\b', caseSensitive: false), (_) => 'µIU/mL');
  s = s.replaceAllMapped(RegExp(r'\bmiu\s*/\s*l\b', caseSensitive: false), (_) => 'mIU/L');
  s = s.replaceAllMapped(RegExp(r'\bng\s*/\s*ml\b', caseSensitive: false), (_) => 'ng/mL');
  s = s.replaceAllMapped(RegExp(r'\bpg\s*/\s*ml\b', caseSensitive: false), (_) => 'pg/mL');
  s = s.replaceAllMapped(RegExp(r'\biu\s*/\s*l\b', caseSensitive: false), (_) => 'IU/L');
  s = s.replaceAllMapped(RegExp(r'(?<![A-Za-z])u\s*/\s*l\b', caseSensitive: false), (_) => 'U/L');
  s = s.replaceAllMapped(RegExp(r'/\s*ul\b', caseSensitive: false), (_) => '/µL');
  s = s.replaceAllMapped(RegExp(r'\bfl\b', caseSensitive: false), (_) => 'fL');
  s = s.replaceAll(RegExp(r'/\s*l\b'), '/L');

  return s;
}

/// Formats any text string containing scientific units (e.g. `3.9 x10^12/l`) into clean display text.
String formatScientificText(String text) {
  if (text.isEmpty) return text;
  var s = text.replaceAll(_multTenCaretRegex, '×10');
  s = s.replaceAllMapped(_caretPowerRegex, (m) => _digitsToSuperscript(m.group(1) ?? ''));
  s = s.replaceAll(_multTenSupRegex, '×10');
  s = s.replaceAll(RegExp(r'/\s*l\b'), '/L');
  return s;
}

/// Renders text containing powers (`x10^9/L`, `×10¹²/L`, `10^6`, `mm^3`) with TRUE
/// textbook mathematical superscript typography (exact 0.68x font size raised cleanly above
/// baseline in the exact same font family — never mismatched fallback glyphs!).
class ScientificText extends StatelessWidget {
  final String text;
  final TextStyle? style;
  final TextAlign textAlign;
  final int? maxLines;
  final TextOverflow overflow;

  const ScientificText(
    this.text, {
    super.key,
    this.style,
    this.textAlign = TextAlign.start,
    this.maxLines,
    this.overflow = TextOverflow.clip,
  });

  @override
  Widget build(BuildContext context) {
    final normalized = formatScientificText(text);
    final baseStyle = style ?? DefaultTextStyle.of(context).style;
    final baseFontSize = baseStyle.fontSize ?? 13.0;

    if (!_richPowerRegex.hasMatch(normalized)) {
      return Text(
        normalized,
        style: baseStyle,
        textAlign: textAlign,
        maxLines: maxLines,
        overflow: overflow,
      );
    }

    final spans = <InlineSpan>[];
    int lastEnd = 0;

    for (final match in _richPowerRegex.allMatches(normalized)) {
      if (match.start > lastEnd) {
        spans.add(
          TextSpan(
            text: normalized.substring(lastEnd, match.start),
            style: baseStyle,
          ),
        );
      }

      final caretDigits = match.group(2);
      final unicodeSup = match.group(3);
      final exponentText = caretDigits ?? _superscriptToDigits(unicodeSup ?? '');

      spans.add(
        WidgetSpan(
          alignment: PlaceholderAlignment.top,
          child: Transform.translate(
            offset: Offset(0, -baseFontSize * 0.16),
            child: Text(
              exponentText,
              textScaler: TextScaler.noScaling,
              style: baseStyle.copyWith(
                fontSize: (baseFontSize * 0.68).clamp(8.0, 20.0),
                fontWeight: baseStyle.fontWeight ?? FontWeight.w600,
                height: 1.0,
              ),
            ),
          ),
        ),
      );

      lastEnd = match.end;
    }

    if (lastEnd < normalized.length) {
      spans.add(
        TextSpan(
          text: normalized.substring(lastEnd),
          style: baseStyle,
        ),
      );
    }

    return Text.rich(
      TextSpan(children: spans),
      textAlign: textAlign,
      maxLines: maxLines,
      overflow: overflow,
    );
  }
}
