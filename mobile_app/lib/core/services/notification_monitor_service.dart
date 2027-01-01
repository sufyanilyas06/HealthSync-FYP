import 'dart:async';
import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'api_client.dart';

/// Represents a newly arrived doctor recommendation alert.
class IncomingRecommendationAlert {
  final String id;
  final String doctorName;
  final String specialty;
  final String recType;
  final String urgency; // HIGH | MEDIUM | LOW
  final String clinicalNotes;
  final String? followUpDate;

  const IncomingRecommendationAlert({
    required this.id,
    required this.doctorName,
    required this.specialty,
    required this.recType,
    required this.urgency,
    required this.clinicalNotes,
    this.followUpDate,
  });
}

/// Real-time Clinical Recommendation Notification Monitor
/// While the patient is signed in and online, polls for newly published
/// doctor recommendations every 6 seconds. Whenever a doctor publishes a new
/// recommendation with `notify_immediately == true`, triggers:
///   1. A real Android Heads-Up System Notification (Instagram-style top banner
///      with sound + vibration, visible even when the app is minimized), AND
///   2. An in-app floating Instagram-style message banner stream.
class NotificationMonitorService {
  static final NotificationMonitorService instance = NotificationMonitorService._internal();
  NotificationMonitorService._internal();

  static const MethodChannel _channel = MethodChannel('com.healthsync.mobile/notifications');
  static const String _seenIdsStorageKey = 'healthsync_seen_rec_ids_v1';

  final FlutterSecureStorage _storage = const FlutterSecureStorage();
  final StreamController<IncomingRecommendationAlert> _alertController =
      StreamController<IncomingRecommendationAlert>.broadcast();

  Stream<IncomingRecommendationAlert> get onNewRecommendation => _alertController.stream;

  Timer? _pollTimer;
  bool _isChecking = false;
  bool _permissionRequested = false;
  bool _initializedForSession = false;
  final Set<String> _seenIds = {};

  /// Normalizes backend urgency values ('Low', 'Medium', 'High') into 'LOW' | 'MEDIUM' | 'HIGH'.
  static String normalizeUrgency(dynamic raw) {
    final up = (raw ?? 'Medium').toString().trim().toUpperCase();
    if (up == 'HIGH' || up == 'CRITICAL') return 'HIGH';
    if (up == 'LOW') return 'LOW';
    return 'MEDIUM';
  }

  Future<void> requestPermissionOnce() async {
    if (_permissionRequested) return;
    _permissionRequested = true;
    try {
      await _channel.invokeMethod('requestNotificationPermission');
    } catch (_) {}
  }

  /// Starts background polling for the currently signed-in patient.
  Future<void> start() async {
    await requestPermissionOnce();
    await _loadSeenIds();
    _pollTimer?.cancel();
    // Immediate initial check, then every 6 seconds while online
    unawaited(checkNow());
    _pollTimer = Timer.periodic(const Duration(seconds: 6), (_) {
      checkNow();
    });
  }

  /// Stops monitoring (e.g., on explicit user logout).
  Future<void> stop({bool clearSeen = false}) async {
    _pollTimer?.cancel();
    _pollTimer = null;
    _initializedForSession = false;
    if (clearSeen) {
      _seenIds.clear();
      try {
        await _storage.delete(key: _seenIdsStorageKey);
      } catch (_) {}
    }
  }

  Future<void> _loadSeenIds() async {
    if (_seenIds.isNotEmpty) return;
    try {
      final raw = await _storage.read(key: _seenIdsStorageKey);
      if (raw != null && raw.isNotEmpty) {
        final decoded = jsonDecode(raw);
        if (decoded is List) {
          _seenIds.addAll(decoded.map((e) => e.toString()));
        }
      }
    } catch (_) {}
  }

