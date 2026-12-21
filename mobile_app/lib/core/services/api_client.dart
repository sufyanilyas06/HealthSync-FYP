import 'dart:convert';
import 'dart:io';
import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../database/sqlite_manager.dart';
import 'network_service.dart';

/// HealthSync Production API Client
/// Connects mobile app to FastAPI backend with automatic JWT bearer injection,
/// transparent 401 token refresh rotation, persistent 4-digit PIN session storage,
/// and offline network error detection.
class ApiClient {
  static final ApiClient instance = ApiClient._internal();
  factory ApiClient() => instance;

  late final Dio dio;
  Dio get client => dio;
  final FlutterSecureStorage _storage = const FlutterSecureStorage();

  // Keys in secure storage
  static const String keyAccessToken = 'healthsync_access_token';
  static const String keyRefreshToken = 'healthsync_refresh_token';
  static const String keyUserId = 'healthsync_user_id';
  static const String keyUserRole = 'healthsync_user_role';
  static const String keyUserName = 'healthsync_user_name';
  static const String keyUserPhone = 'healthsync_user_phone';
  static const String keyUserPin = 'healthsync_user_pin';
  static const String keyUserProfileJson = 'healthsync_user_profile_json';
  static const String keyOnboardingSeen = 'healthsync_onboarding_seen';
  static const String keyCustomBaseUrl = 'healthsync_cloud_base_url_v2';

  // Base API configuration (Live Cloud Production Backend on Render + Supabase)
  static const String defaultBaseUrl = 'https://healthsync-backend-2i2a.onrender.com';

  ApiClient._internal() {
    dio = Dio(
      BaseOptions(
        baseUrl: defaultBaseUrl,
        connectTimeout: const Duration(seconds: 60),
        receiveTimeout: const Duration(seconds: 60),
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
      ),
    );

    _setupInterceptors();
    _loadCustomUrl();
  }

  Future<void> _loadCustomUrl() async {
    try {
      final savedUrl = await _storage.read(key: keyCustomBaseUrl);
      if (savedUrl != null && savedUrl.trim().isNotEmpty) {
        dio.options.baseUrl = savedUrl.trim();
      }
    } catch (_) {}
  }

  /// Self-heals offline local sessions: if the user registered while Render was waking up
  /// (leaving a `local_jwt_` token), automatically registers/syncs them with the live cloud backend
  /// and saves a real JWT so QR linking and cloud sync work seamlessly.
  Future<bool> ensureCloudSession() async {
    final token = await getAccessToken();
    final uid = await getUserId();
    final isLocalToken = token == null || token.isEmpty || token.startsWith('local_') || (uid != null && uid.startsWith('local_'));
    if (!isLocalToken) return true;

    final phone = await getUserPhone();
    final pin = await getUserPin();
    final profile = await getProfileMap() ?? {};
    final fullName = (await getUserName()) ?? profile['full_name']?.toString() ?? 'HealthSync Patient';

    if (phone == null || phone.isEmpty || pin == null || pin.length < 4) {
      return false;
    }

    try {
      // Try PIN login first in case account already exists on cloud DB
      final loginRes = await dio.post(
        '/api/auth/pin-login',
        data: {'phone_number': phone, 'pin': pin},
      );
      if (loginRes.statusCode == 200 && loginRes.data != null) {
        final d = loginRes.data;
        await saveAuthSession(
          accessToken: d['jwt'] ?? '',
          refreshToken: d['refresh_token'] ?? '',
          userId: d['user_id'] ?? '',
          role: 'patient',
          fullName: d['full_name'] ?? fullName,
          phoneNumber: phone,
          pin: pin,
          profile: d['profile'] is Map ? Map<String, dynamic>.from(d['profile']) : profile,
        );
        return true;
      }
    } catch (_) {}

    try {
      // Otherwise complete-profile on cloud DB to mint a real JWT
      final compRes = await dio.post(
        '/api/auth/complete-profile',
        data: {
          'phone_number': phone,
          'full_name': fullName,
          'date_of_birth': profile['date_of_birth'] ?? '1998-06-15',
          'gender': profile['gender'] ?? 'Male',
          'blood_group': profile['blood_group'] ?? 'O+',
          'chronic_conditions': profile['chronic_conditions'] ?? 'None reported',
          'current_medications': profile['current_medications'] ?? 'None reported',
          'allergies': profile['allergies'] ?? 'No known allergies',
          'pin': pin,
        },
      );
      if ((compRes.statusCode == 200 || compRes.statusCode == 201) && compRes.data != null) {
        final d = compRes.data;
        await saveAuthSession(
          accessToken: d['jwt'] ?? '',
          refreshToken: d['refresh_token'] ?? '',
          userId: d['user_id'] ?? '',
          role: 'patient',
          fullName: d['full_name'] ?? fullName,
          phoneNumber: phone,
          pin: pin,
          profile: d['profile'] is Map ? Map<String, dynamic>.from(d['profile']) : profile,
        );
        return true;
      }
    } catch (_) {}

    return false;
  }

