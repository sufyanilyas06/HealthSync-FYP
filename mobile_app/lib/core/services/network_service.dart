import 'dart:async';
import 'dart:io';
import 'package:flutter/foundation.dart';
import '../database/sqlite_manager.dart';
import 'api_client.dart';

/// Represents the network and backend connectivity state of the mobile application.
enum ConnectionStatus {
  /// Both internet is active and the HealthSync backend server is reachable.
  online,

  /// Device has an active Wi-Fi or cellular internet connection, but the
  /// configured backend server is not responding or unreachable.
  serverUnreachable,

  /// Device has no internet connection (Wi-Fi / Cellular disconnected).
  offline,

  /// Connectivity probe is currently running.
  checking,
}

/// Service that monitors device internet connectivity and backend server reachability.
class NetworkService {
  static final NetworkService instance = NetworkService._internal();
  factory NetworkService() => instance;

  final ValueNotifier<ConnectionStatus> statusNotifier =
      ValueNotifier<ConnectionStatus>(ConnectionStatus.checking);

  Timer? _periodicTimer;
  bool _isChecking = false;

  NetworkService._internal() {
    init();
  }

  void init() {
    checkConnectivity();
    _periodicTimer?.cancel();
    _periodicTimer = Timer.periodic(const Duration(seconds: 15), (_) {
      checkConnectivity();
    });
  }

  void dispose() {
    _periodicTimer?.cancel();
  }

  ConnectionStatus get currentStatus => statusNotifier.value;
  bool get isOnline => statusNotifier.value == ConnectionStatus.online;

  /// Fast internet check: checks if public DNS or host can be reached.
  Future<bool> hasInternetAccess() async {
    try {
      final results = await InternetAddress.lookup('google.com')
          .timeout(const Duration(milliseconds: 2500));
      if (results.isNotEmpty && results[0].rawAddress.isNotEmpty) {
        return true;
      }
    } catch (_) {}

    try {
      final fallback = await InternetAddress.lookup('1.1.1.1')
          .timeout(const Duration(milliseconds: 2500));
      return fallback.isNotEmpty && fallback[0].rawAddress.isNotEmpty;
    } catch (_) {
      return false;
    }
  }

  /// Probes the backend server via socket connection or HTTP.
  Future<bool> probeServer({String? customUrl}) async {
    final urlStr = customUrl ?? ApiClient.instance.currentBaseUrl;
    try {
      final uri = Uri.parse(urlStr);
      final host = uri.host;
      final port = uri.hasPort ? uri.port : (uri.scheme == 'https' ? 443 : 80);

      if (host.isEmpty) return false;

      // Socket handshake with 2.5s timeout
      final socket = await Socket.connect(
        host,
        port,
        timeout: const Duration(milliseconds: 2500),
      );
      socket.destroy();
      return true;
    } catch (_) {
      return false;
    }
  }

  /// Dual-stage connectivity evaluation:
  /// 1. Tests if backend server is reachable directly.
  /// 2. If not, tests if device has active Wi-Fi / Internet access to distinguish
  ///    between "Device Offline" and "Server Unreachable".
  Future<ConnectionStatus> checkConnectivity() async {
    if (_isChecking) return statusNotifier.value;
    _isChecking = true;

    try {
      // 1. First probe backend server (works in LAN and online environments)
      final serverReachable = await probeServer();
      if (serverReachable) {
        _updateStatus(ConnectionStatus.online);
        return ConnectionStatus.online;
      }

      // 2. If server failed, check if device at least has active internet/Wi-Fi
      final hasInternet = await hasInternetAccess();
      if (hasInternet) {
        // Device is connected to Wi-Fi / cellular, but backend server is offline/unreachable
        _updateStatus(ConnectionStatus.serverUnreachable);
        return ConnectionStatus.serverUnreachable;
      } else {
        // Device has no network connectivity at all
        _updateStatus(ConnectionStatus.offline);
        return ConnectionStatus.offline;
      }
    } catch (_) {
      _updateStatus(ConnectionStatus.offline);
      return ConnectionStatus.offline;
    } finally {
      _isChecking = false;
    }
  }

  /// Called when an API request succeeds.
  void markServerSuccess() {
    _updateStatus(ConnectionStatus.online);
  }

  /// Called when an API request encounters a network error.
  void markServerFailure() {
    // Re-check asynchronously to accurately determine network state
    checkConnectivity();
  }

  void _updateStatus(ConnectionStatus newStatus) {
    if (statusNotifier.value != newStatus) {
      statusNotifier.value = newStatus;
    }
    // Maintain backwards compatibility with SQLiteManager isOfflineMode
    SQLiteManager.instance.setOfflineState(newStatus != ConnectionStatus.online);
  }
}