  Future<void> _persistSeenIds() async {
    try {
      final list = _seenIds.toList();
      final trimmed = list.length > 100 ? list.sublist(list.length - 100) : list;
      await _storage.write(key: _seenIdsStorageKey, value: jsonEncode(trimmed));
    } catch (_) {}
  }

  Future<void> markSeen(Iterable<String> ids) async {
    bool changed = false;
    for (final id in ids) {
      if (id.isNotEmpty && _seenIds.add(id)) {
        changed = true;
      }
    }
    if (changed) {
      await _persistSeenIds();
    }
  }

  /// Checks the live backend once for newly arrived doctor recommendations.
  Future<void> checkNow() async {
    if (_isChecking) return;
    _isChecking = true;

    try {
      final uid = await ApiClient.instance.getUserId();
      final token = await ApiClient.instance.getAccessToken();
      if (uid == null || uid.isEmpty || uid.startsWith('local_') || token == null || token.isEmpty) {
        return;
      }

      final response = await ApiClient.instance
          .get('/api/recommendations/$uid')
          .timeout(const Duration(seconds: 12));

      if (response.statusCode != 200 || response.data == null) return;

      final List<dynamic> items = response.data is List
          ? response.data as List<dynamic>
          : ((response.data is Map ? response.data['recommendations'] : null) as List<dynamic>? ?? []);

      final nowUtc = DateTime.now().toUtc();
      final bool isFirstBaselineSync = !_initializedForSession && _seenIds.isEmpty;
      _initializedForSession = true;

      bool dirty = false;
      for (final rawItem in items.reversed) {
        if (rawItem is! Map) continue;
        final item = Map<String, dynamic>.from(rawItem);
        final recId = (item['recommendation_id'] ?? item['id'] ?? '').toString();
        if (recId.isEmpty || _seenIds.contains(recId)) continue;

        _seenIds.add(recId);
        dirty = true;

        final notifyImmediately = item['notify_immediately'] != false;
        if (!notifyImmediately) continue;

        // On first baseline sync of a fresh install, only pop up recommendations from the last 5 mins
        if (isFirstBaselineSync) {
          final created = DateTime.tryParse(item['created_at']?.toString() ?? '')?.toUtc();
          if (created != null && nowUtc.difference(created).inMinutes > 5) {
            continue;
          }
        }

        final alert = IncomingRecommendationAlert(
          id: recId,
          doctorName: item['doctor_name']?.toString() ?? 'Your Doctor',
          specialty: item['doctor_specialty']?.toString() ??
              item['specialty']?.toString() ??
              'Clinical Specialist',
          recType: item['rec_type']?.toString() ?? 'Follow-up Test',
          urgency: normalizeUrgency(item['urgency_level'] ?? item['urgency']),
          clinicalNotes: item['clinical_notes']?.toString() ?? '',
          followUpDate: item['follow_up_date']?.toString(),
        );

        await _dispatchHeadsUpAlert(alert);
      }

      if (dirty) {
        await _persistSeenIds();
      }
    } catch (_) {
      // Offline or transient network issue: silently retry next cycle
    } finally {
      _isChecking = false;
    }
  }

  Future<void> _dispatchHeadsUpAlert(IncomingRecommendationAlert alert) async {
    // 1. Emit in-app Instagram-style banner
    if (!_alertController.isClosed) {
      _alertController.add(alert);
    }

    // 2. Fire native Android Heads-Up System Notification
    final followUpSuffix =
        (alert.followUpDate != null && alert.followUpDate!.isNotEmpty)
            ? '\nFollow-up: ${alert.followUpDate}'
            : '';
    try {
      await _channel.invokeMethod('showClinicalNotification', {
        'id': alert.id.hashCode.abs() % 100000,
        'title': '${alert.doctorName} · ${alert.recType}',
        'subText': '${alert.urgency} PRIORITY',
        'body': '${alert.clinicalNotes}$followUpSuffix',
        'urgency': alert.urgency,
      });
    } catch (_) {}
  }
}