  Future<void> updateBaseUrl(String newBaseUrl) async {
    final formatted = newBaseUrl.trim().endsWith('/')
        ? newBaseUrl.trim().substring(0, newBaseUrl.trim().length - 1)
        : newBaseUrl.trim();
    dio.options.baseUrl = formatted;
    await _storage.write(key: keyCustomBaseUrl, value: formatted);
    NetworkService.instance.checkConnectivity();
  }

  String get currentBaseUrl => dio.options.baseUrl;

  void _setupInterceptors() {
    dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) async {
          // Read access token and attach to authorization header
          final token = await _storage.read(key: keyAccessToken);
          if (token != null && token.isNotEmpty) {
            options.headers['Authorization'] = 'Bearer $token';
          }
          return handler.next(options);
        },
        onResponse: (response, handler) {
          // Connected to live backend
          NetworkService.instance.markServerSuccess();
          return handler.next(response);
        },
        onError: (DioException error, handler) async {
          // 1. Detect Network Connectivity failure -> trigger dual-stage check
          if (error.type == DioExceptionType.connectionTimeout ||
              error.type == DioExceptionType.connectionError ||
              error.type == DioExceptionType.sendTimeout ||
              error.type == DioExceptionType.receiveTimeout ||
              error.error is SocketException) {
            NetworkService.instance.markServerFailure();
          }

          // 2. Handle 401 Unauthorized -> Attempt Token Refresh
          if (error.response?.statusCode == 401) {
            final refreshed = await _attemptTokenRefresh();
            if (refreshed) {
              // Retry the original request with the fresh access token
              final opts = error.requestOptions;
              final newToken = await _storage.read(key: keyAccessToken);
              opts.headers['Authorization'] = 'Bearer $newToken';
              try {
                final cloneReq = await dio.request(
                  opts.path,
                  options: Options(
                    method: opts.method,
                    headers: opts.headers,
                  ),
                  data: opts.data,
                  queryParameters: opts.queryParameters,
                );
                return handler.resolve(cloneReq);
              } catch (e) {
                return handler.next(error);
              }
            }
          }

          return handler.next(error);
        },
      ),
    );
  }

  /// Attempts transparent refresh token rotation per SDS Section 3.1.1 & US-03.
  Future<bool> _attemptTokenRefresh() async {
    try {
      final refreshToken = await _storage.read(key: keyRefreshToken);
      if (refreshToken == null) return false;

      // Make independent unintercepted request to prevent infinite loops
      final refreshDio = Dio(
        BaseOptions(
          baseUrl: dio.options.baseUrl,
          connectTimeout: const Duration(seconds: 15),
          receiveTimeout: const Duration(seconds: 15),
        ),
      );
      final response = await refreshDio.post(
        '/api/auth/refresh',
        data: {'refresh_token': refreshToken},
      );

      if (response.statusCode == 200 && response.data != null) {
        final newAccess = (response.data['jwt'] ?? response.data['access_token']) as String?;
        final newRefresh = response.data['refresh_token'] as String?;

        if (newAccess != null) {
          await _storage.write(key: keyAccessToken, value: newAccess);
        }
        if (newRefresh != null) {
          await _storage.write(key: keyRefreshToken, value: newRefresh);
        }
        return newAccess != null;
      }
    } catch (_) {
      // Do not wipe PIN session on transient network error during refresh
    }
    return false;
  }

  // ── Session & Persistent PIN Credentials Management ──
  Future<void> saveAuthSession({
    required String accessToken,
    required String refreshToken,
    required String userId,
    required String role,
    String? fullName,
    String? phoneNumber,
    String? pin,
    Map<String, dynamic>? profile,
  }) async {
    await _storage.write(key: keyAccessToken, value: accessToken);
    await _storage.write(key: keyRefreshToken, value: refreshToken);
    await _storage.write(key: keyUserId, value: userId);
    await _storage.write(key: keyUserRole, value: role);
    if (fullName != null && fullName.isNotEmpty) {
      await _storage.write(key: keyUserName, value: fullName);
    }
    if (phoneNumber != null && phoneNumber.isNotEmpty) {
      await _storage.write(key: keyUserPhone, value: phoneNumber);
    }
    if (pin != null && pin.isNotEmpty) {
      await _storage.write(key: keyUserPin, value: pin);
    }
    if (profile != null) {
      await _storage.write(key: keyUserProfileJson, value: jsonEncode(profile));
    }
    await _storage.write(key: keyOnboardingSeen, value: 'true');
  }

  Future<void> savePin(String pin) async {
    await _storage.write(key: keyUserPin, value: pin.trim());
  }

  Future<void> saveProfileMap(Map<String, dynamic> profile) async {
    await _storage.write(key: keyUserProfileJson, value: jsonEncode(profile));
    if (profile['full_name'] != null) {
      await _storage.write(key: keyUserName, value: profile['full_name'].toString());
    }
    if (profile['contact_number'] != null) {
      await _storage.write(key: keyUserPhone, value: profile['contact_number'].toString());
    }
  }

  Future<Map<String, dynamic>?> getProfileMap() async {
    try {
      final raw = await _storage.read(key: keyUserProfileJson);
      if (raw != null && raw.isNotEmpty) {
        return Map<String, dynamic>.from(jsonDecode(raw));
      }
    } catch (_) {}
    return null;
  }

  /// Checks if the user has already verified their SIM OTP once and configured a 4-digit PIN
  /// without logging out.
  Future<bool> hasActivePinSession() async {
    final userId = await _storage.read(key: keyUserId);
    final pin = await _storage.read(key: keyUserPin);
    return userId != null && userId.isNotEmpty && pin != null && pin.length >= 4;
  }

  Future<bool> hasSeenOnboarding() async {
    final val = await _storage.read(key: keyOnboardingSeen);
    return val == 'true';
  }

  Future<void> markOnboardingSeen() async {
    await _storage.write(key: keyOnboardingSeen, value: 'true');
  }

  Future<bool> verifyLocalPin(String enteredPin) async {
    final savedPin = await _storage.read(key: keyUserPin);
    return savedPin != null && savedPin.trim() == enteredPin.trim();
  }

  Future<String?> getAccessToken() async => await _storage.read(key: keyAccessToken);
  Future<String?> getUserId() async => await _storage.read(key: keyUserId);
  Future<String?> getUserRole() async => await _storage.read(key: keyUserRole);
  Future<String?> getUserName() async => await _storage.read(key: keyUserName);
  Future<String?> getUserPhone() async => await _storage.read(key: keyUserPhone);
  Future<String?> getUserPin() async => await _storage.read(key: keyUserPin);

  /// Clears active session and PIN lock when the user explicitly logs out.
  Future<void> clearTokens() async {
    await _storage.delete(key: keyAccessToken);
    await _storage.delete(key: keyRefreshToken);
    await _storage.delete(key: keyUserId);
    await _storage.delete(key: keyUserRole);
    await _storage.delete(key: keyUserName);
    await _storage.delete(key: keyUserPhone);
    await _storage.delete(key: keyUserPin);
    await _storage.delete(key: keyUserProfileJson);
  }

  Future<void> clearAuth() async {
    await clearTokens();
    try {
      await SQLiteManager.instance.clearAllCache();
    } catch (_) {}
  }

  // ── High-Level HTTP Methods ──

  Future<Response> get(String path, {Map<String, dynamic>? queryParameters}) async {
    return await dio.get(path, queryParameters: queryParameters);
  }

  Future<Response> post(String path, {dynamic data}) async {
    return await dio.post(path, data: data);
  }

  Future<Response> put(String path, {dynamic data}) async {
    return await dio.put(path, data: data);
  }

  Future<Response> delete(String path) async {
    return await dio.delete(path);
  }

  /// Multipart file upload for scanned lab report photos
  Future<Response> uploadReportImage({
    required String filePath,
    required String patientId,
  }) async {
    final fileName = filePath.split(Platform.pathSeparator).last;
    final formData = FormData.fromMap({
      'patient_id': patientId,
      'file': await MultipartFile.fromFile(filePath, filename: fileName),
    });

    return await dio.post(
      '/api/reports/upload',
      data: formData,
      options: Options(contentType: 'multipart/form-data'),
    );
  }
}
