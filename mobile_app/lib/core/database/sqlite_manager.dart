import 'dart:async';
import 'package:flutter/foundation.dart';
import 'package:path/path.dart';
import 'package:sqflite/sqflite.dart';

/// HealthSync Mobile Offline SQLite Database Manager (SDS Section 3.1.6, US-17, NFR-A-01)
/// Caches the last 10 processed diagnostic reports and extracted biomarkers locally.
/// Enables seamless offline review of longitudinal health history without network access.
class SQLiteManager {
  static final SQLiteManager instance = SQLiteManager._internal();
  static Database? _database;

  /// Observable state indicating whether the app is currently serving from local offline cache
  final ValueNotifier<bool> isOfflineMode = ValueNotifier<bool>(false);

  SQLiteManager._internal();

  /// Retrieves the active SQLite database instance, initializing if necessary.
  Future<Database> get database async {
    if (_database != null) return _database!;
    _database = await _initDatabase();
    return _database!;
  }

  Future<Database> _initDatabase() async {
    final dbPath = await getDatabasesPath();
    final path = join(dbPath, 'healthsync_offline_cache.db');

    return await openDatabase(
      path,
      version: 1,
      onCreate: _createTables,
    );
  }

  Future<void> _createTables(Database db, int version) async {
    // 1. Cached Reports table (stores up to last 10 verified lab reports)
    await db.execute('''
      CREATE TABLE cached_reports (
        report_id TEXT PRIMARY KEY,
        patient_id TEXT NOT NULL,
        upload_timestamp TEXT NOT NULL,
        verification_status TEXT NOT NULL,
        total_biomarkers INTEGER DEFAULT 0,
        abnormal_count INTEGER DEFAULT 0,
        summary TEXT,
        cached_at INTEGER NOT NULL
      )
    ''');

    // 2. Cached Biomarkers table (stores granular observations belonging to cached reports)
    await db.execute('''
      CREATE TABLE cached_biomarkers (
        record_id TEXT PRIMARY KEY,
        report_id TEXT NOT NULL,
        marker_name TEXT NOT NULL,
        extracted_value REAL NOT NULL,
        unit TEXT NOT NULL,
        risk_flag TEXT NOT NULL,
        FOREIGN KEY (report_id) REFERENCES cached_reports (report_id) ON DELETE CASCADE
      )
    ''');

    // Create index for fast time-series queries
    await db.execute(
      'CREATE INDEX idx_cached_reports_time ON cached_reports (upload_timestamp DESC)'
    );
    await db.execute(
      'CREATE INDEX idx_cached_biomarkers_report ON cached_biomarkers (report_id)'
    );
  }

  /// Caches a batch of reports and enforces the strict 10-report sliding window limit (US-17).
  Future<void> cacheReports(List<Map<String, dynamic>> reports) async {
    final db = await database;
    final now = DateTime.now().millisecondsSinceEpoch;

    await db.transaction((txn) async {
      final batch = txn.batch();

      for (final rep in reports) {
        final reportId = rep['report_id'] as String;
        final patientId = rep['patient_id'] as String? ?? 'unknown';
        final uploadTs = rep['upload_timestamp'] as String? ?? DateTime.now().toIso8601String();
        final status = rep['verification_status'] as String? ?? 'verified';
        final summary = rep['summary'] as String? ?? '';
        final biomarkers = (rep['biomarkers'] as List<dynamic>?) ?? [];

        int abnormalCount = 0;
        for (final b in biomarkers) {
          final flag = b['risk_flag']?.toString() ?? 'normal';
          if (flag != 'normal') abnormalCount++;
        }

        batch.insert(
          'cached_reports',
          {
            'report_id': reportId,
            'patient_id': patientId,
            'upload_timestamp': uploadTs,
            'verification_status': status,
            'total_biomarkers': biomarkers.length,
            'abnormal_count': abnormalCount,
            'summary': summary,
            'cached_at': now,
          },
          conflictAlgorithm: ConflictAlgorithm.replace,
        );

        // Delete existing biomarkers for this report before re-inserting
        batch.delete('cached_biomarkers', where: 'report_id = ?', whereArgs: [reportId]);

        for (final b in biomarkers) {
          final recordId = b['record_id']?.toString() ?? UniqueKey().toString();
          batch.insert(
            'cached_biomarkers',
            {
              'record_id': recordId,
              'report_id': reportId,
              'marker_name': b['marker_name']?.toString() ?? '',
              'extracted_value': (b['extracted_value'] as num?)?.toDouble() ?? 0.0,
              'unit': b['unit']?.toString() ?? '',
              'risk_flag': b['risk_flag']?.toString() ?? 'normal',
            },
            conflictAlgorithm: ConflictAlgorithm.replace,
          );
        }
      }

      await batch.commit(noResult: true);

      // Prune cache: Keep only the 10 most recent reports (SDS NFR-A-01, US-17)
      await txn.rawDelete('''
        DELETE FROM cached_reports 
        WHERE report_id NOT IN (
          SELECT report_id FROM cached_reports 
          ORDER BY upload_timestamp DESC 
          LIMIT 10
        )
      ''');

      // Purge orphan biomarkers
      await txn.rawDelete('''
        DELETE FROM cached_biomarkers 
        WHERE report_id NOT IN (SELECT report_id FROM cached_reports)
      ''');
    });
  }

  /// Retrieves the last 10 cached reports with their respective biomarkers from local SQLite.
  Future<List<Map<String, dynamic>>> getCachedReports() async {
    final db = await database;
    final List<Map<String, dynamic>> reportRows = await db.query(
      'cached_reports',
      orderBy: 'upload_timestamp DESC',
      limit: 10,
    );

    final List<Map<String, dynamic>> fullReports = [];

    for (final r in reportRows) {
      final reportMap = Map<String, dynamic>.from(r);
      final reportId = r['report_id'] as String;

      final biomarkerRows = await db.query(
        'cached_biomarkers',
        where: 'report_id = ?',
        whereArgs: [reportId],
      );

      reportMap['biomarkers'] = biomarkerRows;
      fullReports.add(reportMap);
    }

    return fullReports;
  }

  /// Sets offline mode state flag for reactive UI banners.
  void setOfflineState(bool offline) {
    if (isOfflineMode.value != offline) {
      isOfflineMode.value = offline;
    }
  }

  /// Purges all cached records (invoked on user logout or privacy erasure NFR-S-02).
  Future<void> clearCache() async {
    final db = await database;
    await db.delete('cached_biomarkers');
    await db.delete('cached_reports');
    isOfflineMode.value = false;
  }

  Future<void> clearAllCache() async => await clearCache();
}
