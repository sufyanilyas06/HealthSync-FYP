import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:healthsync_mobile/presentation/screens/trends/health_trends_screen.dart';
import 'package:healthsync_mobile/core/theme/app_theme.dart';
import 'package:healthsync_mobile/core/utils/unit_formatter.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const MethodChannel secureStorageChannel =
      MethodChannel('plugins.it_nomads.com/flutter_secure_storage');

  setUp(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(secureStorageChannel, (MethodCall call) async {
      return null;
    });
  });

  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(secureStorageChannel, null);
  });

  testWidgets('HealthTrendsScreen renders empty state cleanly', (WidgetTester tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: const HealthTrendsScreen(),
      ),
    );
    await tester.pumpAndSettle(const Duration(seconds: 3));
    expect(find.text('Health Trends'), findsOneWidget);
    expect(find.text('No Biomarker Trends Yet'), findsOneWidget);
    expect(find.text('Upload Lab Report →'), findsOneWidget);
  });

  testWidgets('HealthTrendsScreen renders single-point, multi-point, extreme values & range filtering cleanly',
      (WidgetTester tester) async {
    final now = DateTime.now();
    final recentTs = now.subtract(const Duration(days: 5)).toIso8601String();
    final oldTs = now.subtract(const Duration(days: 220)).toIso8601String();

    final sampleBiomarkers = <Map<String, dynamic>>[
      {
        'marker_name': 'HbA1c',
        'risk_flag': 'high',
        'unit': '%',
        'min_ref': 4.0,
        'max_ref': 5.6,
        'latest_value': 7.8,
        'series': [
          {'value': 6.9, 'date': 'Jan 12', 'timestamp': oldTs, 'risk_flag': 'high'},
          {'value': 7.8, 'date': 'Dec 16', 'timestamp': recentTs, 'risk_flag': 'high'},
        ],
      },
      {
        'marker_name': 'Platelets',
        'risk_flag': 'normal',
        'unit': '/uL',
        'min_ref': 150000,
        'max_ref': 450000,
        'latest_value': 250000,
        'series': [
          {'value': 250000, 'date': 'Dec 16', 'timestamp': recentTs, 'risk_flag': 'normal'},
        ],
      },
      {
        'marker_name': 'Malformed Marker',
        'risk_flag': null,
        'unit': null,
        'min_ref': 'bad',
        'max_ref': null,
        'latest_value': 'nan',
        'series': [],
      },
    ];

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: HealthTrendsScreen(
          initialBiomarkers: sampleBiomarkers,
          initialAiSummary: 'Your HbA1c rose slightly from 6.9% to 7.8%.',
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Health Trends'), findsOneWidget);
    expect(find.text('HbA1c'), findsWidgets);
    expect(find.text('AI LONGITUDINAL INSIGHT'), findsOneWidget);
    expect(find.text('RECORDED OBSERVATIONS (HBA1C)'), findsOneWidget);

    // Tap 1M range filter
    await tester.tap(find.text('1M'));
    await tester.pumpAndSettle();
    expect(find.text('RECORDED OBSERVATIONS (HBA1C)'), findsOneWidget);

    // Switch to Platelets (large 250k numbers, single data point)
    await tester.tap(find.text('Platelets'));
    await tester.pumpAndSettle();
    expect(find.text('RECORDED OBSERVATIONS (PLATELETS)'), findsOneWidget);

    // Switch to Malformed Marker (empty series, null fields) -> must NOT crash
    await tester.tap(find.text('Malformed Marker'));
    await tester.pumpAndSettle();
    expect(find.text('RECORDED OBSERVATIONS (MALFORMED MARKER)'), findsOneWidget);
  });

  testWidgets('ScientificText & formatScientificUnit render mathematical superscripts with no caret',
      (WidgetTester tester) async {
    expect(formatScientificUnit('x10^9/l'), '×10⁹/L');
    expect(formatScientificUnit('x10^12/l'), '×10¹²/L');
    expect(formatScientificUnit('10^6/uL'), '10⁶/µL');
    expect(formatScientificUnit('mm^3'), 'mm³');
    expect(formatScientificUnit('g/dl'), 'g/dL');

    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: Column(
            children: [
              ScientificText('125 x10^9/l'),
              ScientificText('3.9 ×10¹²/L'),
            ],
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.textContaining('^'), findsNothing);
    expect(find.text('9'), findsOneWidget);
    expect(find.text('12'), findsOneWidget);
  });
}
